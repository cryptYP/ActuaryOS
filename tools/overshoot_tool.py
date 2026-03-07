"""Overshoot.ai real-time hand tracking tool — HOT PATH (<50ms).

Maintains a persistent WebSocket to Overshoot and a dedicated TCP socket to Blender.
Transforms are double-buffered and applied in batches per frame.
"""

import json
import math
import socket
import threading
import time
import os
import sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config import config
from event_bus import bus

try:
    import asyncio
    import websockets
    HAS_WS = True
except ImportError:
    HAS_WS = False


class TransformBuffer:
    """Thread-safe double buffer for transform deltas."""

    def __init__(self):
        self._buffer: list[dict] = []
        self._lock = threading.Lock()

    def push(self, transform: dict) -> None:
        with self._lock:
            self._buffer.append(transform)

    def flush(self) -> list[dict]:
        with self._lock:
            batch = self._buffer[:]
            self._buffer.clear()
            return batch

    def flush_coalesced(self) -> dict:
        """Merge transforms per object to reduce Blender calls."""
        batch = self.flush()
        coalesced = defaultdict(lambda: defaultdict(lambda: [0.0, 0.0, 0.0]))

        for t in batch:
            obj = t["object"]
            ttype = t["type"]
            delta = t["delta"]
            for i in range(3):
                coalesced[obj][ttype][i] += delta[i]

        return {obj: dict(transforms) for obj, transforms in coalesced.items()}


class OvershootBridge:
    """Bridges Overshoot.ai WebSocket to Blender TCP socket."""

    def __init__(self, ws_url: str = None, blender_host: str = None, blender_port: int = None):
        self.ws_url = ws_url or config.overshoot_ws_url
        self.blender_host = blender_host or config.blender_host
        self.blender_port = blender_port or config.blender_port

        self.buffer = TransformBuffer()
        self._running = False
        self._blender_sock = None
        self._ws_thread = None
        self._apply_thread = None

    def start(self) -> None:
        """Start the hot path: WebSocket listener + Blender applier."""
        if self._running:
            return

        self._running = True

        # Dedicated persistent TCP socket to Blender
        self._blender_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._blender_sock.connect((self.blender_host, self.blender_port))

        # WebSocket listener thread
        self._ws_thread = threading.Thread(target=self._ws_loop, daemon=True)
        self._ws_thread.start()

        # Blender apply thread (~60fps)
        self._apply_thread = threading.Thread(target=self._apply_loop, daemon=True)
        self._apply_thread.start()

    def stop(self) -> None:
        """Stop the hot path."""
        self._running = False
        if self._blender_sock:
            try:
                self._blender_sock.close()
            except Exception:
                pass
            self._blender_sock = None

    def _ws_loop(self) -> None:
        """Listen to Overshoot WebSocket and buffer transforms."""
        if not HAS_WS:
            return

        async def _listen():
            async with websockets.connect(self.ws_url) as ws:
                while self._running:
                    try:
                        msg = await asyncio.wait_for(ws.recv(), timeout=0.1)
                        data = json.loads(msg)
                        if "type" in data and "object" in data:
                            if data["type"] == "select":
                                self._handle_select(data)
                            else:
                                self.buffer.push(data)
                    except asyncio.TimeoutError:
                        continue
                    except Exception:
                        if not self._running:
                            break
                        time.sleep(0.01)

        asyncio.run(_listen())

    def _apply_loop(self) -> None:
        """Flush buffer and apply coalesced transforms to Blender at ~60fps."""
        while self._running:
            start = time.perf_counter()

            coalesced = self.buffer.flush_coalesced()
            if coalesced:
                code_parts = ["import bpy", "import math"]
                for obj_name, transforms in coalesced.items():
                    code_parts.append(f'obj = bpy.data.objects.get("{obj_name}")')
                    code_parts.append("if obj:")
                    for ttype, delta in transforms.items():
                        code_parts.append("    " + self._transform_to_bpy(obj_name, ttype, delta))

                        event_map = {"move": "object_moved", "rotate": "object_rotated", "scale": "object_scaled"}
                        if ttype in event_map:
                            bus.emit(event_map[ttype], {"name": obj_name, "delta": delta})

                code = "\n".join(code_parts)
                self._send_to_blender(code)

            elapsed = time.perf_counter() - start
            sleep_time = max(0, 0.016 - elapsed)
            if sleep_time > 0:
                time.sleep(sleep_time)

    def _transform_to_bpy(self, obj_name: str, ttype: str, delta: list) -> str:
        """Convert a transform delta to a bpy code line."""
        if ttype == "move":
            return f"obj.location.x += {delta[0]}; obj.location.y += {delta[1]}; obj.location.z += {delta[2]}"
        elif ttype == "rotate":
            rx, ry, rz = math.radians(delta[0]), math.radians(delta[1]), math.radians(delta[2])
            return f"obj.rotation_euler.x += {rx}; obj.rotation_euler.y += {ry}; obj.rotation_euler.z += {rz}"
        elif ttype == "scale":
            return f"obj.scale.x *= {delta[0]}; obj.scale.y *= {delta[1]}; obj.scale.z *= {delta[2]}"
        return ""

    def _handle_select(self, data: dict) -> None:
        """Handle object selection from Overshoot."""
        code = f"""
import bpy
bpy.ops.object.select_all(action='DESELECT')
obj = bpy.data.objects.get("{data['object']}")
if obj:
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
"""
        self._send_to_blender(code)

    def _send_to_blender(self, code: str) -> None:
        """Send code to Blender via the dedicated persistent socket."""
        if not self._blender_sock:
            return
        try:
            msg = json.dumps({"type": "execute_code", "params": {"code": code}})
            self._blender_sock.sendall(msg.encode("utf-8"))
            self._blender_sock.settimeout(0.05)
            try:
                self._blender_sock.recv(65536)
            except socket.timeout:
                pass
            self._blender_sock.settimeout(None)
        except (BrokenPipeError, ConnectionResetError):
            try:
                self._blender_sock.close()
            except Exception:
                pass
            try:
                self._blender_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                self._blender_sock.connect((self.blender_host, self.blender_port))
            except Exception:
                self._blender_sock = None
