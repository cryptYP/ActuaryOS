"""Visual prompting — analyze images/camera frames with Gemini Vision + NanoBanana
to generate 3D scene graphs or editing operations.

Supports:
1. Image-to-3D: Photo/sketch -> Gemini Vision -> scene graph JSON -> Blender
2. Visual editing: Show reference -> "make it look like this"
3. Sketch-to-model: Hand-drawn sketch -> interpret as 3D shape
4. Object recognition: Camera frame -> identify objects -> create in 3D
"""

import base64
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import google.generativeai as genai
from config import config
from event_bus import bus

# ---------------------------------------------------------------------------
# System prompts for each visual analysis mode
# ---------------------------------------------------------------------------

GENERATE_PROMPT = """You are a 3D product designer with computer vision expertise.
You receive an image (photo, render, or illustration) of a real-world object or scene.

Analyze the image and generate a complete scene graph JSON to recreate it from
geometric primitives in Blender. Focus on the dominant shapes, proportions, and colors.

You MUST return this exact JSON structure:
{
  "name": "Product Name",
  "description": "Brief description of what was detected",
  "parts": [
    {
      "name": "part_name",
      "shape": "sphere|cube|cylinder|cone|torus|plane",
      "dimensions": { "radius": float, "depth": float, "size": float },
      "position": [x, y, z],
      "rotation": [rx_degrees, ry_degrees, rz_degrees],
      "scale": [sx, sy, sz],
      "color": [r, g, b, a],
      "metallic": 0.0-1.0,
      "roughness": 0.0-1.0
    }
  ],
  "camera": {"position": [x, y, z], "rotation": [rx, ry, rz]},
  "lighting": [{"type": "SUN|POINT|SPOT|AREA", "position": [x,y,z], "energy": float, "color": [r,g,b]}]
}

Design guidelines:
- Use real-world proportions (units = meters)
- Compose complex shapes from multiple primitives (4-15 parts)
- Match colors from the image as closely as possible (RGBA floats 0-1)
- Use appropriate metallic/roughness for detected materials
- Center the product at the origin
- The top-level key MUST be "parts" (not "nodes", "objects", or "children")"""

EDIT_PROMPT = """You are a 3D scene editor with computer vision expertise.
You receive a reference image that the user wants to match or approximate.

Analyze the image and return a list of editing operations that would transform an
existing Blender scene to look more like the reference. Focus on color, proportion,
and arrangement changes.

Return JSON with this structure:
{
  "description": "What the reference image shows",
  "operations": [
    {
      "operation": "create_cube|create_sphere|create_cylinder|modify|delete|set_color|set_material|move|scale|rotate",
      "target": "object_name or null for create",
      "parameters": { ... operation-specific parameters ... }
    }
  ]
}

Parameter schemas:
- create_*: {"size": float, "position": [x,y,z], "color": [r,g,b,a]}
- modify: {"position": [x,y,z], "scale": [sx,sy,sz], "rotation": [rx,ry,rz]}
- set_color: {"color": [r,g,b,a]}
- set_material: {"metallic": float, "roughness": float}
- move/scale/rotate: {"value": [x,y,z]}
- delete: {}"""

SKETCH_PROMPT = """You are a 3D modeler who interprets hand-drawn sketches.
You receive a photo of a hand-drawn sketch (pencil, pen, whiteboard, or tablet).

Interpret the sketch as a 3D object and generate a scene graph to build it from
geometric primitives. The sketch may be rough — infer the intended 3D shape from:
- Line weight and contours
- Perspective cues (if any)
- Shading or hatching indicating depth
- Annotations or labels (if present)

Assume the sketch represents a single product or object unless clearly showing a scene.

You MUST return this exact JSON structure:
{
  "name": "Interpreted Object Name",
  "description": "What the sketch appears to depict",
  "parts": [
    {
      "name": "part_name",
      "shape": "sphere|cube|cylinder|cone|torus|plane",
      "dimensions": { "radius": float, "depth": float, "size": float },
      "position": [x, y, z],
      "rotation": [rx_degrees, ry_degrees, rz_degrees],
      "scale": [sx, sy, sz],
      "color": [r, g, b, a],
      "metallic": 0.0-1.0,
      "roughness": 0.0-1.0
    }
  ],
  "camera": {"position": [x, y, z], "rotation": [rx, ry, rz]},
  "lighting": [{"type": "SUN|POINT|SPOT|AREA", "position": [x,y,z], "energy": float, "color": [r,g,b]}]
}

Use neutral colors (light gray, silver) unless the sketch clearly indicates specific colors.
The top-level key MUST be "parts" (not "nodes", "objects", or "children")."""

RECOGNIZE_PROMPT = """You are a 3D scene builder with object recognition capabilities.
You receive a camera frame (photo) of a real-world scene or objects.

Identify every distinct object in the image and generate operations to create
approximations of them in Blender using geometric primitives.

Return JSON with this structure:
{
  "description": "Scene description",
  "detected_objects": [
    {"label": "object name", "confidence": 0.0-1.0, "approximate_size": [w, h, d]}
  ],
  "operations": [
    {
      "operation": "create_cube|create_sphere|create_cylinder|create_cone",
      "target": null,
      "parameters": {
        "name": "object_name",
        "size": float,
        "position": [x, y, z],
        "scale": [sx, sy, sz],
        "color": [r, g, b, a],
        "metallic": 0.0-1.0,
        "roughness": 0.0-1.0
      }
    }
  ]
}

Arrange the objects spatially as they appear in the image. Use appropriate
primitives — cylinders for bottles/cans, spheres for round objects, cubes for boxes, etc."""

CAMERA_FRAME_PROMPT = """You are analyzing a live camera frame for a 3D modeling application.
Determine what the user is showing to the camera and respond with the appropriate action.

Classify the frame as one of:
- "sketch": A hand-drawn sketch or drawing held up to the camera
- "object": A physical object the user wants to replicate in 3D
- "reference": A photo, screen, or printed reference image
- "gesture": The user pointing at or gesturing toward something
- "empty": Nothing meaningful detected

Return JSON:
{
  "classification": "sketch|object|reference|gesture|empty",
  "confidence": 0.0-1.0,
  "description": "Brief description of what is detected",
  "suggested_action": "generate|edit|sketch_to_3d|recognize|none"
}"""


# ---------------------------------------------------------------------------
# Gemini Vision call helper
# ---------------------------------------------------------------------------

def _call_gemini_vision(image_b64: str, prompt: str, model_name: str = None,
                        system_prompt: str = None) -> str:
    """Call Gemini with an image and text prompt.

    Args:
        image_b64: Base64-encoded image (PNG/JPEG)
        prompt: User-facing text prompt
        model_name: Override model (defaults to config.gemini_model)
        system_prompt: System instruction for the model

    Returns:
        Raw response text from Gemini
    """
    genai.configure(api_key=config.gemini_api_key)

    kwargs = {"model_name": model_name or config.gemini_model}
    if system_prompt:
        kwargs["system_instruction"] = system_prompt

    model = genai.GenerativeModel(**kwargs)

    image_data = base64.b64decode(image_b64)
    # Detect MIME type from magic bytes
    mime = "image/png"
    if image_data[:2] == b'\xff\xd8':
        mime = "image/jpeg"
    elif image_data[:4] == b'\x89PNG':
        mime = "image/png"
    elif image_data[:4] == b'RIFF':
        mime = "image/webp"

    image_part = {"mime_type": mime, "data": image_data}

    response = model.generate_content(
        [prompt, image_part],
        generation_config=genai.GenerationConfig(
            temperature=0.4,
            response_mime_type="application/json",
        ),
    )
    return response.text.strip()


def _parse_scene_graph(raw: str) -> dict:
    """Parse and normalize a scene graph response from Gemini.

    Handles alternate key names (nodes, objects, children) and flattens nested trees.
    """
    result = json.loads(raw)

    # Normalize: some models return "nodes" or "objects" instead of "parts"
    if "parts" not in result:
        for alt_key in ["nodes", "objects", "children", "components"]:
            if alt_key in result:
                result["parts"] = _flatten_parts(result.pop(alt_key))
                break

    if "parts" not in result or not isinstance(result["parts"], list):
        raise ValueError(f"Invalid scene graph from Gemini Vision: keys={list(result.keys())}")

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


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def analyze_image(image_b64: str, mode: str = "generate", instruction: str = "") -> dict:
    """Analyze an image and return operations or scene graph.

    Args:
        image_b64: Base64-encoded image (PNG/JPEG)
        mode: "generate" (image->3D), "edit" (reference for editing),
              "sketch" (sketch->model), "recognize" (identify objects)
        instruction: Optional text instruction to accompany the image

    Returns:
        {"scene_graph": {...}} for generate/sketch mode
        {"operations": [...]} for edit/recognize mode
    """
    bus.emit("visual_prompt_start", {"mode": mode, "has_instruction": bool(instruction)})

    prompt_map = {
        "generate": GENERATE_PROMPT,
        "edit": EDIT_PROMPT,
        "sketch": SKETCH_PROMPT,
        "recognize": RECOGNIZE_PROMPT,
    }

    system_prompt = prompt_map.get(mode)
    if not system_prompt:
        raise ValueError(f"Unknown visual prompt mode: {mode}. "
                         f"Available: {list(prompt_map.keys())}")

    user_prompt = f"Analyze this image and {mode} a 3D representation."
    if instruction:
        user_prompt += f"\n\nAdditional instruction: {instruction}"

    raw = _call_gemini_vision(image_b64, user_prompt, system_prompt=system_prompt)
    result = json.loads(raw)

    if mode in ("generate", "sketch"):
        scene_graph = _parse_scene_graph(raw)
        bus.emit("visual_prompt_complete", {
            "mode": mode,
            "part_count": len(scene_graph.get("parts", [])),
        })
        return {"scene_graph": scene_graph}

    # edit / recognize modes return operations
    operations = result.get("operations", [])
    bus.emit("visual_prompt_complete", {
        "mode": mode,
        "operation_count": len(operations),
    })
    return {"operations": operations, "description": result.get("description", "")}


def analyze_camera_frame(frame_b64: str, context: dict = None) -> dict:
    """Analyze a live camera frame for real-time visual interaction.

    Used during camera mode — processes each frame looking for:
    - Hand-drawn sketches held up to camera
    - Physical objects to replicate in 3D
    - Reference images/photos
    - Gesture-augmented visual prompts (pointing at something + voice)

    Args:
        frame_b64: Base64-encoded camera frame
        context: Optional context dict with keys like "voice_transcript",
                 "selected_object", "scene_objects"

    Returns:
        Classification and suggested action, plus scene_graph or operations
        if confidence is high enough.
    """
    user_prompt = "Classify what is being shown to the camera."
    if context and context.get("voice_transcript"):
        user_prompt += f"\n\nThe user is also saying: \"{context['voice_transcript']}\""

    # Step 1: Classify the frame
    raw = _call_gemini_vision(frame_b64, user_prompt, system_prompt=CAMERA_FRAME_PROMPT)
    classification = json.loads(raw)

    confidence = classification.get("confidence", 0)
    suggested = classification.get("suggested_action", "none")

    # Step 2: If confidence is high enough, auto-process
    if confidence >= 0.7 and suggested != "none":
        mode_map = {
            "generate": "generate",
            "edit": "edit",
            "sketch_to_3d": "sketch",
            "recognize": "recognize",
        }
        mode = mode_map.get(suggested, "generate")
        instruction = ""
        if context and context.get("voice_transcript"):
            instruction = context["voice_transcript"]

        try:
            result = analyze_image(frame_b64, mode=mode, instruction=instruction)
            classification["result"] = result
        except Exception as e:
            classification["analysis_error"] = str(e)

    bus.emit("camera_frame_analyzed", {
        "classification": classification.get("classification"),
        "confidence": confidence,
    })

    return classification


def sketch_to_3d(sketch_b64: str) -> dict:
    """Convert a hand-drawn sketch to a 3D scene graph.

    Uses Gemini Vision to interpret the sketch geometry.

    Args:
        sketch_b64: Base64-encoded image of a hand-drawn sketch

    Returns:
        {"scene_graph": {...}} with the interpreted 3D scene
    """
    return analyze_image(sketch_b64, mode="sketch")


def reference_match(image_b64: str, instruction: str = "recreate this") -> dict:
    """Use a reference image to guide 3D modeling.

    Analyzes the image and generates operations to approximate it.

    Args:
        image_b64: Base64-encoded reference image
        instruction: What to do with the reference (default: "recreate this")

    Returns:
        {"scene_graph": {...}} — a complete scene graph matching the reference
    """
    return analyze_image(image_b64, mode="generate", instruction=instruction)


def nanobanana_enhanced_edit(image_b64: str, instruction: str = "",
                              current_viewport_b64: str = None) -> dict:
    """Use NanoBanana vision analysis + Gemini to intelligently edit the current scene.

    Combines NanoBanana's shape/material/color detection with Gemini's reasoning
    to generate precise edit operations.

    Args:
        image_b64: Reference image showing desired changes
        instruction: Natural language instruction (e.g. "make the base look like this")
        current_viewport_b64: Current Blender viewport for comparison

    Returns:
        {"operations": [...], "analysis": {...}}
    """
    import tempfile
    analysis = {}

    # Step 1: NanoBanana deep analysis of the reference image
    try:
        from tools.nanobana_tool import analyze_image as nb_analyze
        # Save b64 to temp file for NanoBanana (it expects file paths)
        tmp = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
        tmp.write(base64.b64decode(image_b64))
        tmp.close()
        analysis = nb_analyze(tmp.name)
        os.unlink(tmp.name)
        bus.emit("nanobanana_analysis", {"shapes": analysis.get("shapes_detected", [])})
    except Exception as e:
        # NanoBanana not available — fall back to Gemini-only
        analysis = {"error": str(e)}

    # Step 2: Compare with current viewport if available
    comparison = None
    if current_viewport_b64:
        try:
            from tools.nanobana_tool import compare_reference
            tmp_ref = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
            tmp_ref.write(base64.b64decode(image_b64))
            tmp_ref.close()
            tmp_vp = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
            tmp_vp.write(base64.b64decode(current_viewport_b64))
            tmp_vp.close()
            comparison = compare_reference(tmp_ref.name, tmp_vp.name)
            os.unlink(tmp_ref.name)
            os.unlink(tmp_vp.name)
        except Exception:
            pass

    # Step 3: Build enriched prompt for Gemini with NanoBanana analysis
    enriched_instruction = instruction or "Edit the current 3D scene to match this reference"
    if analysis and "shapes_detected" in analysis:
        enriched_instruction += f"\n\nNanoBanana analysis detected: shapes={analysis.get('shapes_detected', [])}, "
        enriched_instruction += f"colors={analysis.get('colors', [])}, style={analysis.get('style', 'unknown')}"
        if analysis.get("suggested_primitives"):
            enriched_instruction += f", suggested primitives: {analysis['suggested_primitives']}"
    if comparison:
        enriched_instruction += f"\n\nComparison with current scene: differences={comparison.get('differences', [])}, "
        enriched_instruction += f"match_score={comparison.get('match_score', 0)}"

    result = analyze_image(image_b64, mode="edit", instruction=enriched_instruction)
    result["analysis"] = analysis
    if comparison:
        result["comparison"] = comparison
    return result
