"""Turntable tool — generate 360-degree product showcase animations."""

import os
import sys
import math

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import blender_bridge


def render_turntable(
    output_dir: str,
    frames: int = 36,
    resolution_x: int = 1080,
    resolution_y: int = 1080,
    engine: str = "BLENDER_EEVEE",
    samples: int = 32,
    camera_distance: float = None,
    camera_height: float = None,
    transparent_bg: bool = False,
) -> dict:
    """Render a 360-degree turntable animation of the current scene.

    Args:
        output_dir: Directory to save frame images
        frames: Number of frames (36 = 10° per frame)
        resolution_x/y: Render resolution
        engine: BLENDER_EEVEE or CYCLES
        camera_distance: Distance from origin (auto-calculated if None)
        camera_height: Camera Z height (auto-calculated if None)
        transparent_bg: If True, render with transparent background (PNG alpha)

    Returns:
        dict with frame paths and metadata
    """
    os.makedirs(output_dir, exist_ok=True)

    # Auto-calculate camera if not specified
    if camera_distance is None or camera_height is None:
        bounds = _get_scene_bounds()
        max_dim = max(bounds["size_x"], bounds["size_y"], bounds["size_z"])
        if camera_distance is None:
            camera_distance = max_dim * 2.5
        if camera_height is None:
            camera_height = bounds["center_z"] + max_dim * 0.6

    center_z = camera_height * 0.5

    # Set up turntable camera
    blender_bridge.send_command(f"""
import bpy
import math

# Remove existing turntable camera if present
old = bpy.data.objects.get("TurntableCamera")
if old:
    bpy.data.objects.remove(old, do_unlink=True)

# Create camera
bpy.ops.object.camera_add(location=({camera_distance}, 0, {camera_height}))
cam = bpy.context.active_object
cam.name = "TurntableCamera"

# Point at scene center
direction = bpy.data.objects["TurntableCamera"].location
cam.rotation_euler = (math.atan2({center_z}, {camera_distance}), 0, math.radians(90))

# Use track-to constraint for perfect aim
constraint = cam.constraints.new(type='TRACK_TO')
# Create empty at center
bpy.ops.object.empty_add(location=(0, 0, {center_z}))
target = bpy.context.active_object
target.name = "TurntableTarget"
constraint.target = target
constraint.track_axis = 'TRACK_NEGATIVE_Z'
constraint.up_axis = 'UP_Y'

bpy.context.scene.camera = cam
"Turntable camera ready"
""")

    # Render each frame
    frame_paths = []
    for i in range(frames):
        angle = (2 * math.pi * i) / frames
        x = camera_distance * math.cos(angle)
        y = camera_distance * math.sin(angle)

        frame_path = os.path.join(output_dir, f"frame_{i:04d}.png")

        blender_bridge.send_command(f"""
import bpy
cam = bpy.data.objects["TurntableCamera"]
cam.location = ({x}, {y}, {camera_height})

scene = bpy.context.scene
scene.render.engine = '{engine}'
scene.render.resolution_x = {resolution_x}
scene.render.resolution_y = {resolution_y}
scene.render.filepath = '{frame_path}'
scene.render.film_transparent = {transparent_bg}

if '{engine}' == 'CYCLES':
    scene.cycles.samples = {samples}
    scene.cycles.use_denoising = True

bpy.ops.render.render(write_still=True)
"Frame {i}"
""")
        if os.path.exists(frame_path):
            frame_paths.append(frame_path)

    # Clean up
    blender_bridge.send_command("""
import bpy
for name in ["TurntableCamera", "TurntableTarget"]:
    obj = bpy.data.objects.get(name)
    if obj:
        bpy.data.objects.remove(obj, do_unlink=True)
"Turntable cleanup done"
""")

    return {
        "status": "success",
        "frames_rendered": len(frame_paths),
        "frame_paths": frame_paths,
        "output_dir": output_dir,
    }


def _get_scene_bounds() -> dict:
    """Get the bounding box of all mesh objects in the scene."""
    result = blender_bridge.send_command("""
import bpy
import json

min_x = min_y = min_z = float('inf')
max_x = max_y = max_z = float('-inf')

for obj in bpy.context.scene.objects:
    if obj.type == 'MESH':
        for corner in obj.bound_box:
            world = obj.matrix_world @ bpy.mathutils.Vector(corner) if hasattr(bpy, 'mathutils') else obj.matrix_world @ __import__('mathutils').Vector(corner)
            min_x = min(min_x, world.x)
            min_y = min(min_y, world.y)
            min_z = min(min_z, world.z)
            max_x = max(max_x, world.x)
            max_y = max(max_y, world.y)
            max_z = max(max_z, world.z)

if min_x == float('inf'):
    min_x = min_y = min_z = -1
    max_x = max_y = max_z = 1

result = {
    "min": [min_x, min_y, min_z],
    "max": [max_x, max_y, max_z],
    "size_x": max_x - min_x,
    "size_y": max_y - min_y,
    "size_z": max_z - min_z,
    "center_x": (min_x + max_x) / 2,
    "center_y": (min_y + max_y) / 2,
    "center_z": (min_z + max_z) / 2,
}
json.dumps(result)
""")
    # Parse bounds from Blender — fallback if result doesn't contain JSON
    try:
        import json as _json
        return _json.loads(result["result"]["result"])
    except Exception:
        return {"min": [-1, -1, 0], "max": [1, 1, 1], "size_x": 2, "size_y": 2, "size_z": 1, "center_x": 0, "center_y": 0, "center_z": 0.5}
