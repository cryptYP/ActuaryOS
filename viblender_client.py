"""Viblender client — async client for Ashmit's FastAPI backend to connect to the Viblender
WebSocket server and execute intent operations in Blender.

Usage in Ashmit's backend (apps/api/):
    from viblender_client import ViblenderClient

    client = ViblenderClient("ws://localhost:8765")
    await client.connect()

    # Execute an approved intent
    result = await client.execute_intent(
        operation="create_cube",
        target=None,
        parameters={"size": 2, "position": [0, 0, 1], "color": "blue"}
    )

    # Get live viewport frame
    frame_b64 = await client.capture_viewport()

    # Start streaming frames (call frame_callback with each frame)
    await client.start_streaming(fps=15, callback=on_frame)
"""

import asyncio
import json
import os
import sys
from typing import Any, Callable

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

try:
    import websockets
    HAS_WS = True
except ImportError:
    HAS_WS = False


class ViblenderClient:
    """Async WebSocket client that connects to the Viblender server bridge.

    Designed to be imported by the Viblender FastAPI backend.
    """

    def __init__(self, ws_url: str = "ws://localhost:8765"):
        self.ws_url = ws_url
        self._ws = None
        self._request_id = 0
        self._pending: dict[str, asyncio.Future] = {}
        self._frame_callback: Callable | None = None
        self._event_callback: Callable | None = None
        self._listener_task: asyncio.Task | None = None

    async def connect(self) -> None:
        """Connect to the Viblender WebSocket server."""
        if not HAS_WS:
            raise RuntimeError("websockets not installed. Run: pip install websockets")
        self._ws = await websockets.connect(self.ws_url)
        self._listener_task = asyncio.create_task(self._listen())

    async def disconnect(self) -> None:
        """Disconnect from the server."""
        if self._listener_task:
            self._listener_task.cancel()
            self._listener_task = None
        if self._ws:
            await self._ws.close()
            self._ws = None

    async def _listen(self) -> None:
        """Background listener that routes responses to pending futures or callbacks."""
        try:
            async for message in self._ws:
                msg = json.loads(message)
                msg_type = msg.get("type")

                if msg_type == "result" and "id" in msg:
                    future = self._pending.pop(msg["id"], None)
                    if future and not future.done():
                        future.set_result(msg.get("data"))

                elif msg_type == "error" and "id" in msg:
                    future = self._pending.pop(msg["id"], None)
                    if future and not future.done():
                        future.set_exception(RuntimeError(msg.get("message", "Unknown error")))

                elif msg_type == "frame":
                    if self._frame_callback:
                        self._frame_callback(msg.get("data"), msg.get("frame_number"))

                elif msg_type == "event":
                    if self._event_callback:
                        self._event_callback(msg.get("event"), msg.get("data"))

        except asyncio.CancelledError:
            pass
        except Exception:
            pass

    async def _send(self, action: str, params: dict = None) -> Any:
        """Send a command and wait for the result."""
        if not self._ws:
            raise RuntimeError("Not connected. Call connect() first.")

        self._request_id += 1
        request_id = str(self._request_id)

        future = asyncio.get_event_loop().create_future()
        self._pending[request_id] = future

        await self._ws.send(json.dumps({
            "action": action,
            "params": params or {},
            "id": request_id,
        }))

        return await asyncio.wait_for(future, timeout=60)

    # ------------------------------------------------------------------
    # Intent execution (for Viblender IntentService)
    # ------------------------------------------------------------------

    async def execute_intent(self, operation: str, target: str | None,
                             parameters: dict) -> dict:
        """Execute a ModelingOperation from the Viblender IntentService.

        This is the primary method Ashmit's backend calls after intent approval.
        """
        return await self._send("execute_intent", {
            "operation": operation,
            "target": target,
            "parameters": parameters,
        })

    async def execute_intent_batch(self, operations: list[dict]) -> list[dict]:
        """Execute multiple intent operations in sequence.

        Args:
            operations: List of {"operation": str, "target": str|None, "parameters": dict}
        """
        results = []
        for op in operations:
            result = await self.execute_intent(
                operation=op["operation"],
                target=op.get("target"),
                parameters=op.get("parameters", {}),
            )
            results.append(result)
        return results

    # ------------------------------------------------------------------
    # Design pipeline
    # ------------------------------------------------------------------

    async def prompt_to_3d(self, prompt: str, lite: bool = False) -> dict:
        """Generate a 3D model from text."""
        return await self._send("prompt_to_3d", {"prompt": prompt, "lite": lite})

    async def refine(self, instruction: str, lite: bool = False) -> dict:
        """Refine the current scene with natural language."""
        return await self._send("refine", {"instruction": instruction, "lite": lite})

    async def image_to_3d(self, image_path: str) -> dict:
        """Generate from reference image."""
        return await self._send("image_to_3d", {"image_path": image_path})

    async def import_asset(self, file_path: str) -> dict:
        """Import a 3D asset into Blender."""
        return await self._send("import_asset", {"file_path": file_path})

    # ------------------------------------------------------------------
    # Scene operations
    # ------------------------------------------------------------------

    async def get_scene(self) -> dict:
        """Get current scene graph."""
        return await self._send("get_scene")

    async def clear_scene(self) -> dict:
        """Clear the Blender scene."""
        return await self._send("clear_scene")

    async def apply_diff(self, diff: dict) -> dict:
        """Apply an incremental scene diff."""
        return await self._send("apply_diff", {"diff": diff})

    async def build_scene(self, scene_graph: dict) -> dict:
        """Build a full scene from a scene graph."""
        return await self._send("build_scene", {"scene_graph": scene_graph})

    async def undo(self) -> dict:
        return await self._send("undo")

    async def redo(self) -> dict:
        return await self._send("redo")

    # ------------------------------------------------------------------
    # Viewport & rendering
    # ------------------------------------------------------------------

    async def capture_viewport(self) -> str | None:
        """Capture a single viewport frame. Returns base64 PNG."""
        result = await self._send("capture_viewport")
        return result.get("image_b64") if result else None

    async def render(self, width: int = 1920, height: int = 1080,
                     engine: str = "BLENDER_EEVEE") -> dict:
        """Render the scene to an image."""
        return await self._send("render", {
            "width": width, "height": height, "engine": engine
        })

    async def start_streaming(self, fps: int = 15, width: int = 960,
                              height: int = 540,
                              callback: Callable = None) -> dict:
        """Start live viewport frame streaming.

        Args:
            fps: Frames per second
            width/height: Resolution
            callback: Called with (frame_b64: str, frame_number: int) for each frame
        """
        self._frame_callback = callback
        return await self._send("start_live_render", {
            "fps": fps, "width": width, "height": height
        })

    async def stop_streaming(self) -> dict:
        """Stop live viewport streaming."""
        self._frame_callback = None
        return await self._send("stop_live_render")

    def on_event(self, callback: Callable) -> None:
        """Register a callback for real-time events (object_moved, voice_command, etc.)."""
        self._event_callback = callback

    # ------------------------------------------------------------------
    # Visual prompting
    # ------------------------------------------------------------------

    async def visual_prompt(self, image_b64: str, mode: str = "generate",
                            instruction: str = "") -> dict:
        """Analyze an image with Gemini Vision and generate/edit a 3D scene.

        Args:
            image_b64: Base64-encoded image (PNG/JPEG)
            mode: "generate" (image->3D), "edit" (reference editing),
                  "sketch" (sketch->model), "recognize" (identify objects)
            instruction: Optional text instruction to accompany the image
        """
        return await self._send("visual_prompt", {
            "image_b64": image_b64,
            "mode": mode,
            "instruction": instruction,
        })

    async def analyze_camera_frame(self, frame_b64: str,
                                   context: dict = None) -> dict:
        """Analyze a live camera frame for real-time visual interaction.

        Args:
            frame_b64: Base64-encoded camera frame
            context: Optional dict with voice_transcript, selected_object, etc.
        """
        return await self._send("camera_frame_analyze", {
            "frame_b64": frame_b64,
            "context": context or {},
        })

    async def sketch_to_3d(self, sketch_b64: str) -> dict:
        """Convert a hand-drawn sketch to a 3D scene via Gemini Vision.

        Args:
            sketch_b64: Base64-encoded image of a hand-drawn sketch
        """
        return await self._send("sketch_to_3d", {"sketch_b64": sketch_b64})

    # ------------------------------------------------------------------
    # Tools
    # ------------------------------------------------------------------

    async def apply_material(self, object_name: str, material_name: str) -> dict:
        return await self._send("apply_material", {
            "object_name": object_name, "material_name": material_name
        })

    async def list_materials(self, category: str = None) -> dict:
        return await self._send("list_materials", {"category": category})

    async def auto_frame(self, preset: str = "hero") -> dict:
        return await self._send("auto_frame", {"preset": preset})

    async def studio_lighting(self, intensity: float = 1.0) -> dict:
        return await self._send("studio_lighting", {"intensity": intensity})

    async def export(self, output_path: str, fmt: str = "gltf") -> dict:
        return await self._send("export", {"output_path": output_path, "format": fmt})

    async def check_constraints(self) -> dict:
        return await self._send("check_constraints")

    async def generate_variations(self, prompt: str, count: int = 4) -> dict:
        return await self._send("generate_variations", {"prompt": prompt, "count": count})

    async def search_designs(self, query: str, limit: int = 5) -> dict:
        return await self._send("search_designs", {"query": query, "limit": limit})

    async def execute_code(self, code: str) -> dict:
        """Raw Blender Python execution."""
        return await self._send("execute_code", {"code": code})
