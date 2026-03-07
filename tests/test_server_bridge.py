"""Tests for server_bridge."""

import os
import sys
import pytest
from unittest.mock import patch, MagicMock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def test_dispatch_unknown_action():
    from server_bridge import _dispatch
    with pytest.raises(ValueError, match="Unknown action"):
        _dispatch("nonexistent_action", {})


def test_dispatch_clear_scene():
    from server_bridge import _dispatch
    with patch("server_bridge.blender_bridge") as mock_bb:
        mock_bb.clear_scene.return_value = {"status": "ok"}
        result = _dispatch("clear_scene", {})
        assert result["status"] == "cleared"


def test_dispatch_get_scene():
    from server_bridge import _dispatch
    with patch("server_bridge.get_current_scene", return_value={"name": "Test", "parts": []}):
        result = _dispatch("get_scene", {})
        assert result["scene"]["name"] == "Test"


def test_dispatch_prompt_to_3d():
    from server_bridge import _dispatch
    mock_scene = {"name": "Lamp", "parts": [{"name": "base"}]}
    with patch("server_bridge.prompt_to_3d", return_value={"scene_graph": mock_scene, "build_result": {}}):
        result = _dispatch("prompt_to_3d", {"prompt": "a desk lamp"})
        assert result["scene_graph"]["name"] == "Lamp"
        assert result["status"] == "built"


def test_dispatch_apply_diff():
    from server_bridge import _dispatch
    with patch("server_bridge.scene_builder") as mock_sb:
        mock_sb.apply_diff.return_value = {"added": [], "modified": [], "removed": []}
        diff = {"add": [{"name": "x", "shape": "cube"}]}
        result = _dispatch("apply_diff", {"diff": diff})
        assert result["status"] == "applied"


def test_dispatch_start_live_render():
    from server_bridge import _dispatch
    with patch("server_bridge.get_renderer") as mock_gr:
        mock_renderer = MagicMock()
        mock_renderer.fps = 15
        mock_gr.return_value = mock_renderer
        result = _dispatch("start_live_render", {"fps": 15})
        assert result["status"] == "streaming"
        mock_renderer.start.assert_called_once()


def test_dispatch_stop_live_render():
    from server_bridge import _dispatch
    with patch("server_bridge.get_renderer") as mock_gr:
        mock_renderer = MagicMock()
        mock_renderer.frame_count = 42
        mock_gr.return_value = mock_renderer
        result = _dispatch("stop_live_render", {})
        assert result["status"] == "stopped"
        mock_renderer.stop.assert_called_once()


def test_dispatch_import_asset():
    from server_bridge import _dispatch
    with patch("server_bridge.blender_bridge") as mock_bb:
        mock_bb.send_command.return_value = {"result": "['Cube']"}
        with patch("os.path.exists", return_value=True):
            result = _dispatch("import_asset", {"file_path": "/tmp/model.glb"})
            assert result["status"] == "imported"
            assert result["format"] == ".glb"


def test_dispatch_import_unsupported():
    from server_bridge import _dispatch
    with patch("os.path.exists", return_value=True):
        with pytest.raises(ValueError, match="Unsupported import format"):
            _dispatch("import_asset", {"file_path": "/tmp/model.xyz"})


def test_dispatch_import_missing_file():
    from server_bridge import _dispatch
    with pytest.raises(FileNotFoundError):
        _dispatch("import_asset", {"file_path": "/tmp/definitely_not_real_file_12345.glb"})


def test_dispatch_auto_frame():
    from server_bridge import _dispatch
    with patch("tools.auto_camera_tool.auto_frame") as mock_af:
        result = _dispatch("auto_frame", {"preset": "hero"})
        assert result["status"] == "framed"


def test_dispatch_execute_code():
    from server_bridge import _dispatch
    with patch("server_bridge.blender_bridge") as mock_bb:
        mock_bb.send_command.return_value = {"result": "ok"}
        result = _dispatch("execute_code", {"code": "print('hello')"})
        assert "result" in result


def test_available_actions():
    """Verify all expected actions are registered."""
    from server_bridge import _dispatch
    try:
        _dispatch("__list__", {})
    except ValueError as e:
        msg = str(e)
        for action in ["prompt_to_3d", "refine", "import_asset", "start_live_render",
                        "export", "apply_material", "undo", "redo", "execute_code"]:
            assert action in msg
