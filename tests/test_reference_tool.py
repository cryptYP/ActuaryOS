import os
import sys
import pytest
from unittest.mock import patch
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

MOCK_ANALYSIS = {
    "description": "A sleek aluminum desk lamp",
    "colors": [{"name": "silver", "rgb": [200, 200, 200], "percentage": 80}],
    "style": "minimalist",
    "shapes_detected": ["cylinder", "cone"],
    "estimated_dimensions": {"width_cm": 15, "height_cm": 40},
    "materials": [{"name": "aluminum", "metallic": 0.9, "roughness": 0.2}],
}

MOCK_SCENE = {
    "name": "Desk Lamp",
    "parts": [{"name": "Base", "shape": "cylinder", "dimensions": {"radius": 0.08, "depth": 0.02},
                "position": [0, 0, 0], "color": "silver", "metallic": 1.0, "roughness": 0.2}],
    "camera": {"position": [1, -1, 0.5], "rotation": [60, 0, 45]},
    "lighting": [{"type": "SUN", "position": [0, 0, 5], "energy": 3, "color": [1, 1, 1]}],
}


@pytest.fixture
def sample_image(tmp_path):
    img = Image.new("RGB", (100, 100), color=(200, 200, 200))
    path = tmp_path / "ref.png"
    img.save(path)
    return str(path)


def test_from_image(sample_image):
    with patch("tools.reference_tool.nanobana_tool") as mock_nb, \
         patch("tools.reference_tool.gemini_tool") as mock_gt:
        mock_nb.analyze_image.return_value = MOCK_ANALYSIS
        mock_gt.from_reference.return_value = MOCK_SCENE
        from tools.reference_tool import from_image
        result = from_image(sample_image)
        assert "parts" in result
        mock_nb.analyze_image.assert_called_once()
        mock_gt.from_reference.assert_called_once()


def test_refine_from_reference(sample_image):
    with patch("tools.reference_tool.nanobana_tool") as mock_nb, \
         patch("tools.reference_tool.gemini_tool") as mock_gt:
        mock_nb.analyze_viewport.side_effect = Exception("No Blender")
        mock_nb.analyze_image.return_value = MOCK_ANALYSIS
        mock_gt.refine.return_value = {"add": [], "modify": [{"name": "Base", "scale": [1.2, 1.2, 1]}], "remove": []}
        from tools.reference_tool import refine_from_reference
        result = refine_from_reference(sample_image, MOCK_SCENE)
        assert "modify" in result


def test_from_sketch(sample_image):
    with patch("tools.reference_tool.nanobana_tool") as mock_nb, \
         patch("tools.reference_tool.gemini_tool") as mock_gt:
        mock_nb.enhance_image.return_value = "/tmp/enhanced.png"
        mock_nb.analyze_image.return_value = MOCK_ANALYSIS
        mock_gt.from_reference.return_value = MOCK_SCENE
        from tools.reference_tool import from_sketch
        result = from_sketch(sample_image)
        assert "parts" in result
        mock_nb.enhance_image.assert_called_once()
