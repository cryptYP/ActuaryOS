"""Tests for intent_adapter — Viblender ModelingOperation -> Blender bridge."""

import os
import sys
import pytest
from unittest.mock import patch, MagicMock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def test_supported_operations_complete():
    from tools.intent_adapter import SUPPORTED_OPERATIONS, _OPERATION_HANDLERS
    # Every handler should map to a supported operation
    for op in _OPERATION_HANDLERS:
        assert op in SUPPORTED_OPERATIONS


def test_unknown_operation_raises():
    from tools.intent_adapter import execute_operation
    with pytest.raises(ValueError, match="Unknown operation"):
        execute_operation("nonexistent_op", None, {})


def test_create_cube():
    from tools.intent_adapter import execute_operation
    with patch("tools.intent_adapter.blender_bridge") as mock_bb:
        mock_bb.create_primitive.return_value = {"status": "ok"}
        result = execute_operation("create_cube", None, {
            "size": 2, "position": [1, 0, 0], "color": "blue"
        })
        mock_bb.create_primitive.assert_called_once()
        args = mock_bb.create_primitive.call_args
        assert args[0][0] == "cube"
        assert args[0][1] == {"size": 2}
        assert args[0][2] == (1, 0, 0)


def test_create_sphere():
    from tools.intent_adapter import execute_operation
    with patch("tools.intent_adapter.blender_bridge") as mock_bb:
        mock_bb.create_primitive.return_value = {"status": "ok"}
        execute_operation("create_sphere", "MySphere", {"radius": 0.5})
        args = mock_bb.create_primitive.call_args
        assert args[0][0] == "sphere"
        assert args[0][1] == {"radius": 0.5}
        assert args[1]["name"] == "MySphere"


def test_move_requires_target():
    from tools.intent_adapter import execute_operation
    with pytest.raises(ValueError, match="requires a target"):
        execute_operation("move", None, {"delta": [1, 0, 0]})


def test_move_relative():
    from tools.intent_adapter import execute_operation
    with patch("tools.intent_adapter.blender_bridge") as mock_bb:
        mock_bb.send_command.return_value = {"status": "ok"}
        execute_operation("move", "Base", {"delta": [1, 2, 3]})
        code = mock_bb.send_command.call_args[0][0]
        assert "location.x += 1" in code
        assert "location.y += 2" in code
        assert "location.z += 3" in code


def test_move_absolute():
    from tools.intent_adapter import execute_operation
    with patch("tools.intent_adapter.blender_bridge") as mock_bb:
        mock_bb.send_command.return_value = {"status": "ok"}
        execute_operation("move", "Base", {"position": [5, 5, 5], "absolute": True})
        code = mock_bb.send_command.call_args[0][0]
        assert "obj.location = (5, 5, 5)" in code


def test_rotate():
    from tools.intent_adapter import execute_operation
    with patch("tools.intent_adapter.blender_bridge") as mock_bb:
        mock_bb.send_command.return_value = {"status": "ok"}
        execute_operation("rotate", "Arm", {"angles": [0, 0, 45]})
        code = mock_bb.send_command.call_args[0][0]
        assert "rotation_euler" in code


def test_scale_uniform():
    from tools.intent_adapter import execute_operation
    with patch("tools.intent_adapter.blender_bridge") as mock_bb:
        mock_bb.send_command.return_value = {"status": "ok"}
        execute_operation("scale", "Head", {"factor": 2.0})
        code = mock_bb.send_command.call_args[0][0]
        assert "scale.x *= 2.0" in code
        assert "scale.y *= 2.0" in code


def test_scale_non_uniform():
    from tools.intent_adapter import execute_operation
    with patch("tools.intent_adapter.blender_bridge") as mock_bb:
        mock_bb.send_command.return_value = {"status": "ok"}
        execute_operation("scale", "Base", {"factor": [1, 1, 2]})
        code = mock_bb.send_command.call_args[0][0]
        assert "scale.z *= 2" in code


def test_mirror():
    from tools.intent_adapter import execute_operation
    with patch("tools.intent_adapter.blender_bridge") as mock_bb:
        mock_bb.send_command.return_value = {"status": "ok"}
        execute_operation("mirror", "Arm", {"axis": "y"})
        code = mock_bb.send_command.call_args[0][0]
        assert "scale[1] *= -1" in code


def test_duplicate():
    from tools.intent_adapter import execute_operation
    with patch("tools.intent_adapter.blender_bridge") as mock_bb:
        mock_bb.send_command.return_value = {"status": "ok"}
        execute_operation("duplicate", "Leg", {"offset": [0, 3, 0]})
        code = mock_bb.send_command.call_args[0][0]
        assert "Leg_copy" in code
        assert "copy()" in code


def test_bevel():
    from tools.intent_adapter import execute_operation
    with patch("tools.intent_adapter.blender_bridge") as mock_bb:
        mock_bb.send_command.return_value = {"status": "ok"}
        execute_operation("bevel", "Base", {"width": 0.2, "segments": 4})
        code = mock_bb.send_command.call_args[0][0]
        assert "BEVEL" in code
        assert "0.2" in code


def test_boolean_subtract():
    from tools.intent_adapter import execute_operation
    with patch("tools.intent_adapter.blender_bridge") as mock_bb:
        mock_bb.send_command.return_value = {"status": "ok"}
        execute_operation("boolean_subtract", "Body", {"other": "Hole"})
        code = mock_bb.send_command.call_args[0][0]
        assert "DIFFERENCE" in code


def test_hollow():
    from tools.intent_adapter import execute_operation
    with patch("tools.intent_adapter.blender_bridge") as mock_bb:
        mock_bb.send_command.return_value = {"status": "ok"}
        execute_operation("hollow", "Cup", {"thickness": 0.05})
        code = mock_bb.send_command.call_args[0][0]
        assert "SOLIDIFY" in code
        assert "0.05" in code


def test_set_material_from_library():
    from tools.intent_adapter import execute_operation
    with patch("tools.material_library_tool.apply_material") as mock_apply:
        with patch("tools.intent_adapter.blender_bridge"):
            execute_operation("set_material", "Base", {"material": "brushed_aluminum"})
            mock_apply.assert_called_once_with("Base", "brushed_aluminum")


def test_set_color_fallback():
    from tools.intent_adapter import execute_operation
    with patch("tools.intent_adapter.blender_bridge") as mock_bb:
        mock_bb.send_command.return_value = {"status": "ok"}
        mock_bb.COLOR_MAP = {"red": (0.8, 0.05, 0.05, 1.0)}
        execute_operation("set_color", "Shade", {"color": "red"})
        code = mock_bb.send_command.call_args[0][0]
        assert "Base Color" in code


def test_apply_studio_lighting():
    from tools.intent_adapter import execute_operation
    with patch("tools.auto_camera_tool.add_studio_lighting") as mock_light:
        execute_operation("apply_studio_lighting", None, {"intensity": 1.5})
        mock_light.assert_called_once_with(intensity=1.5)


def test_subdivide():
    from tools.intent_adapter import execute_operation
    with patch("tools.intent_adapter.blender_bridge") as mock_bb:
        mock_bb.send_command.return_value = {"status": "ok"}
        execute_operation("subdivide", "Head", {"levels": 3})
        code = mock_bb.send_command.call_args[0][0]
        assert "SUBSURF" in code


def test_smooth():
    from tools.intent_adapter import execute_operation
    with patch("tools.intent_adapter.blender_bridge") as mock_bb:
        mock_bb.send_command.return_value = {"status": "ok"}
        execute_operation("smooth", "Body", {"iterations": 4})
        code = mock_bb.send_command.call_args[0][0]
        assert "SMOOTH" in code


def test_semantic_edit():
    from tools.intent_adapter import execute_operation
    with patch("tools.gemini_tool.refine", return_value={"add": [], "modify": [], "remove": []}) as mock_refine:
        with patch("scene_builder.apply_diff", return_value={"added": [], "modified": [], "removed": []}):
            with patch("orchestrator.get_current_scene", return_value={"parts": []}):
                result = execute_operation("semantic_edit", None, {
                    "instruction": "make it more futuristic"
                })
                assert result["status"] == "ok"
                mock_refine.assert_called_once()


def test_target_by_semantic_label():
    from tools.intent_adapter import execute_operation
    with patch("tools.intent_adapter.blender_bridge") as mock_bb:
        mock_bb.send_command.return_value = {"result": "['Base']"}
        execute_operation("target_by_semantic_label", "base", {})
        code = mock_bb.send_command.call_args[0][0]
        assert "base" in code.lower()


def test_event_emitted():
    from tools.intent_adapter import execute_operation
    from event_bus import bus
    events = []
    bus.subscribe("intent_executed", lambda data: events.append(data))
    try:
        with patch("tools.intent_adapter.blender_bridge") as mock_bb:
            mock_bb.create_primitive.return_value = {"status": "ok"}
            execute_operation("create_cube", None, {})
            assert len(events) == 1
            assert events[0]["operation"] == "create_cube"
    finally:
        bus._subscribers["intent_executed"].clear()
