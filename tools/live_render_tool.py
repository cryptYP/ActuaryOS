"""Live render tool — continuous viewport streaming, frame capture, and real-time preview.

Captures Blender viewport at configurable FPS and makes frames available
for streaming to the frontend via the server bridge.
"""

import base64
import io
import os
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import blender_bridge
from event_bus import bus


class LiveRenderer:
    """Continuously captures Blender viewport and emits frames."""

    def __init__(self, fps: int = 15, resolution_x: int = 960, resolution_y: int = 540):
        self.fps = fps
        self.resolution_x = resolution_x
        self.resolution_y = resolution_y
        self._running = False
        self._thread = None
        self._latest_frame: bytes | None = None
        self._frame_lock = threading.Lock()
        self._frame_count = 0
        self._capture_dir = "/tmp/vibecode_live"

    @property
    def latest_frame(self) -> bytes | None:
        """Get the most recent captured frame as PNG bytes."""
        with self._frame_lock:
            return self._latest_frame

    @property
    def latest_frame_b64(self) -> str | None:
        """Get the most recent frame as a base64-encoded string."""
        frame = self.latest_frame
        if frame:
            return base64.b64encode(frame).decode("ascii")
        return None

    @property
    def frame_count(self) -> int:
        return self._frame_count

    @property
    def is_running(self) -> bool:
        return self._running

    def start(self) -> None:
        """Start continuous viewport capture."""
        if self._running:
            return
        self._running = True
        os.makedirs(self._capture_dir, exist_ok=True)
        self._thread = threading.Thread(target=self._capture_loop, daemon=True)
        self._thread.start()
        bus.emit("live_render_started", {"fps": self.fps, "resolution": [self.resolution_x, self.resolution_y]})

    def stop(self) -> None:
        """Stop continuous capture."""
        self._running = False
        if self._thread:
            self._thread.join(timeout=5)
            self._thread = None
        bus.emit("live_render_stopped", {"frames_captured": self._frame_count})

    def set_fps(self, fps: int) -> None:
        """Adjust capture FPS (1-60)."""
        self.fps = max(1, min(60, fps))

    def set_resolution(self, width: int, height: int) -> None:
        """Adjust capture resolution."""
        self.resolution_x = max(128, min(3840, width))
        self.resolution_y = max(128, min(2160, height))

    def capture_single(self) -> bytes | None:
        """Capture a single viewport frame and return PNG bytes."""
        frame_path = os.path.join(self._capture_dir, "_live_frame.png")
        try:
            blender_bridge.send_command(f"""
import bpy
bpy.context.scene.render.resolution_x = {self.resolution_x}
bpy.context.scene.render.resolution_y = {self.resolution_y}
bpy.context.scene.render.filepath = '{frame_path}'
bpy.ops.render.opengl(write_still=True)
"frame"
""")
            if os.path.exists(frame_path):
                with open(frame_path, "rb") as f:
                    return f.read()
        except Exception:
            pass
        return None

    def _capture_loop(self) -> None:
        """Main capture loop — runs at target FPS."""
        frame_path = os.path.join(self._capture_dir, "_live_frame.png")

        while self._running:
            start = time.perf_counter()

            try:
                blender_bridge.send_command(f"""
import bpy
bpy.context.scene.render.resolution_x = {self.resolution_x}
bpy.context.scene.render.resolution_y = {self.resolution_y}
bpy.context.scene.render.filepath = '{frame_path}'
bpy.ops.render.opengl(write_still=True)
"frame"
""")
                if os.path.exists(frame_path):
                    with open(frame_path, "rb") as f:
                        frame_data = f.read()
                    with self._frame_lock:
                        self._latest_frame = frame_data
                    self._frame_count += 1
                    bus.emit("live_frame", {
                        "frame_number": self._frame_count,
                        "size": len(frame_data),
                    })
            except Exception:
                pass

            elapsed = time.perf_counter() - start
            sleep_time = max(0, (1.0 / self.fps) - elapsed)
            if sleep_time > 0:
                time.sleep(sleep_time)


# Singleton instance
_renderer: LiveRenderer | None = None


def get_renderer(fps: int = 15, resolution_x: int = 960, resolution_y: int = 540) -> LiveRenderer:
    """Get or create the singleton live renderer."""
    global _renderer
    if _renderer is None:
        _renderer = LiveRenderer(fps=fps, resolution_x=resolution_x, resolution_y=resolution_y)
    return _renderer


def start_live_render(fps: int = 15, resolution_x: int = 960, resolution_y: int = 540) -> None:
    """Start live viewport streaming."""
    renderer = get_renderer(fps, resolution_x, resolution_y)
    renderer.start()


def stop_live_render() -> None:
    """Stop live viewport streaming."""
    global _renderer
    if _renderer:
        _renderer.stop()
