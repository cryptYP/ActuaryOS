"""Variation tool — generate multiple design variations from a single prompt."""

import os
import sys
import json

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tools import gemini_tool
from config import config
import google.generativeai as genai

VARIATION_PROMPT = """You are a 3D product designer. Generate {count} DIFFERENT design variations of the same product.
Each variation should be recognizably the same product but with different proportions, shapes, or style.

For example, if asked for 3 variations of a "desk lamp":
- Variation 1: tall and thin with a cone shade
- Variation 2: short and wide with a dome shade
- Variation 3: angular and geometric with a cube shade

Return a JSON array of {count} complete scene graphs, each following this EXACT schema:
[
  {{
    "name": "Variation 1 - description",
    "description": "brief description",
    "parts": [
      {{
        "name": "part_name",
        "shape": "sphere|cube|cylinder|cone|torus|plane",
        "dimensions": {{ shape-specific }},
        "position": [x, y, z],
        "rotation": [rx, ry, rz],
        "scale": [sx, sy, sz],
        "color": [r, g, b, a] or "color_name",
        "metallic": 0.0-1.0,
        "roughness": 0.0-1.0
      }}
    ],
    "camera": {{"position": [x, y, z], "rotation": [rx, ry, rz]}},
    "lighting": [{{"type": "SUN", "position": [x,y,z], "energy": float, "color": [r,g,b]}}]
  }}
]

Use "parts" as the key (not "nodes"). Flat list, no nesting. 4-10 parts per variation."""


def generate_variations(prompt: str, count: int = 4) -> list[dict]:
    """Generate N design variations from a single prompt.

    Args:
        prompt: Product description
        count: Number of variations (2-8)

    Returns:
        List of scene graph dicts
    """
    count = max(2, min(8, count))

    genai.configure(api_key=config.gemini_api_key)
    model = genai.GenerativeModel(
        model_name=config.gemini_model,
        system_instruction=VARIATION_PROMPT.format(count=count),
    )

    response = model.generate_content(
        f"Generate {count} variations of: {prompt}",
        generation_config=genai.GenerationConfig(
            temperature=0.9,
            response_mime_type="application/json",
        ),
    )

    result = json.loads(response.text.strip())

    # Handle both array and object responses
    if isinstance(result, dict):
        for key in ["variations", "designs", "scenes"]:
            if key in result:
                result = result[key]
                break

    if not isinstance(result, list):
        raise ValueError(f"Expected array of variations, got {type(result)}")

    # Validate each variation has parts
    validated = []
    for v in result:
        if "parts" not in v:
            for alt_key in ["nodes", "objects", "children"]:
                if alt_key in v:
                    v["parts"] = v.pop(alt_key)
                    break
        if "parts" in v and isinstance(v["parts"], list):
            validated.append(v)

    return validated


def render_variation_grid(
    variations: list[dict],
    output_path: str,
    resolution: int = 512,
    engine: str = "BLENDER_EEVEE",
) -> dict:
    """Render all variations as individual images.

    Args:
        variations: List of scene graph dicts
        output_path: Directory to save renders
        resolution: Resolution per variation (square)
        engine: Render engine

    Returns:
        dict with paths to rendered images
    """
    import scene_builder
    import blender_bridge
    from tools.auto_camera_tool import auto_frame

    os.makedirs(output_path, exist_ok=True)
    renders = []

    for i, var in enumerate(variations):
        # Build the scene
        scene_builder.build_scene(var)

        # Auto-frame it
        auto_frame(preset="hero")

        # Render
        img_path = os.path.join(output_path, f"variation_{i+1}.png")
        blender_bridge.render_scene(img_path, resolution_x=resolution, resolution_y=resolution, engine=engine)

        if os.path.exists(img_path):
            renders.append({
                "index": i + 1,
                "name": var.get("name", f"Variation {i+1}"),
                "path": img_path,
                "parts_count": len(var.get("parts", [])),
            })

    return {"status": "success", "renders": renders, "count": len(renders)}
