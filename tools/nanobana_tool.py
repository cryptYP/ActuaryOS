"""NanoBanana 2 visual analysis tool — image analysis, enhancement, comparison, measurement."""

import json
import os
import sys
import shutil
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config import config
import google.generativeai as genai

try:
    import cv2
    import numpy as np
    HAS_CV2 = True
except ImportError:
    HAS_CV2 = False

from PIL import Image


def analyze_image(image_path: str) -> dict:
    """Analyze a reference image -> description, colors, style, shapes, dimensions."""
    return _call_vision(
        image_path,
        """Analyze this product/object image for 3D reconstruction. Return JSON:
{
    "description": "detailed description of the object",
    "colors": [{"name": "color_name", "rgb": [r,g,b], "percentage": 0-100}],
    "style": "minimalist|industrial|organic|geometric|ornate",
    "shapes_detected": ["sphere", "cylinder", ...],
    "estimated_dimensions": {"width_cm": float, "height_cm": float, "depth_cm": float},
    "materials": [{"name": "aluminum", "metallic": 0.9, "roughness": 0.2}],
    "suggested_primitives": [{"shape": "cylinder", "purpose": "base", "relative_size": "large"}]
}"""
    )


def analyze_viewport() -> dict:
    """Screenshot the Blender viewport and analyze current scene state."""
    import blender_bridge
    tmp_path = os.path.join(tempfile.gettempdir(), "viewport_capture.png")
    blender_bridge.send_command(f"""
import bpy
bpy.context.scene.render.filepath = '{tmp_path}'
bpy.context.scene.render.resolution_x = 640
bpy.context.scene.render.resolution_y = 480
bpy.ops.render.opengl(write_still=True)
"Viewport captured"
""")
    return _call_vision(
        tmp_path,
        """Analyze this 3D viewport render. Describe what you see: objects, materials, composition, lighting.
Return JSON:
{
    "objects_visible": [{"name": "description", "position": "center/left/right", "material": "description"}],
    "composition": "description of the scene layout",
    "lighting_quality": "description",
    "suggestions": ["list of improvement suggestions"]
}"""
    )


def compare_reference(reference_path: str, viewport_path: str) -> dict:
    """Compare a reference image to current viewport, return refinement suggestions."""
    return _call_vision(
        reference_path,
        """Compare this reference image to the current 3D model viewport.
Identify differences and suggest specific modifications.
Return JSON:
{
    "differences": ["list of differences"],
    "suggestions": {
        "modify": [{"name": "PartName", "changed_fields": "..."}],
        "add": [{"description": "what to add"}],
        "remove": ["what to remove"]
    },
    "match_score": 0.0-1.0
}""",
        second_image_path=viewport_path
    )


def enhance_image(image_path: str) -> str:
    """Enhance a reference image (denoise, auto-levels). Returns path to enhanced copy."""
    img = Image.open(image_path)
    enhanced_path = os.path.join(
        tempfile.gettempdir(),
        f"enhanced_{os.path.basename(image_path)}"
    )

    if HAS_CV2:
        arr = np.array(img)
        denoised = cv2.fastNlMeansDenoisingColored(arr, None, 10, 10, 7, 21)
        lab = cv2.cvtColor(denoised, cv2.COLOR_RGB2LAB)
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        lab[:, :, 0] = clahe.apply(lab[:, :, 0])
        enhanced = cv2.cvtColor(lab, cv2.COLOR_LAB2RGB)
        Image.fromarray(enhanced).save(enhanced_path)
    else:
        shutil.copy2(image_path, enhanced_path)

    return enhanced_path


def measure_from_reference(image_path: str, reference_type: str = "auto") -> dict:
    """Estimate real-world measurements from image using reference objects or ArUco markers."""
    if HAS_CV2:
        img = cv2.imread(image_path)
        aruco_dict = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
        detector = cv2.aruco.ArucoDetector(aruco_dict)
        corners, ids, _ = detector.detectMarkers(img)

        if ids is not None:
            marker_perimeter = cv2.arcLength(corners[0][0], True)
            pixels_per_mm = marker_perimeter / (4 * 50)
            return {"scale": pixels_per_mm, "unit": "mm", "confidence": "high", "method": "aruco"}

    return _call_vision(
        image_path,
        """Estimate real-world measurements of the object in this image.
Look for reference objects (coins, rulers, hands, pens) for scale.
Return JSON:
{
    "estimated_width_cm": float,
    "estimated_height_cm": float,
    "estimated_depth_cm": float,
    "reference_object_used": "description or null",
    "confidence": "low|medium|high"
}"""
    )


def cross_reference(description: str, n_results: int = 5) -> list:
    """Search ChromaDB design library for similar designs."""
    try:
        import chromadb
        client = chromadb.PersistentClient(path=config.chromadb_path)
        collection = client.get_or_create_collection(name="designs")

        if collection.count() == 0:
            return []

        results = collection.query(query_texts=[description], n_results=n_results)
        matches = []
        for i, doc in enumerate(results["documents"][0]):
            matches.append({
                "description": doc,
                "metadata": results["metadatas"][0][i],
                "distance": results["distances"][0][i],
            })
        return matches
    except Exception:
        return []


def _call_vision(image_path: str, prompt: str, second_image_path: str = None) -> dict:
    """Call Gemini vision model with an image and prompt."""
    genai.configure(api_key=config.gemini_api_key)
    model = genai.GenerativeModel(model_name="gemini-2.5-flash")

    img = Image.open(image_path)
    parts = [prompt, img]
    if second_image_path:
        parts.append(Image.open(second_image_path))

    response = model.generate_content(
        parts,
        generation_config=genai.GenerationConfig(
            temperature=0.2,
            response_mime_type="application/json",
        ),
    )
    return json.loads(response.text.strip())
