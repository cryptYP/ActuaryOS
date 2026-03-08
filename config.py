"""Configuration module — env-based feature flags, API keys, tool enable/disable."""

import os


class Config:
    def __init__(self):
        self.gemini_api_key = os.environ.get("GEMINI_API_KEY", "")
        self.gemini_model = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
        self.gemini_lite_model = os.environ.get("GEMINI_LITE_MODEL", "gemini-2.5-flash-lite")
        self.gemini_enabled = os.environ.get("GEMINI_ENABLED", "true").lower() == "true"

        self.nanobana_enabled = os.environ.get("NANOBANA_ENABLED", "true").lower() == "true"

        self.overshoot_enabled = os.environ.get("OVERSHOOT_ENABLED", "true").lower() == "true"
        self.overshoot_ws_url = os.environ.get("OVERSHOOT_WS_URL", "ws://localhost:8080")

        self.lyria_enabled = os.environ.get("LYRIA_ENABLED", "false").lower() == "true"

        self.blender_host = os.environ.get("BLENDER_HOST", "localhost")
        self.blender_port = int(os.environ.get("BLENDER_PORT", "9876"))

        self.chromadb_path = os.environ.get("CHROMADB_PATH", "./design_library")

        self.browserbase_api_key = os.environ.get("BROWSERBASE_API_KEY", "")
        self.browserbase_enabled = os.environ.get("BROWSERBASE_ENABLED", "true").lower() == "true"

        self.livekit_url = os.environ.get("LIVEKIT_URL", "")
        self.livekit_api_key = os.environ.get("LIVEKIT_API_KEY", "")
        self.livekit_api_secret = os.environ.get("LIVEKIT_API_SECRET", "")
        self.livekit_enabled = os.environ.get("LIVEKIT_ENABLED", "true").lower() == "true"

        self.afterquery_enabled = os.environ.get("AFTERQUERY_ENABLED", "true").lower() == "true"

    def is_tool_enabled(self, tool_name: str) -> bool:
        return getattr(self, f"{tool_name}_enabled", False)


config = Config()
