"""Local demo server — serves the Viblender/Viblender integration UI.

Runs on http://localhost:5173 and proxies WebSocket to server_bridge on :8765.
Serves a single-page app with:
  - Text prompt → Gemini → Blender 3D generation
  - Live viewport streaming from Blender
  - Intent execution panel (create, move, scale, rotate, etc.)
  - Material/lighting controls
  - Scene object list

Requires: server_bridge.py running on :8765, Blender with MCP on :9876
"""

import asyncio
import json
import os
import sys
from http.server import HTTPServer, SimpleHTTPRequestHandler

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

PORT = 5173
DEMO_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "demo")


class DemoHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=DEMO_DIR, **kwargs)

    def end_headers(self):
        self.send_header("Cache-Control", "no-cache")
        super().end_headers()


def run():
    os.makedirs(DEMO_DIR, exist_ok=True)
    server = HTTPServer(("0.0.0.0", PORT), DemoHandler)
    print(f"Viblender Demo running at http://localhost:{PORT}")
    print(f"WebSocket bridge: ws://localhost:8765")
    print(f"Press Ctrl+C to stop")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down.")
        server.shutdown()


if __name__ == "__main__":
    run()
