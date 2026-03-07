"""Generative referencing tool — image->3D, refine from reference, sketch->3D."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tools import nanobana_tool, gemini_tool
from config import config

try:
    import chromadb
    HAS_CHROMA = True
except ImportError:
    HAS_CHROMA = False


def from_image(image_path: str) -> dict:
    """Reference image -> NanoBanana analysis -> Gemini scene graph."""
    analysis = nanobana_tool.analyze_image(image_path)
    scene = gemini_tool.from_reference(analysis)
    _store_design(scene, analysis)
    return scene


def refine_from_reference(reference_image: str, current_scene: dict) -> dict:
    """Compare reference to current scene -> generate targeted diff."""
    import tempfile
    viewport_path = os.path.join(tempfile.gettempdir(), "viewport_capture.png")

    try:
        nanobana_tool.analyze_viewport()
    except Exception:
        viewport_path = None

    if viewport_path and os.path.exists(viewport_path):
        comparison = nanobana_tool.compare_reference(reference_image, viewport_path)
    else:
        analysis = nanobana_tool.analyze_image(reference_image)
        comparison = {"differences": [analysis["description"]], "suggestions": {}}

    instruction = f"Based on reference comparison: {comparison.get('differences', [])}. Suggestions: {comparison.get('suggestions', {})}"
    diff = gemini_tool.refine(current_scene, instruction)
    return diff


def from_sketch(sketch_path: str) -> dict:
    """Hand-drawn sketch -> enhanced -> analyzed -> scene graph."""
    enhanced = nanobana_tool.enhance_image(sketch_path)
    analysis = nanobana_tool.analyze_image(enhanced)
    scene = gemini_tool.from_reference(analysis)
    _store_design(scene, analysis)
    return scene


def _store_design(scene: dict, analysis: dict) -> None:
    """Store design in ChromaDB for future reference matching."""
    if not HAS_CHROMA:
        return
    try:
        import hashlib
        import json
        client = chromadb.PersistentClient(path=config.chromadb_path)
        collection = client.get_or_create_collection(name="designs")
        doc = json.dumps({"scene": scene, "analysis": analysis})
        doc_id = hashlib.sha256(doc.encode()).hexdigest()[:16]
        collection.add(
            documents=[analysis.get("description", "")],
            metadatas=[{"name": scene.get("name", ""), "style": analysis.get("style", ""),
                        "parts_count": len(scene.get("parts", []))}],
            ids=[doc_id],
        )
    except Exception:
        pass
