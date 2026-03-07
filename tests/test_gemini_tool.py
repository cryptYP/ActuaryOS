import os
import sys
import pytest
from unittest.mock import patch, MagicMock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

MOCK_SCENE = {
    "name": "Test Lamp",
    "parts": [{"name": "Base", "shape": "cylinder", "dimensions": {"radius": 0.1, "depth": 0.02},
                "position": [0, 0, 0], "color": "silver", "metallic": 1.0, "roughness": 0.3}],
    "camera": {"position": [1, -1, 0.5], "rotation": [60, 0, 45]},
    "lighting": [{"type": "SUN", "position": [0, 0, 5], "energy": 3, "color": [1, 1, 1]}]
}

MOCK_DIFF = {"add": [], "modify": [{"name": "Base", "color": "gold"}], "remove": []}


def test_generate():
    with patch("tools.gemini_tool.gemini_client") as mock_gc:
        mock_gc.design_product.return_value = MOCK_SCENE
        from tools.gemini_tool import generate
        result = generate("a desk lamp")
        assert "parts" in result
        assert result["parts"][0]["name"] == "Base"


def test_refine():
    with patch("tools.gemini_tool._call_gemini") as mock_call:
        mock_call.return_value = MOCK_DIFF
        from tools.gemini_tool import refine
        result = refine(MOCK_SCENE, "make the base gold")
        assert "modify" in result


def test_from_reference():
    with patch("tools.gemini_tool._call_gemini") as mock_call:
        mock_call.return_value = MOCK_SCENE
        from tools.gemini_tool import from_reference
        analysis = {"description": "a sleek aluminum lamp", "colors": ["silver"], "style": "minimalist"}
        result = from_reference(analysis)
        assert "parts" in result
