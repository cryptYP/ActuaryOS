import os
import sys
import pytest
from unittest.mock import patch
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


@pytest.fixture
def sample_image(tmp_path):
    img = Image.new("RGB", (100, 100), color=(200, 50, 50))
    path = tmp_path / "test.png"
    img.save(path)
    return str(path)


def test_analyze_image(sample_image):
    with patch("tools.nanobana_tool._call_vision") as mock_vision:
        mock_vision.return_value = {
            "description": "A red metallic sphere",
            "colors": [{"name": "red", "rgb": [200, 50, 50], "percentage": 90}],
            "style": "minimalist",
            "shapes_detected": ["sphere"],
            "estimated_dimensions": {"width_cm": 10, "height_cm": 10}
        }
        from tools.nanobana_tool import analyze_image
        result = analyze_image(sample_image)
        assert "description" in result
        assert "colors" in result


def test_enhance_image(sample_image):
    from tools.nanobana_tool import enhance_image
    result = enhance_image(sample_image)
    assert os.path.exists(result)
    assert result != sample_image


def test_compare_reference(sample_image):
    with patch("tools.nanobana_tool._call_vision") as mock_vision:
        mock_vision.return_value = {
            "differences": ["color is warmer", "base is wider"],
            "suggestions": {"modify": [{"name": "Base", "scale": [1.2, 1.2, 1]}]}
        }
        from tools.nanobana_tool import compare_reference
        result = compare_reference(sample_image, sample_image)
        assert "differences" in result
        assert "suggestions" in result


def test_cross_reference_empty():
    from tools.nanobana_tool import cross_reference
    result = cross_reference("a red sphere")
    assert isinstance(result, list)
