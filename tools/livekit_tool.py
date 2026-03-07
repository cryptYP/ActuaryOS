"""LiveKit tool — real-time voice interface for hands-free 3D design commands."""

import asyncio
import json
import os
import sys
import threading

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config import config
from event_bus import bus

try:
    from livekit import rtc, api
    from livekit.agents import AgentSession, Agent
    HAS_LIVEKIT = True
except ImportError:
    HAS_LIVEKIT = False


def is_enabled() -> bool:
    """Check if LiveKit is available and configured."""
    return HAS_LIVEKIT and bool(config.livekit_url) and bool(config.livekit_api_key)


class VoiceDesignAgent:
    """LiveKit voice agent that processes spoken design commands.

    Listens for voice input, transcribes, interprets as design commands,
    and emits events for the orchestrator to handle.
    """

    COMMAND_MAP = {
        "make": "modify",
        "change": "modify",
        "add": "add",
        "create": "add",
        "remove": "remove",
        "delete": "remove",
        "undo": "undo",
        "redo": "redo",
        "export": "export",
        "save": "export",
        "rotate": "transform",
        "move": "transform",
        "scale": "transform",
        "bigger": "transform",
        "smaller": "transform",
    }

    def __init__(self):
        self._running = False
        self._room = None
        self._thread = None
        self._command_history: list[dict] = []

    def parse_voice_command(self, transcript: str) -> dict:
        """Parse a transcribed voice command into a structured action.

        Args:
            transcript: Raw transcription text

        Returns:
            Dict with action type, target, and parameters
        """
        words = transcript.lower().strip().split()
        if not words:
            return {"action": "unknown", "raw": transcript}

        action = "modify"
        for word in words:
            if word in self.COMMAND_MAP:
                action = self.COMMAND_MAP[word]
                break

        command = {
            "action": action,
            "raw": transcript,
            "words": words,
        }

        # Extract target object if mentioned
        known_targets = ["base", "top", "head", "arm", "leg", "body", "shade", "stem", "handle"]
        for word in words:
            if word in known_targets:
                command["target"] = word
                break

        self._command_history.append(command)
        return command

    @property
    def command_history(self) -> list[dict]:
        """Get all parsed commands from this session."""
        return list(self._command_history)

    def clear_history(self) -> None:
        """Clear command history."""
        self._command_history.clear()

    async def _connect(self, room_name: str) -> None:
        """Connect to a LiveKit room and start listening."""
        if not is_enabled():
            raise RuntimeError("LiveKit not configured. Set LIVEKIT_URL, LIVEKIT_API_KEY, LIVEKIT_API_SECRET.")

        token = api.AccessToken(config.livekit_api_key, config.livekit_api_secret)
        token.with_identity("viblender-agent")
        token.with_name("Viblender Voice Agent")
        token.with_grants(api.VideoGrants(room_join=True, room=room_name))

        self._room = rtc.Room()
        self._running = True

        @self._room.on("track_subscribed")
        def on_track(track, publication, participant):
            if track.kind == rtc.TrackKind.KIND_AUDIO:
                bus.emit("voice_track_received", {
                    "participant": participant.identity,
                    "track_sid": track.sid,
                })

        @self._room.on("data_received")
        def on_data(data, participant, kind):
            try:
                msg = json.loads(data.decode())
                if msg.get("type") == "transcript":
                    command = self.parse_voice_command(msg["text"])
                    bus.emit("voice_command", command)
            except (json.JSONDecodeError, KeyError):
                pass

        await self._room.connect(config.livekit_url, token.to_jwt())
        bus.emit("voice_agent_connected", {"room": room_name})

    async def _disconnect(self) -> None:
        """Disconnect from the LiveKit room."""
        self._running = False
        if self._room:
            await self._room.disconnect()
            self._room = None
        bus.emit("voice_agent_disconnected", {})

    def start(self, room_name: str = "viblender-studio") -> None:
        """Start the voice agent in a background thread.

        Args:
            room_name: LiveKit room name to join
        """
        if self._running:
            return

        def _run():
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                loop.run_until_complete(self._connect(room_name))
                while self._running:
                    loop.run_until_complete(asyncio.sleep(0.1))
            finally:
                loop.run_until_complete(self._disconnect())
                loop.close()

        self._thread = threading.Thread(target=_run, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        """Stop the voice agent."""
        self._running = False
        if self._thread:
            self._thread.join(timeout=5)
            self._thread = None


def create_room_token(room_name: str, identity: str, name: str = None) -> str:
    """Generate a LiveKit access token for a participant.

    Args:
        room_name: Room to join
        identity: Unique participant identity
        name: Display name

    Returns:
        JWT token string
    """
    if not is_enabled():
        raise RuntimeError("LiveKit not configured")

    token = api.AccessToken(config.livekit_api_key, config.livekit_api_secret)
    token.with_identity(identity)
    token.with_name(name or identity)
    token.with_grants(api.VideoGrants(room_join=True, room=room_name))
    return token.to_jwt()
