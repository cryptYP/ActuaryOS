import os
import sys
import importlib
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def test_config_loads_defaults():
    import config as cfg_mod
    importlib.reload(cfg_mod)
    cfg = cfg_mod.Config()
    assert cfg.gemini_enabled is True
    assert cfg.lyria_enabled is False
    assert cfg.overshoot_ws_url == "ws://localhost:8080"
    assert cfg.blender_host == "localhost"
    assert cfg.blender_port == 9876


def test_config_reads_env(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key-123")
    monkeypatch.setenv("OVERSHOOT_WS_URL", "ws://remote:9090")
    monkeypatch.setenv("LYRIA_ENABLED", "true")
    import config as cfg_mod
    importlib.reload(cfg_mod)
    cfg = cfg_mod.Config()
    assert cfg.gemini_api_key == "test-key-123"
    assert cfg.overshoot_ws_url == "ws://remote:9090"
    assert cfg.lyria_enabled is True


def test_config_tool_enabled():
    import config as cfg_mod
    importlib.reload(cfg_mod)
    cfg = cfg_mod.Config()
    assert cfg.is_tool_enabled("gemini") is True
    assert cfg.is_tool_enabled("lyria") is False
    assert cfg.is_tool_enabled("nanobana") is True
    assert cfg.is_tool_enabled("overshoot") is True
