"""Auto camera tool — intelligent camera positioning based on scene bounding box."""

import os
import sys
import math

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import blender_bridge


PRESETS = {
    "front": {"angle_h": 0, "angle_v": 15, "name": "FrontView"},
    "three_quarter": {"angle_h": 35, "angle_v": 25, "name": "ThreeQuarterView"},
    "side": {"angle_h": 90, "angle_v": 15, "name": "SideView"},
    "top_down": {"angle_h": 0, "angle_v": 85, "name": "TopDownView"},
    "hero": {"angle_h": 40, "angle_v": 30, "name": "HeroShot"},
    "low_angle": {"angle_h": 30, "angle_v": -10, "name": "LowAngle"},
}


def auto_frame(preset: str = "hero", padding: float = 1.4) -> dict:
    """Position camera to frame all objects using a named preset.

    Args:
        preset: One of front, three_quarter, side, top_down, hero, low_angle
        padding: Multiplier for distance (1.0 = tight, 2.0 = far)

    Returns:
        dict with camera position, target, and status
    """
    if preset not in PRESETS:
        raise ValueError(f"Unknown preset: {preset}. Use one of: {list(PRESETS.keys())}")

    p = PRESETS[preset]
    return frame_scene(
        angle_h=p["angle_h"],
        angle_v=p["angle_v"],
        padding=padding,
        camera_name=p["name"],
    )


def frame_scene(angle_h: float = 40, angle_v: float = 30, padding: float = 1.4,
                camera_name: str = "AutoCamera") -> dict:
    """Position camera at given angles to perfectly frame the scene.

    Args:
        angle_h: Horizontal angle in degrees (0 = front, 90 = side)
        angle_v: Vertical angle in degrees (0 = level, 90 = top-down)
        padding: Distance multiplier
        camera_name: Name for the camera object
    """
    bounds = _get_scene_bounds()

    cx = bounds["center_x"]
    cy = bounds["center_y"]
    cz = bounds["center_z"]
    max_dim = max(bounds["size_x"], bounds["size_y"], bounds["size_z"])

    # Calculate distance for framing (approximate FOV = 50mm lens)
    distance = max_dim * padding * 1.8

    # Convert angles to radians
    h_rad = math.radians(angle_h)
    v_rad = math.radians(angle_v)

    # Camera position in spherical coordinates around scene center
    cam_x = cx + distance * math.cos(v_rad) * math.sin(h_rad)
    cam_y = cy - distance * math.cos(v_rad) * math.cos(h_rad)
    cam_z = cz + distance * math.sin(v_rad)

    result = blender_bridge.send_command(f"""
import bpy
import math

# Remove old auto camera
old = bpy.data.objects.get("{camera_name}")
if old:
    bpy.data.objects.remove(old, do_unlink=True)

# Remove old target
old_target = bpy.data.objects.get("{camera_name}_Target")
if old_target:
    bpy.data.objects.remove(old_target, do_unlink=True)

# Create camera
bpy.ops.object.camera_add(location=({cam_x}, {cam_y}, {cam_z}))
cam = bpy.context.active_object
cam.name = "{camera_name}"
cam.data.lens = 50

# Create target empty at scene center
bpy.ops.object.empty_add(location=({cx}, {cy}, {cz}))
target = bpy.context.active_object
target.name = "{camera_name}_Target"
target.hide_viewport = True

# Track-to constraint for perfect aim
constraint = cam.constraints.new(type='TRACK_TO')
constraint.target = target
constraint.track_axis = 'TRACK_NEGATIVE_Z'
constraint.up_axis = 'UP_Y'

bpy.context.scene.camera = cam
"Camera positioned"
""")

    return {
        "status": result.get("status", "unknown"),
        "camera": {"position": [cam_x, cam_y, cam_z], "name": camera_name},
        "target": [cx, cy, cz],
        "distance": distance,
        "bounds": bounds,
    }


def add_studio_lighting(intensity: float = 1.0) -> dict:
    """Add a 3-point studio lighting setup optimized for product shots."""
    result = blender_bridge.send_command(f"""
import bpy
import math

# Remove existing studio lights
for name in ["StudioKey", "StudioFill", "StudioRim", "StudioGround"]:
    old = bpy.data.objects.get(name)
    if old:
        bpy.data.objects.remove(old, do_unlink=True)

# Get scene bounds for light positioning
min_x = min_y = min_z = float('inf')
max_x = max_y = max_z = float('-inf')
for obj in bpy.context.scene.objects:
    if obj.type == 'MESH':
        for corner in obj.bound_box:
            world = obj.matrix_world @ __import__('mathutils').Vector(corner)
            min_x, min_y, min_z = min(min_x, world.x), min(min_y, world.y), min(min_z, world.z)
            max_x, max_y, max_z = max(max_x, world.x), max(max_y, world.y), max(max_z, world.z)

cx = (min_x + max_x) / 2
cy = (min_y + max_y) / 2
cz = (min_z + max_z) / 2
span = max(max_x - min_x, max_y - min_y, max_z - min_z)
d = span * 2

# Key light (warm, strong, 45° above-right)
bpy.ops.object.light_add(type='AREA', location=(cx + d * 0.7, cy - d * 0.7, cz + d * 0.8))
key = bpy.context.active_object
key.name = "StudioKey"
key.data.energy = 200 * {intensity} * (span ** 2)
key.data.color = (1.0, 0.95, 0.9)
key.data.size = span * 1.5
constraint = key.constraints.new(type='TRACK_TO')
bpy.ops.object.empty_add(location=(cx, cy, cz))
target = bpy.context.active_object
target.name = "StudioKeyTarget"
target.hide_viewport = True
constraint.target = target
constraint.track_axis = 'TRACK_NEGATIVE_Z'
constraint.up_axis = 'UP_Y'

# Fill light (cool, softer, opposite side)
bpy.ops.object.light_add(type='AREA', location=(cx - d * 0.5, cy - d * 0.3, cz + d * 0.3))
fill = bpy.context.active_object
fill.name = "StudioFill"
fill.data.energy = 80 * {intensity} * (span ** 2)
fill.data.color = (0.9, 0.95, 1.0)
fill.data.size = span * 2
constraint = fill.constraints.new(type='TRACK_TO')
constraint.target = bpy.data.objects["StudioKeyTarget"]
constraint.track_axis = 'TRACK_NEGATIVE_Z'
constraint.up_axis = 'UP_Y'

# Rim light (behind, separation)
bpy.ops.object.light_add(type='AREA', location=(cx - d * 0.2, cy + d * 0.8, cz + d * 0.6))
rim = bpy.context.active_object
rim.name = "StudioRim"
rim.data.energy = 120 * {intensity} * (span ** 2)
rim.data.color = (1.0, 1.0, 1.0)
rim.data.size = span
constraint = rim.constraints.new(type='TRACK_TO')
constraint.target = bpy.data.objects["StudioKeyTarget"]
constraint.track_axis = 'TRACK_NEGATIVE_Z'
constraint.up_axis = 'UP_Y'

"Studio lighting added"
""")
    return result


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
            world = obj.matrix_world @ __import__('mathutils').Vector(corner)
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
    try:
        import json as _json
        return _json.loads(result["result"]["result"])
    except Exception:
        return {"min": [-1, -1, 0], "max": [1, 1, 1], "size_x": 2, "size_y": 2, "size_z": 1, "center_x": 0, "center_y": 0, "center_z": 0.5}
