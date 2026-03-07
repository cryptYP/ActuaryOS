"""Gemini scene graph generation tool — generate, refine, and from_reference."""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import gemini_client
from config import config
import google.generativeai as genai

REFINE_PROMPT = """You are a 3D product design assistant. You receive:
1. A current scene graph JSON (the existing 3D model)
2. A modification instruction

Return a DIFF JSON with this exact structure:
{
  "add": [{ new part objects, same schema as scene graph parts }],
  "modify": [{"name": "ExistingPartName", ...only changed fields...}],
  "remove": ["PartNameToDelete"]
}

Only include fields that actually change in "modify". Do NOT return the full scene graph — only the diff."""

REFERENCE_PROMPT = """You are a 3D product designer. You receive a visual analysis of a reference image (description, colors, style, measurements).

Generate a complete scene graph JSON to recreate a similar product from geometric primitives.

You MUST return this exact JSON structure:
{
  "name": "Product Name",
  "description": "Brief description",
  "parts": [
    {
      "name": "part_name",
      "shape": "sphere|cube|cylinder|cone|torus|plane",
      "dimensions": { "radius": float, "depth": float, "size": float },
      "position": [x, y, z],
      "rotation": [rx_degrees, ry_degrees, rz_degrees],
      "scale": [sx, sy, sz],
      "color": [r, g, b, a] or "color_name",
      "metallic": 0.0-1.0,
      "roughness": 0.0-1.0
    }
  ],
  "camera": {"position": [x, y, z], "rotation": [rx, ry, rz]},
  "lighting": [{"type": "SUN|POINT|SPOT|AREA", "position": [x,y,z], "energy": float, "color": [r,g,b]}]
}

The top-level key MUST be "parts" (not "nodes", "objects", or "children"). Use flat list, no nesting."""


def generate(prompt: str, lite: bool = False) -> dict:
    """Generate a new scene graph from a text prompt.

    Args:
        prompt: Product description
        lite: If True, use Gemini 3.1 Flash-Lite (faster, lower cost, good for simple products)
    """
    model = config.gemini_lite_model if lite else config.gemini_model
    return gemini_client.design_product(prompt, model_name=model)


def refine(current_scene: dict, instruction: str, lite: bool = False) -> dict:
    """Generate a scene graph diff from current scene + modification instruction.

    Args:
        current_scene: Current scene graph JSON
        instruction: Natural language modification
        lite: If True, use Gemini 3.1 Flash-Lite for faster refinement
    """
    prompt = f"""Current scene graph:
{json.dumps(current_scene, indent=2)}

Modification instruction: {instruction}

Return the diff JSON only."""
    model = config.gemini_lite_model if lite else config.gemini_model
    return _call_gemini(REFINE_PROMPT, prompt, model_name=model)


def from_reference(nanobana_analysis: dict) -> dict:
    """Generate a scene graph from NanoBanana image analysis."""
    prompt = f"""Reference image analysis:
{json.dumps(nanobana_analysis, indent=2)}

Generate a complete scene graph JSON for this product. Use "parts" as the top-level key for the array of primitives."""
    result = _call_gemini(REFERENCE_PROMPT, prompt)

    # Normalize: some models return "nodes" or "objects" instead of "parts"
    if "parts" not in result:
        for alt_key in ["nodes", "objects", "children", "components"]:
            if alt_key in result:
                result["parts"] = _flatten_parts(result.pop(alt_key))
                break

    if "parts" not in result or not isinstance(result["parts"], list):
        raise ValueError(f"Invalid scene graph from Gemini: keys={list(result.keys())}")

    return result


def _flatten_parts(nodes: list) -> list:
    """Flatten nested node trees into a flat parts list."""
    flat = []
    for node in nodes:
        children = node.pop("children", [])
        if node.get("shape") or node.get("type") in ("mesh", "primitive"):
            flat.append(node)
        if children:
            flat.extend(_flatten_parts(children))
    return flat


def _call_gemini(system: str, user_prompt: str, model_name: str = None) -> dict:
    """Raw Gemini call with custom system prompt."""
    genai.configure(api_key=config.gemini_api_key)
    model = genai.GenerativeModel(
        model_name=model_name or config.gemini_model,
        system_instruction=system,
    )
    response = model.generate_content(
        user_prompt,
        generation_config=genai.GenerationConfig(
            temperature=0.4,
            response_mime_type="application/json",
        ),
    )
    return json.loads(response.text.strip())
