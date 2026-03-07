"""Tests for livekit_tool."""

import os
import sys
import pytest
from unittest.mock import patch, MagicMock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def test_voice_agent_parse_modify():
    from tools.livekit_tool import VoiceDesignAgent
    agent = VoiceDesignAgent()
    cmd = agent.parse_voice_command("make the base wider")
    assert cmd["action"] == "modify"
    assert cmd["target"] == "base"


def test_voice_agent_parse_add():
    from tools.livekit_tool import VoiceDesignAgent
    agent = VoiceDesignAgent()
    cmd = agent.parse_voice_command("add a handle on top")
    assert cmd["action"] == "add"
    assert cmd["target"] == "handle"


def test_voice_agent_parse_remove():
    from tools.livekit_tool import VoiceDesignAgent
    agent = VoiceDesignAgent()
    cmd = agent.parse_voice_command("delete the arm")
    assert cmd["action"] == "remove"
    assert cmd["target"] == "arm"


def test_voice_agent_parse_transform():
    from tools.livekit_tool import VoiceDesignAgent
    agent = VoiceDesignAgent()
    cmd = agent.parse_voice_command("rotate the head 45 degrees")
    assert cmd["action"] == "transform"
    assert cmd["target"] == "head"


def test_voice_agent_parse_undo():
    from tools.livekit_tool import VoiceDesignAgent
    agent = VoiceDesignAgent()
    cmd = agent.parse_voice_command("undo that")
    assert cmd["action"] == "undo"


def test_voice_agent_parse_unknown():
    from tools.livekit_tool import VoiceDesignAgent
    agent = VoiceDesignAgent()
    cmd = agent.parse_voice_command("")
    assert cmd["action"] == "unknown"


def test_voice_agent_command_history():
    from tools.livekit_tool import VoiceDesignAgent
    agent = VoiceDesignAgent()
    agent.parse_voice_command("add a base")
    agent.parse_voice_command("make it bigger")
    assert len(agent.command_history) == 2
    agent.clear_history()
    assert len(agent.command_history) == 0


def test_is_enabled_without_config():
    from tools.livekit_tool import is_enabled
    with patch("tools.livekit_tool.config") as mock_config:
        mock_config.livekit_url = ""
        mock_config.livekit_api_key = ""
        assert is_enabled() is False


def test_is_enabled_with_config():
    from tools.livekit_tool import is_enabled
    import tools.livekit_tool as mod
    if not mod.HAS_LIVEKIT:
        pytest.skip("livekit not installed")

    with patch("tools.livekit_tool.config") as mock_config:
        mock_config.livekit_url = "wss://test.livekit.cloud"
        mock_config.livekit_api_key = "test_key"
        assert is_enabled() is True
