"""Tests for blender_bridge persistent connection and import_asset."""

import os
import sys
import pytest
from unittest.mock import patch, MagicMock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def test_close_persistent_no_error():
    import blender_bridge
    blender_bridge._persistent_sock = None
    blender_bridge.close_persistent()  # should not raise


def test_close_persistent_closes_socket():
    import blender_bridge
    mock_sock = MagicMock()
    blender_bridge._persistent_sock = mock_sock
    blender_bridge.close_persistent()
    mock_sock.close.assert_called_once()
    assert blender_bridge._persistent_sock is None


def test_import_asset_unsupported_format():
    import blender_bridge
    with pytest.raises(ValueError, match="Unsupported import format"):
        blender_bridge.import_asset("/tmp/model.abc")


def test_import_asset_glb():
    import blender_bridge
    with patch.object(blender_bridge, "send_command", return_value={"result": "['Imported']"}) as mock_cmd:
        blender_bridge.import_asset("/tmp/test.glb")
        call_code = mock_cmd.call_args[0][0]
        assert "import_scene.gltf" in call_code


def test_import_asset_obj():
    import blender_bridge
    with patch.object(blender_bridge, "send_command", return_value={"result": "ok"}) as mock_cmd:
        blender_bridge.import_asset("/tmp/test.obj")
        call_code = mock_cmd.call_args[0][0]
        assert "obj_import" in call_code


def test_import_asset_stl():
    import blender_bridge
    with patch.object(blender_bridge, "send_command", return_value={"result": "ok"}) as mock_cmd:
        blender_bridge.import_asset("/tmp/test.stl")
        call_code = mock_cmd.call_args[0][0]
        assert "stl_import" in call_code


def test_send_persistent_fallback():
    """If persistent connection fails, falls back to send_command."""
    import blender_bridge
    blender_bridge._persistent_sock = None

    with patch.object(blender_bridge, "get_persistent_connection", side_effect=ConnectionError):
        with patch.object(blender_bridge, "send_command", return_value={"status": "ok"}) as mock_cmd:
            result = blender_bridge.send_persistent("print('test')")
            assert result["status"] == "ok"
