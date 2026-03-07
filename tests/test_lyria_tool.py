import os
import sys
import importlib
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def test_lyria_not_imported_when_disabled(monkeypatch):
    monkeypatch.setenv("LYRIA_ENABLED", "false")
    import tools.lyria_tool as lt
    importlib.reload(lt)
    assert lt.is_enabled() is False


def test_lyria_enabled_when_flag_set(monkeypatch):
    monkeypatch.setenv("LYRIA_ENABLED", "true")
    import tools.lyria_tool as lt
    importlib.reload(lt)
    assert lt.is_enabled() is True


def test_generate_feedback_returns_none_when_disabled(monkeypatch):
    monkeypatch.setenv("LYRIA_ENABLED", "false")
    import tools.lyria_tool as lt
    importlib.reload(lt)
    result = lt.generate_feedback("object_moved", {"name": "Cube", "delta": [1, 0, 0]})
    assert result is None


def test_generate_feedback_returns_cue_when_enabled(monkeypatch):
    monkeypatch.setenv("LYRIA_ENABLED", "true")
    import tools.lyria_tool as lt
    importlib.reload(lt)
    result = lt.generate_feedback("object_moved", {"name": "Cube", "delta": [1, 0, 0]})
    assert result is not None
    assert result["event"] == "object_moved"
    assert "audio_cue" in result
