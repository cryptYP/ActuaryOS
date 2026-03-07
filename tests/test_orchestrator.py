import os
import sys
import pytest
from unittest.mock import patch, MagicMock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

MOCK_SCENE = {
    "name": "Lamp",
    "parts": [{"name": "Base", "shape": "cylinder", "dimensions": {"radius": 0.1, "depth": 0.02},
                "position": [0, 0, 0], "color": "silver", "metallic": 1.0, "roughness": 0.2}],
    "camera": {"position": [1, -1, 0.5], "rotation": [60, 0, 45]},
    "lighting": [{"type": "SUN", "position": [0, 0, 5], "energy": 3, "color": [1, 1, 1]}],
}

MOCK_DIFF = {"add": [], "modify": [{"name": "Base", "color": "gold"}], "remove": []}


def test_prompt_to_3d():
    with patch("orchestrator.gemini_tool") as mock_gt, \
         patch("orchestrator.scene_builder") as mock_sb:
        mock_gt.generate.return_value = MOCK_SCENE
        mock_sb.build_scene.return_value = {"parts": [{"name": "Base", "result": {"status": "success"}}]}
        from orchestrator import prompt_to_3d
        result = prompt_to_3d("a desk lamp")
        assert result["scene_graph"] == MOCK_SCENE
        mock_sb.build_scene.assert_called_once_with(MOCK_SCENE)


def test_image_to_3d():
    with patch("orchestrator.reference_tool") as mock_rt, \
         patch("orchestrator.scene_builder") as mock_sb:
        mock_rt.from_image.return_value = MOCK_SCENE
        mock_sb.build_scene.return_value = {"parts": []}
        from orchestrator import image_to_3d
        result = image_to_3d("/tmp/ref.png")
        assert result["scene_graph"] == MOCK_SCENE


def test_refine():
    with patch("orchestrator.gemini_tool") as mock_gt, \
         patch("orchestrator.scene_builder") as mock_sb:
        mock_gt.refine.return_value = MOCK_DIFF
        mock_sb.apply_diff.return_value = {"added": [], "modified": [{"name": "Base"}], "removed": []}
        from orchestrator import refine
        result = refine(MOCK_SCENE, "make the base gold")
        assert result["diff"] == MOCK_DIFF


def test_start_stop_live_loop():
    with patch("orchestrator.OvershootBridge") as mock_ob:
        instance = MagicMock()
        mock_ob.return_value = instance
        from orchestrator import start_live_loop, stop_live_loop
        start_live_loop()
        instance.start.assert_called_once()
        stop_live_loop()
        instance.stop.assert_called_once()
