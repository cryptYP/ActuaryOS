"""
scene_builder.py — Converts Gemini scene graph JSON into Blender commands via blender_bridge.
"""

import math
import blender_bridge
from typing import Any


def build_scene(scene_graph: dict) -> dict:
    """
    Take a scene graph JSON (from Gemini) and build it in Blender.

    Args:
        scene_graph: Dict with 'parts', 'camera', and 'lighting' keys

    Returns:
        dict with status of each step
    """
    results = {"parts": [], "camera": None, "lighting": [], "viewport": None}

    # 1. Clear the scene
    blender_bridge.clear_scene()

    # 2. Create each part
    for part in scene_graph.get("parts", []):
        result = _create_part(part)
        results["parts"].append({"name": part["name"], "result": result})

    # 3. Set up camera
    if "camera" in scene_graph:
        results["camera"] = _setup_camera(scene_graph["camera"])

    # 4. Set up lighting
    for light in scene_graph.get("lighting", []):
        result = _setup_light(light)
        results["lighting"].append(result)

    # 5. Switch viewport to material preview
    results["viewport"] = _set_viewport_material_preview()

    return results


def apply_diff(diff: dict) -> dict:
    """Apply incremental changes to the current Blender scene without full rebuild."""
    results = {"added": [], "modified": [], "removed": []}

    for name in diff.get("remove", []):
        result = blender_bridge.send_command(f"""
import bpy
obj = bpy.data.objects.get("{name}")
if obj:
    bpy.data.objects.remove(obj, do_unlink=True)
    "{name} removed"
else:
    "{name} not found"
""")
        results["removed"].append({"name": name, "result": result})

    for mod in diff.get("modify", []):
        name = mod["name"]
        lines = ["import bpy", "import math", f'obj = bpy.data.objects.get("{name}")', "if obj:"]

        if "position" in mod:
            p = mod["position"]
            lines.append(f"    obj.location = ({p[0]}, {p[1]}, {p[2]})")
        if "rotation" in mod:
            r = mod["rotation"]
            lines.append(f"    obj.rotation_euler = (math.radians({r[0]}), math.radians({r[1]}), math.radians({r[2]}))")
        if "scale" in mod:
            s = mod["scale"]
            lines.append(f"    obj.scale = ({s[0]}, {s[1]}, {s[2]})")
        if "color" in mod or "metallic" in mod or "roughness" in mod:
            lines.append("    if obj.data.materials:")
            lines.append("        mat = obj.data.materials[0]")
            lines.append('        bsdf = mat.node_tree.nodes.get("Principled BSDF")')
            if "color" in mod:
                c = mod["color"]
                if isinstance(c, str):
                    c = blender_bridge.COLOR_MAP.get(c.lower(), (0.9, 0.9, 0.9, 1.0))
                elif isinstance(c, (list, tuple)) and len(c) == 3:
                    c = (*c, 1.0)
                lines.append(f'        bsdf.inputs["Base Color"].default_value = {tuple(c)}')
            if "metallic" in mod:
                lines.append(f'        bsdf.inputs["Metallic"].default_value = {mod["metallic"]}')
            if "roughness" in mod:
                lines.append(f'        bsdf.inputs["Roughness"].default_value = {mod["roughness"]}')

        lines.append(f'    "{name} modified"')
        result = blender_bridge.send_command("\n".join(lines))
        results["modified"].append({"name": name, "result": result})

    for part in diff.get("add", []):
        result = _create_part(part)
        results["added"].append({"name": part["name"], "result": result})

    return results


def _create_part(part: dict) -> dict:
    """Create a single part from the scene graph."""
    shape = part["shape"]
    dims = part.get("dimensions", {})
    pos = tuple(part.get("position", [0, 0, 0]))
    rotation = part.get("rotation", [0, 0, 0])
    scale = part.get("scale", [1, 1, 1])
    color = part.get("color", "white")
    metallic = part.get("metallic", 0.0)
    roughness = part.get("roughness", 0.5)
    name = part.get("name", shape.capitalize())

    # Resolve color to RGBA tuple
    if isinstance(color, str):
        rgba = blender_bridge.COLOR_MAP.get(color.lower(), (0.9, 0.9, 0.9, 1.0))
    elif isinstance(color, (list, tuple)):
        rgba = tuple(color) if len(color) == 4 else (*color, 1.0)
    else:
        rgba = (0.9, 0.9, 0.9, 1.0)

    # Build shape creation command
    shape_cmds = {
        "sphere": lambda d: f"bpy.ops.mesh.primitive_uv_sphere_add(radius={d.get('radius', 1)}, location={pos})",
        "cube": lambda d: f"bpy.ops.mesh.primitive_cube_add(size={d.get('size', 2)}, location={pos})",
        "cylinder": lambda d: f"bpy.ops.mesh.primitive_cylinder_add(radius={d.get('radius', 1)}, depth={d.get('depth', 2)}, location={pos})",
        "cone": lambda d: f"bpy.ops.mesh.primitive_cone_add(radius1={d.get('radius1', 1)}, radius2={d.get('radius2', 0)}, depth={d.get('depth', 2)}, location={pos})",
        "torus": lambda d: f"bpy.ops.mesh.primitive_torus_add(major_radius={d.get('major_radius', 1)}, minor_radius={d.get('minor_radius', 0.25)}, location={pos})",
        "plane": lambda d: f"bpy.ops.mesh.primitive_plane_add(size={d.get('size', 2)}, location={pos})",
    }

    if shape.lower() not in shape_cmds:
        return {"status": "error", "message": f"Unknown shape: {shape}"}

    create_cmd = shape_cmds[shape.lower()](dims)

    # Convert rotation degrees to radians
    rx = math.radians(rotation[0])
    ry = math.radians(rotation[1])
    rz = math.radians(rotation[2])

    code = f"""
import bpy
import math

{create_cmd}
obj = bpy.context.active_object
obj.name = "{name}"
obj.rotation_euler = ({rx}, {ry}, {rz})
obj.scale = ({scale[0]}, {scale[1]}, {scale[2]})

# Smooth shading for curved surfaces
if "{shape.lower()}" in ("sphere", "cylinder", "cone", "torus"):
    bpy.ops.object.shade_smooth()

# Create and assign material
mat = bpy.data.materials.new(name="{name}_Material")
mat.use_nodes = True
bsdf = mat.node_tree.nodes.get("Principled BSDF")
bsdf.inputs["Base Color"].default_value = {rgba}
bsdf.inputs["Metallic"].default_value = {metallic}
bsdf.inputs["Roughness"].default_value = {roughness}
obj.data.materials.append(mat)

"{name} created"
"""
    return blender_bridge.send_command(code)


def _setup_camera(camera: dict) -> dict:
    """Set up the scene camera."""
    pos = camera.get("position", [5, -5, 4])
    rot = camera.get("rotation", [60, 0, 45])

    rx = math.radians(rot[0])
    ry = math.radians(rot[1])
    rz = math.radians(rot[2])

    code = f"""
import bpy
import math

bpy.ops.object.camera_add(location=({pos[0]}, {pos[1]}, {pos[2]}))
cam = bpy.context.active_object
cam.name = "ProductCamera"
cam.rotation_euler = ({rx}, {ry}, {rz})
bpy.context.scene.camera = cam
"Camera set"
"""
    return blender_bridge.send_command(code)


def _setup_light(light: dict) -> dict:
    """Add a light to the scene."""
    light_type = light.get("type", "SUN")
    pos = light.get("position", [3, -3, 5])
    energy = light.get("energy", 3.0)
    color = light.get("color", [1, 1, 1])

    code = f"""
import bpy

bpy.ops.object.light_add(type='{light_type}', location=({pos[0]}, {pos[1]}, {pos[2]}))
light = bpy.context.active_object
light.data.energy = {energy}
light.data.color = ({color[0]}, {color[1]}, {color[2]})
"Light added: {light_type}"
"""
    return blender_bridge.send_command(code)


def _set_viewport_material_preview() -> dict:
    """Switch viewport to Material Preview mode."""
    return blender_bridge.send_command("""
import bpy
for area in bpy.context.screen.areas:
    if area.type == 'VIEW_3D':
        for space in area.spaces:
            if space.type == 'VIEW_3D':
                space.shading.type = 'MATERIAL'
                break
"Viewport set to Material Preview"
""")
