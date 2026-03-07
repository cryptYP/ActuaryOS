"""Tests for live_render_tool."""

import os
import sys
import pytest
from unittest.mock import patch, MagicMock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def test_renderer_defaults():
    from tools.live_render_tool import LiveRenderer
    r = LiveRenderer()
    assert r.fps == 15
    assert r.resolution_x == 960
    assert r.resolution_y == 540
    assert r.is_running is False
    assert r.frame_count == 0
    assert r.latest_frame is None


def test_set_fps_clamps():
    from tools.live_render_tool import LiveRenderer
    r = LiveRenderer()
    r.set_fps(0)
    assert r.fps == 1
    r.set_fps(120)
    assert r.fps == 60
    r.set_fps(30)
    assert r.fps == 30


def test_set_resolution_clamps():
    from tools.live_render_tool import LiveRenderer
    r = LiveRenderer()
    r.set_resolution(50, 50)
    assert r.resolution_x == 128
    assert r.resolution_y == 128
    r.set_resolution(5000, 5000)
    assert r.resolution_x == 3840
    assert r.resolution_y == 2160


def test_latest_frame_b64():
    from tools.live_render_tool import LiveRenderer
    r = LiveRenderer()
    assert r.latest_frame_b64 is None
    r._latest_frame = b"PNG_DATA"
    assert r.latest_frame_b64 is not None
    import base64
    assert base64.b64decode(r.latest_frame_b64) == b"PNG_DATA"


def test_capture_single_mocked():
    from tools.live_render_tool import LiveRenderer
    r = LiveRenderer()

    with patch("tools.live_render_tool.blender_bridge") as mock_bb:
        mock_bb.send_command.return_value = {"status": "ok"}
        # File won't exist so returns None
        result = r.capture_single()
        assert result is None
        mock_bb.send_command.assert_called_once()


def test_start_stop():
    from tools.live_render_tool import LiveRenderer
    r = LiveRenderer()

    with patch.object(r, "_capture_loop"):
        r.start()
        assert r.is_running is True
        r.stop()
        assert r.is_running is False
