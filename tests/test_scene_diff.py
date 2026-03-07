import os
import sys
import pytest
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def test_apply_diff_add():
    with patch("blender_bridge.send_command") as mock_cmd:
        mock_cmd.return_value = {"status": "success", "result": {"executed": True}}
        from scene_builder import apply_diff
        diff = {
            "add": [{"name": "NewSphere", "shape": "sphere", "dimensions": {"radius": 0.5},
                      "position": [1, 0, 0], "color": "red", "metallic": 0.0, "roughness": 0.5}],
            "modify": [],
            "remove": []
        }
        result = apply_diff(diff)
        assert len(result["added"]) == 1
        assert result["added"][0]["name"] == "NewSphere"


def test_apply_diff_modify():
    with patch("blender_bridge.send_command") as mock_cmd:
        mock_cmd.return_value = {"status": "success", "result": {"executed": True}}
        from scene_builder import apply_diff
        diff = {
            "add": [],
            "modify": [{"name": "Lamp_Head", "position": [0, 0.3, 0.1]}],
            "remove": []
        }
        result = apply_diff(diff)
        assert len(result["modified"]) == 1


def test_apply_diff_remove():
    with patch("blender_bridge.send_command") as mock_cmd:
        mock_cmd.return_value = {"status": "success", "result": {"executed": True}}
        from scene_builder import apply_diff
        diff = {
            "add": [],
            "modify": [],
            "remove": ["Old_Part"]
        }
        result = apply_diff(diff)
        assert len(result["removed"]) == 1
