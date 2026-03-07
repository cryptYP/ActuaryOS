"""Screenshot tool — viewport captures, before/after comparison, annotated exports."""

import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import blender_bridge


def capture_viewport(output_path: str = None, resolution_x: int = 1920, resolution_y: int = 1080) -> str:
    """Capture the current Blender viewport as an image.

    Args:
        output_path: Where to save (auto-generated if None)
        resolution_x/y: Resolution

    Returns:
        Path to saved screenshot
    """
    if output_path is None:
        os.makedirs("/tmp/vibecode_screenshots", exist_ok=True)
        output_path = f"/tmp/vibecode_screenshots/viewport_{int(time.time())}.png"

    abs_path = os.path.abspath(output_path)
    os.makedirs(os.path.dirname(abs_path) or ".", exist_ok=True)

    blender_bridge.send_command(f"""
import bpy
bpy.context.scene.render.resolution_x = {resolution_x}
bpy.context.scene.render.resolution_y = {resolution_y}
bpy.context.scene.render.filepath = '{abs_path}'
bpy.ops.render.opengl(write_still=True)
"Screenshot saved"
""")

    return abs_path if os.path.exists(abs_path) else None


def capture_render(output_path: str = None, resolution_x: int = 1920, resolution_y: int = 1080,
                   engine: str = "BLENDER_EEVEE", samples: int = 32) -> str:
    """Capture a full render of the scene.

    Args:
        output_path: Where to save
        resolution_x/y: Resolution
        engine: BLENDER_EEVEE or CYCLES
        samples: Samples for Cycles

    Returns:
        Path to rendered image
    """
    if output_path is None:
        os.makedirs("/tmp/vibecode_screenshots", exist_ok=True)
        output_path = f"/tmp/vibecode_screenshots/render_{int(time.time())}.png"

    blender_bridge.render_scene(output_path, resolution_x=resolution_x, resolution_y=resolution_y,
                                engine=engine, samples=samples)
    return output_path if os.path.exists(output_path) else None


def before_after(label: str = "change") -> "BeforeAfterContext":
    """Context manager that captures before and after screenshots.

    Usage:
        with before_after("made base wider") as ba:
            # modify scene
            scene_builder.apply_diff(diff)
        # ba.before_path, ba.after_path now contain screenshots
    """
    return BeforeAfterContext(label)


class BeforeAfterContext:
    """Context manager for before/after viewport comparison."""

    def __init__(self, label: str):
        self.label = label
        self.before_path: str | None = None
        self.after_path: str | None = None
        self._dir = "/tmp/vibecode_screenshots"

    def __enter__(self):
        os.makedirs(self._dir, exist_ok=True)
        ts = int(time.time())
        self.before_path = capture_viewport(
            os.path.join(self._dir, f"before_{self.label}_{ts}.png"),
            resolution_x=960, resolution_y=540
        )
        return self

    def __exit__(self, *args):
        ts = int(time.time())
        self.after_path = capture_viewport(
            os.path.join(self._dir, f"after_{self.label}_{ts}.png"),
            resolution_x=960, resolution_y=540
        )

    def create_comparison(self, output_path: str = None) -> str | None:
        """Create a side-by-side comparison image (requires Pillow)."""
        try:
            from PIL import Image

            if not self.before_path or not self.after_path:
                return None
            if not os.path.exists(self.before_path) or not os.path.exists(self.after_path):
                return None

            before = Image.open(self.before_path)
            after = Image.open(self.after_path)

            w = before.width + after.width + 20
            h = max(before.height, after.height) + 40

            comp = Image.new("RGB", (w, h), color=(30, 30, 30))
            comp.paste(before, (0, 40))
            comp.paste(after, (before.width + 20, 40))

            if output_path is None:
                output_path = os.path.join(self._dir, f"comparison_{self.label}_{int(time.time())}.png")

            comp.save(output_path)
            return output_path
        except ImportError:
            return None


def capture_all_angles(output_dir: str, resolution: int = 720) -> list[str]:
    """Capture the scene from 6 standard angles (front, back, left, right, top, perspective)."""
    from tools.auto_camera_tool import auto_frame

    os.makedirs(output_dir, exist_ok=True)
    presets = ["front", "three_quarter", "side", "top_down", "hero", "low_angle"]
    paths = []

    for preset in presets:
        auto_frame(preset=preset)
        path = os.path.join(output_dir, f"{preset}.png")
        blender_bridge.render_scene(path, resolution_x=resolution, resolution_y=resolution, engine="BLENDER_EEVEE")
        if os.path.exists(path):
            paths.append(path)

    return paths
