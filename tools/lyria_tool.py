"""Lyria 3 audio analysis + sonic feedback tool. OFF BY DEFAULT.

Lazy-loaded: zero import cost when disabled. Subscribes to event bus only when enabled.
Backend-agnostic: can swap between ElevenLabs, Suno, or native Lyria.
"""

import os
import sys
import json

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config import Config

_enabled = None
_subscribed = False


def is_enabled() -> bool:
    global _enabled
    _enabled = Config().lyria_enabled
    return _enabled


def generate_feedback(event_type: str, params: dict) -> dict | None:
    """Generate audio feedback for a scene event. Returns None if disabled."""
    if not is_enabled():
        return None

    audio_map = {
        "object_moved": {"tone": "slide", "pitch_delta": _magnitude(params.get("delta", [0, 0, 0]))},
        "object_scaled": {"tone": "swell", "pitch_delta": _magnitude(params.get("delta", [1, 1, 1])) - 1},
        "object_rotated": {"tone": "whoosh", "pitch_delta": _magnitude(params.get("delta", [0, 0, 0]))},
        "object_created": {"tone": "chime", "pitch_delta": 0},
        "object_deleted": {"tone": "thud", "pitch_delta": 0},
    }

    cue = audio_map.get(event_type)
    if not cue:
        return None

    return {
        "event": event_type,
        "audio_cue": cue,
        "object": params.get("name", "unknown"),
    }


def analyze_audio(audio_path: str) -> dict | None:
    """Analyze an audio file for mood/tempo/texture. Returns None if disabled."""
    if not is_enabled():
        return None

    try:
        import google.generativeai as genai
        from config import config
        genai.configure(api_key=config.gemini_api_key)
        model = genai.GenerativeModel("gemini-2.5-flash")

        audio_file = genai.upload_file(audio_path)
        response = model.generate_content(
            ["Analyze this audio. Return JSON: {\"mood\": str, \"tempo_bpm\": int, \"texture\": str, \"energy\": 0-1}", audio_file],
            generation_config=genai.GenerationConfig(response_mime_type="application/json"),
        )
        return json.loads(response.text.strip())
    except Exception as e:
        return {"error": str(e)}


def _magnitude(delta: list) -> float:
    return sum(d * d for d in delta) ** 0.5


def _on_event(event_type: str):
    """Create a handler for a specific event type."""
    def handler(data):
        generate_feedback(event_type, data or {})
    return handler


# Auto-subscribe to event bus if enabled
if is_enabled():
    from event_bus import bus
    _events = ["object_moved", "object_scaled", "object_rotated", "object_created", "object_deleted"]
    for evt in _events:
        bus.subscribe(evt, _on_event(evt))
    _subscribed = True
