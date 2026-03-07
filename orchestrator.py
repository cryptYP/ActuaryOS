"""Orchestrator — routes between AI tools based on input mode.

Mode 1: prompt_to_3d (cold path, ~3-5s)
Mode 2: image_to_3d (warm path, ~5-8s)
Mode 3: refine (warm path, ~3-5s)
Mode 4: live loop (hot path, <50ms via Overshoot)
"""

from tools import gemini_tool, reference_tool
import scene_builder
from tools.overshoot_tool import OvershootBridge
from config import config

_overshoot: OvershootBridge | None = None
_current_scene: dict | None = None


def prompt_to_3d(prompt: str, lite: bool = False) -> dict:
    """Mode 1: Text prompt -> Gemini -> Blender.

    Args:
        prompt: Product description
        lite: Use Gemini 3.1 Flash-Lite (faster/cheaper, good for simple products)
    """
    global _current_scene
    scene_graph = gemini_tool.generate(prompt, lite=lite)
    build_result = scene_builder.build_scene(scene_graph)
    _current_scene = scene_graph
    return {"scene_graph": scene_graph, "build_result": build_result}


def image_to_3d(image_path: str) -> dict:
    """Mode 2: Reference image -> NanoBanana -> Gemini -> Blender."""
    global _current_scene
    scene_graph = reference_tool.from_image(image_path)
    build_result = scene_builder.build_scene(scene_graph)
    _current_scene = scene_graph
    return {"scene_graph": scene_graph, "build_result": build_result}


def refine(current_scene: dict | None = None, instruction: str = "",
           reference_image: str | None = None, lite: bool = False) -> dict:
    """Mode 3: Refine current scene via instruction or reference image.

    Args:
        lite: Use Gemini 3.1 Flash-Lite for faster refinement
    """
    global _current_scene
    scene = current_scene or _current_scene
    if not scene:
        raise ValueError("No current scene to refine. Use prompt_to_3d or image_to_3d first.")

    if reference_image:
        diff = reference_tool.refine_from_reference(reference_image, scene)
    else:
        diff = gemini_tool.refine(scene, instruction, lite=lite)

    apply_result = scene_builder.apply_diff(diff)

    if _current_scene:
        _apply_diff_to_scene(_current_scene, diff)

    return {"diff": diff, "apply_result": apply_result}


def start_live_loop(ws_url: str = None) -> None:
    """Mode 4: Start Overshoot real-time hand tracking."""
    global _overshoot
    if _overshoot:
        _overshoot.stop()

    _overshoot = OvershootBridge(ws_url=ws_url)
    _overshoot.start()


def stop_live_loop() -> None:
    """Stop the Overshoot live loop."""
    global _overshoot
    if _overshoot:
        _overshoot.stop()
        _overshoot = None


def sketch_to_3d(sketch_path: str) -> dict:
    """Bonus: Hand-drawn sketch -> 3D."""
    global _current_scene
    scene_graph = reference_tool.from_sketch(sketch_path)
    build_result = scene_builder.build_scene(scene_graph)
    _current_scene = scene_graph
    return {"scene_graph": scene_graph, "build_result": build_result}


def get_current_scene() -> dict | None:
    """Return the current scene graph."""
    return _current_scene


def _apply_diff_to_scene(scene: dict, diff: dict) -> None:
    """Update in-memory scene graph with diff changes."""
    parts = {p["name"]: p for p in scene.get("parts", [])}

    for name in diff.get("remove", []):
        parts.pop(name, None)

    for mod in diff.get("modify", []):
        name = mod["name"]
        if name in parts:
            for k, v in mod.items():
                if k != "name":
                    parts[name][k] = v

    for part in diff.get("add", []):
        parts[part["name"]] = part

    scene["parts"] = list(parts.values())
