"""Intent adapter — translates Ashmit's ModelingOperation commands into Blender actions.

Maps the Viblender IntentService operations (create_cube, move, rotate, scale,
extrude, boolean_subtract, set_material, etc.) into blender_bridge commands
that execute in the live Blender scene.

This is the bridge between the frontend/backend intent system and Blender.
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import blender_bridge
from event_bus import bus


# All operations supported by the Viblender IntentService
SUPPORTED_OPERATIONS = {
    # Primitives
    "create_cube", "create_cylinder", "create_sphere", "create_plane", "create_torus",
    "create_profile_from_reference",
    # Transforms
    "move", "rotate", "scale", "mirror", "duplicate", "duplicate_array",
    # Mesh operations
    "extrude", "inset", "bevel", "taper", "smooth", "subdivide",
    # Booleans
    "boolean_union", "boolean_subtract", "hollow",
    # Style modifiers
    "make_more_minimal", "make_more_premium", "make_more_ergonomic",
    "make_softer", "make_more_angular", "simplify_form_language",
    # Materials
    "set_material", "set_finish", "set_color", "set_colorway", "apply_studio_lighting",
    # Selection
    "select", "deselect_all", "select_all",
    # Visibility
    "hide", "show", "show_all",
    # Scene management
    "clear_scene", "delete", "rename",
    "reset_transform", "snap_to_ground", "center_origin",
    # Camera / viewport
    "focus_camera", "toggle_wireframe",
    # History
    "undo", "redo",
    # Targeting
    "target_by_semantic_label", "target_by_region", "target_by_recent_reference",
    # Semantic
    "semantic_edit",
}


def execute_operation(operation: str, target: str | None, parameters: dict) -> dict:
    """Execute a ModelingOperation in Blender.

    Args:
        operation: One of the SUPPORTED_OPERATIONS
        target: Target object name (or None for scene-level ops)
        parameters: Operation-specific parameters

    Returns:
        Dict with status and result details
    """
    if operation not in SUPPORTED_OPERATIONS:
        raise ValueError(f"Unknown operation: {operation}. Supported: {sorted(SUPPORTED_OPERATIONS)}")

    handler = _OPERATION_HANDLERS.get(operation)
    if handler is None:
        # Fall back to semantic edit via Gemini for style modifiers
        if operation.startswith("make_more_") or operation in ("simplify_form_language",):
            return _handle_semantic_edit(target, {"instruction": operation.replace("_", " ")})
        raise ValueError(f"No handler for operation: {operation}")

    result = handler(target, parameters)
    bus.emit("intent_executed", {"operation": operation, "target": target, "result": result})
    return result


# ---------------------------------------------------------------------------
# Primitive creation handlers
# ---------------------------------------------------------------------------

def _handle_create_cube(target: str | None, params: dict) -> dict:
    pos = params.get("position", [0, 0, 0])
    size = params.get("size", 2.0)
    color = params.get("color", "white")
    name = params.get("name", target or "Cube")
    return blender_bridge.create_primitive("cube", {"size": size}, tuple(pos), color, name=name)


def _handle_create_cylinder(target: str | None, params: dict) -> dict:
    pos = params.get("position", [0, 0, 0])
    radius = params.get("radius", 1.0)
    depth = params.get("depth", 2.0)
    color = params.get("color", "white")
    name = params.get("name", target or "Cylinder")
    return blender_bridge.create_primitive("cylinder", {"radius": radius, "depth": depth}, tuple(pos), color, name=name)


def _handle_create_sphere(target: str | None, params: dict) -> dict:
    pos = params.get("position", [0, 0, 0])
    radius = params.get("radius", 1.0)
    color = params.get("color", "white")
    name = params.get("name", target or "Sphere")
    return blender_bridge.create_primitive("sphere", {"radius": radius}, tuple(pos), color, name=name)


def _handle_create_plane(target: str | None, params: dict) -> dict:
    pos = params.get("position", [0, 0, 0])
    size = params.get("size", 2.0)
    color = params.get("color", "white")
    name = params.get("name", target or "Plane")
    return blender_bridge.create_primitive("plane", {"size": size}, tuple(pos), color, name=name)


def _handle_create_torus(target: str | None, params: dict) -> dict:
    pos = params.get("position", [0, 0, 0])
    major = params.get("major_radius", 1.0)
    minor = params.get("minor_radius", 0.25)
    color = params.get("color", "white")
    name = params.get("name", target or "Torus")
    return blender_bridge.create_primitive("torus", {"major_radius": major, "minor_radius": minor}, tuple(pos), color, name=name)


# ---------------------------------------------------------------------------
# Transform handlers
# ---------------------------------------------------------------------------

def _handle_move(target: str | None, params: dict) -> dict:
    if not target:
        raise ValueError("Move requires a target object")
    delta = params.get("delta", params.get("position", [0, 0, 0]))
    absolute = params.get("absolute", False)
    if absolute:
        code = f"""
import bpy
obj = bpy.data.objects.get("{target}")
if obj:
    obj.location = ({delta[0]}, {delta[1]}, {delta[2]})
    "{target} moved to {delta}"
else:
    "{target} not found"
"""
    else:
        code = f"""
import bpy
obj = bpy.data.objects.get("{target}")
if obj:
    obj.location.x += {delta[0]}
    obj.location.y += {delta[1]}
    obj.location.z += {delta[2]}
    "{target} moved by {delta}"
else:
    "{target} not found"
"""
    return blender_bridge.send_command(code)


def _handle_rotate(target: str | None, params: dict) -> dict:
    if not target:
        raise ValueError("Rotate requires a target object")
    angles = params.get("angles", params.get("rotation", [0, 0, 0]))
    rx, ry, rz = math.radians(angles[0]), math.radians(angles[1]), math.radians(angles[2])
    absolute = params.get("absolute", False)
    if absolute:
        code = f"""
import bpy
obj = bpy.data.objects.get("{target}")
if obj:
    obj.rotation_euler = ({rx}, {ry}, {rz})
    "{target} rotated"
else:
    "{target} not found"
"""
    else:
        code = f"""
import bpy
obj = bpy.data.objects.get("{target}")
if obj:
    obj.rotation_euler.x += {rx}
    obj.rotation_euler.y += {ry}
    obj.rotation_euler.z += {rz}
    "{target} rotated"
else:
    "{target} not found"
"""
    return blender_bridge.send_command(code)


def _handle_scale(target: str | None, params: dict) -> dict:
    if not target:
        raise ValueError("Scale requires a target object")
    factor = params.get("factor", params.get("scale", [1, 1, 1]))
    if isinstance(factor, (int, float)):
        factor = [factor, factor, factor]
    code = f"""
import bpy
obj = bpy.data.objects.get("{target}")
if obj:
    obj.scale.x *= {factor[0]}
    obj.scale.y *= {factor[1]}
    obj.scale.z *= {factor[2]}
    "{target} scaled by {factor}"
else:
    "{target} not found"
"""
    return blender_bridge.send_command(code)


def _handle_mirror(target: str | None, params: dict) -> dict:
    if not target:
        raise ValueError("Mirror requires a target object")
    axis = params.get("axis", "x").lower()
    axis_map = {"x": 0, "y": 1, "z": 2}
    idx = axis_map.get(axis, 0)
    code = f"""
import bpy
obj = bpy.data.objects.get("{target}")
if obj:
    obj.scale[{idx}] *= -1
    "{target} mirrored on {axis}"
else:
    "{target} not found"
"""
    return blender_bridge.send_command(code)


def _handle_duplicate(target: str | None, params: dict) -> dict:
    if not target:
        raise ValueError("Duplicate requires a target object")
    offset = params.get("offset", [2, 0, 0])
    new_name = params.get("name", f"{target}_copy")
    code = f"""
import bpy
src = bpy.data.objects.get("{target}")
if src:
    new_obj = src.copy()
    new_obj.data = src.data.copy()
    new_obj.name = "{new_name}"
    new_obj.location.x += {offset[0]}
    new_obj.location.y += {offset[1]}
    new_obj.location.z += {offset[2]}
    bpy.context.collection.objects.link(new_obj)
    "{new_name} created"
else:
    "{target} not found"
"""
    return blender_bridge.send_command(code)


# ---------------------------------------------------------------------------
# Mesh operation handlers
# ---------------------------------------------------------------------------

def _handle_extrude(target: str | None, params: dict) -> dict:
    if not target:
        raise ValueError("Extrude requires a target object")
    amount = params.get("amount", params.get("depth", 1.0))
    code = f"""
import bpy
obj = bpy.data.objects.get("{target}")
if obj:
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.extrude_region_move(TRANSFORM_OT_translate={{"value": (0, 0, {amount})}})
    bpy.ops.object.mode_set(mode='OBJECT')
    "{target} extruded by {amount}"
else:
    "{target} not found"
"""
    return blender_bridge.send_command(code)


def _handle_bevel(target: str | None, params: dict) -> dict:
    if not target:
        raise ValueError("Bevel requires a target object")
    width = params.get("width", params.get("amount", 0.1))
    segments = params.get("segments", 3)
    code = f"""
import bpy
obj = bpy.data.objects.get("{target}")
if obj:
    mod = obj.modifiers.new(name="Bevel", type='BEVEL')
    mod.width = {width}
    mod.segments = {segments}
    "{target} beveled"
else:
    "{target} not found"
"""
    return blender_bridge.send_command(code)


def _handle_smooth(target: str | None, params: dict) -> dict:
    if not target:
        raise ValueError("Smooth requires a target object")
    iterations = params.get("iterations", params.get("factor", 2))
    code = f"""
import bpy
obj = bpy.data.objects.get("{target}")
if obj:
    mod = obj.modifiers.new(name="Smooth", type='SMOOTH')
    mod.iterations = {iterations}
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.shade_smooth()
    "{target} smoothed"
else:
    "{target} not found"
"""
    return blender_bridge.send_command(code)


def _handle_subdivide(target: str | None, params: dict) -> dict:
    if not target:
        raise ValueError("Subdivide requires a target object")
    levels = params.get("levels", params.get("cuts", 2))
    code = f"""
import bpy
obj = bpy.data.objects.get("{target}")
if obj:
    mod = obj.modifiers.new(name="Subdivision", type='SUBSURF')
    mod.levels = {levels}
    mod.render_levels = {levels}
    "{target} subdivided"
else:
    "{target} not found"
"""
    return blender_bridge.send_command(code)


def _handle_inset(target: str | None, params: dict) -> dict:
    if not target:
        raise ValueError("Inset requires a target object")
    thickness = params.get("thickness", params.get("amount", 0.1))
    code = f"""
import bpy
obj = bpy.data.objects.get("{target}")
if obj:
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.inset(thickness={thickness})
    bpy.ops.object.mode_set(mode='OBJECT')
    "{target} inset by {thickness}"
else:
    "{target} not found"
"""
    return blender_bridge.send_command(code)


# ---------------------------------------------------------------------------
# Boolean handlers
# ---------------------------------------------------------------------------

def _handle_boolean_union(target: str | None, params: dict) -> dict:
    other = params.get("other", params.get("object", ""))
    if not target or not other:
        raise ValueError("Boolean union requires target and other object")
    code = f"""
import bpy
obj = bpy.data.objects.get("{target}")
other = bpy.data.objects.get("{other}")
if obj and other:
    mod = obj.modifiers.new(name="Boolean", type='BOOLEAN')
    mod.operation = 'UNION'
    mod.object = other
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier="Boolean")
    bpy.data.objects.remove(other, do_unlink=True)
    "{target} union with {other}"
else:
    "Objects not found"
"""
    return blender_bridge.send_command(code)


def _handle_boolean_subtract(target: str | None, params: dict) -> dict:
    other = params.get("other", params.get("object", ""))
    if not target or not other:
        raise ValueError("Boolean subtract requires target and other object")
    code = f"""
import bpy
obj = bpy.data.objects.get("{target}")
other = bpy.data.objects.get("{other}")
if obj and other:
    mod = obj.modifiers.new(name="Boolean", type='BOOLEAN')
    mod.operation = 'DIFFERENCE'
    mod.object = other
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier="Boolean")
    bpy.data.objects.remove(other, do_unlink=True)
    "{target} subtract {other}"
else:
    "Objects not found"
"""
    return blender_bridge.send_command(code)


def _handle_hollow(target: str | None, params: dict) -> dict:
    if not target:
        raise ValueError("Hollow requires a target object")
    thickness = params.get("thickness", 0.1)
    code = f"""
import bpy
obj = bpy.data.objects.get("{target}")
if obj:
    mod = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    mod.thickness = -{thickness}
    mod.offset = 1
    "{target} hollowed with thickness {thickness}"
else:
    "{target} not found"
"""
    return blender_bridge.send_command(code)


# ---------------------------------------------------------------------------
# Material handlers
# ---------------------------------------------------------------------------

def _handle_set_material(target: str | None, params: dict) -> dict:
    if not target:
        raise ValueError("Set material requires a target object")
    material_name = params.get("material", params.get("name", ""))
    if material_name:
        from tools.material_library_tool import apply_material, MATERIALS
        if material_name in MATERIALS:
            apply_material(target, material_name)
            return {"status": "ok", "result": f"Applied {material_name} to {target}"}
    # Fallback: set raw PBR values
    color = params.get("color", [0.8, 0.8, 0.8, 1.0])
    metallic = params.get("metallic", 0.0)
    roughness = params.get("roughness", 0.5)
    if isinstance(color, str):
        color = blender_bridge.COLOR_MAP.get(color.lower(), (0.8, 0.8, 0.8, 1.0))
    elif isinstance(color, list) and len(color) == 3:
        color = (*color, 1.0)
    code = f"""
import bpy
obj = bpy.data.objects.get("{target}")
if obj and obj.data.materials:
    mat = obj.data.materials[0]
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = {tuple(color)}
        bsdf.inputs["Metallic"].default_value = {metallic}
        bsdf.inputs["Roughness"].default_value = {roughness}
    "{target} material updated"
elif obj:
    mat = bpy.data.materials.new(name="{target}_Material")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = {tuple(color)}
    bsdf.inputs["Metallic"].default_value = {metallic}
    bsdf.inputs["Roughness"].default_value = {roughness}
    obj.data.materials.append(mat)
    "{target} material created"
else:
    "{target} not found"
"""
    return blender_bridge.send_command(code)


def _handle_set_color(target: str | None, params: dict) -> dict:
    return _handle_set_material(target, params)


def _handle_set_colorway(target: str | None, params: dict) -> dict:
    return _handle_set_material(target, params)


def _handle_set_finish(target: str | None, params: dict) -> dict:
    return _handle_set_material(target, params)


def _handle_apply_studio_lighting(target: str | None, params: dict) -> dict:
    from tools.auto_camera_tool import add_studio_lighting
    intensity = params.get("intensity", 1.0)
    add_studio_lighting(intensity=intensity)
    return {"status": "ok", "result": "Studio lighting applied"}


# ---------------------------------------------------------------------------
# Semantic / AI-driven handlers
# ---------------------------------------------------------------------------

def _handle_semantic_edit(target: str | None, params: dict) -> dict:
    """Use Gemini to interpret a semantic edit instruction and apply it."""
    instruction = params.get("instruction", "")
    if not instruction:
        raise ValueError("Semantic edit requires an instruction")

    from tools import gemini_tool
    from orchestrator import get_current_scene

    scene = get_current_scene()
    if not scene:
        raise ValueError("No current scene for semantic edit")

    diff = gemini_tool.refine(scene, instruction)

    import scene_builder
    result = scene_builder.apply_diff(diff)
    return {"status": "ok", "diff": diff, "apply_result": result}


def _handle_create_profile_from_reference(target: str | None, params: dict) -> dict:
    """Create a shape from a reference image."""
    image_path = params.get("image_path", params.get("reference", ""))
    if not image_path:
        raise ValueError("create_profile_from_reference requires an image_path")

    from tools import reference_tool
    scene = reference_tool.from_image(image_path)

    import scene_builder
    result = scene_builder.build_scene(scene)
    return {"status": "ok", "scene": scene, "build_result": result}


def _handle_target_by_semantic_label(target: str | None, params: dict) -> dict:
    """Select objects by semantic label (e.g. 'base', 'handle')."""
    label = params.get("label", target or "")
    code = f"""
import bpy
found = []
for obj in bpy.data.objects:
    if "{label.lower()}" in obj.name.lower():
        obj.select_set(True)
        found.append(obj.name)
    else:
        obj.select_set(False)
if found:
    bpy.context.view_layer.objects.active = bpy.data.objects[found[0]]
str(found)
"""
    return blender_bridge.send_command(code)


def _handle_target_by_region(target: str | None, params: dict) -> dict:
    """Select objects in a spatial region."""
    center = params.get("center", [0, 0, 0])
    radius = params.get("radius", 2.0)
    code = f"""
import bpy
from mathutils import Vector
center = Vector(({center[0]}, {center[1]}, {center[2]}))
found = []
for obj in bpy.data.objects:
    if obj.type == 'MESH' and (obj.location - center).length < {radius}:
        obj.select_set(True)
        found.append(obj.name)
    else:
        obj.select_set(False)
if found:
    bpy.context.view_layer.objects.active = bpy.data.objects[found[0]]
str(found)
"""
    return blender_bridge.send_command(code)


def _handle_target_by_recent_reference(target: str | None, params: dict) -> dict:
    """No-op targeting — returns current selection."""
    code = """
import bpy
selected = [obj.name for obj in bpy.context.selected_objects]
str(selected)
"""
    return blender_bridge.send_command(code)


def _handle_duplicate_array(target: str | None, params: dict) -> dict:
    if not target:
        raise ValueError("Duplicate array requires a target object")
    count = params.get("count", 3)
    offset = params.get("offset", [2, 0, 0])
    code = f"""
import bpy
src = bpy.data.objects.get("{target}")
if src:
    created = []
    for i in range(1, {count} + 1):
        new_obj = src.copy()
        new_obj.data = src.data.copy()
        new_obj.name = f"{target}_{{i}}"
        new_obj.location.x += {offset[0]} * i
        new_obj.location.y += {offset[1]} * i
        new_obj.location.z += {offset[2]} * i
        bpy.context.collection.objects.link(new_obj)
        created.append(new_obj.name)
    str(created)
else:
    "{target} not found"
"""
    return blender_bridge.send_command(code)


def _handle_taper(target: str | None, params: dict) -> dict:
    if not target:
        raise ValueError("Taper requires a target object")
    factor = params.get("factor", 0.5)
    code = f"""
import bpy
obj = bpy.data.objects.get("{target}")
if obj:
    mod = obj.modifiers.new(name="SimpleDeform", type='SIMPLE_DEFORM')
    mod.deform_method = 'TAPER'
    mod.factor = {factor}
    "{target} tapered by {factor}"
else:
    "{target} not found"
"""
    return blender_bridge.send_command(code)


# ---------------------------------------------------------------------------
# Selection, visibility, scene management, camera handlers
# ---------------------------------------------------------------------------

def _handle_select(target: str | None, params: dict) -> dict:
    name = target or params.get("name", "")
    if not name:
        raise ValueError("Select requires a target object name")
    code = f"""
import bpy
obj = bpy.data.objects.get("{name}")
if obj:
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    "{name} selected"
else:
    "{name} not found"
"""
    return blender_bridge.send_command(code)


def _handle_deselect_all(target: str | None, params: dict) -> dict:
    return blender_bridge.send_command("import bpy; bpy.ops.object.select_all(action='DESELECT'); 'deselected all'")


def _handle_select_all(target: str | None, params: dict) -> dict:
    return blender_bridge.send_command("""
import bpy
bpy.ops.object.select_all(action='SELECT')
if bpy.context.selected_objects:
    bpy.context.view_layer.objects.active = bpy.context.selected_objects[0]
str(len(bpy.context.selected_objects)) + " objects selected"
""")


def _handle_hide(target: str | None, params: dict) -> dict:
    if not target:
        raise ValueError("Hide requires a target object")
    code = f"""
import bpy
obj = bpy.data.objects.get("{target}")
if obj:
    obj.hide_set(True)
    obj.hide_viewport = True
    "{target} hidden"
else:
    "{target} not found"
"""
    return blender_bridge.send_command(code)


def _handle_show(target: str | None, params: dict) -> dict:
    if not target:
        raise ValueError("Show requires a target object")
    code = f"""
import bpy
obj = bpy.data.objects.get("{target}")
if obj:
    obj.hide_set(False)
    obj.hide_viewport = False
    "{target} shown"
else:
    "{target} not found"
"""
    return blender_bridge.send_command(code)


def _handle_show_all(target: str | None, params: dict) -> dict:
    return blender_bridge.send_command("""
import bpy
count = 0
for obj in bpy.data.objects:
    if obj.hide_viewport or obj.hide_get():
        obj.hide_set(False)
        obj.hide_viewport = False
        count += 1
str(count) + " objects revealed"
""")


def _handle_delete(target: str | None, params: dict) -> dict:
    if not target:
        # Delete all selected objects
        return blender_bridge.send_command("""
import bpy
names = [o.name for o in bpy.context.selected_objects]
bpy.ops.object.delete(use_global=False)
str(names) + " deleted"
""")
    code = f"""
import bpy
obj = bpy.data.objects.get("{target}")
if obj:
    bpy.data.objects.remove(obj, do_unlink=True)
    "{target} deleted"
else:
    "{target} not found"
"""
    return blender_bridge.send_command(code)


def _handle_rename(target: str | None, params: dict) -> dict:
    new_name = params.get("name", "")
    if not target or not new_name:
        raise ValueError("Rename requires a target and new name")
    code = f"""
import bpy
obj = bpy.data.objects.get("{target}")
if obj:
    old = obj.name
    obj.name = "{new_name}"
    old + " renamed to " + obj.name
else:
    "{target} not found"
"""
    return blender_bridge.send_command(code)


def _handle_clear_scene(target: str | None, params: dict) -> dict:
    blender_bridge.clear_scene()
    return {"status": "ok", "result": "Scene cleared"}


def _handle_undo(target: str | None, params: dict) -> dict:
    blender_bridge.send_command("import bpy; bpy.ops.ed.undo()")
    return {"status": "ok", "result": "Undone"}


def _handle_redo(target: str | None, params: dict) -> dict:
    blender_bridge.send_command("import bpy; bpy.ops.ed.redo()")
    return {"status": "ok", "result": "Redone"}


def _handle_reset_transform(target: str | None, params: dict) -> dict:
    if not target:
        raise ValueError("Reset transform requires a target object")
    code = f"""
import bpy
obj = bpy.data.objects.get("{target}")
if obj:
    obj.location = (0, 0, 0)
    obj.rotation_euler = (0, 0, 0)
    obj.scale = (1, 1, 1)
    "{target} transform reset"
else:
    "{target} not found"
"""
    return blender_bridge.send_command(code)


def _handle_snap_to_ground(target: str | None, params: dict) -> dict:
    if not target:
        raise ValueError("Snap to ground requires a target object")
    code = f"""
import bpy
obj = bpy.data.objects.get("{target}")
if obj:
    # Calculate bounding box bottom in world space
    bbox = [obj.matrix_world @ (obj.bound_box[i][0:3] and __import__('mathutils').Vector(obj.bound_box[i])) for i in range(8)]
    min_z = min(v.z for v in bbox)
    obj.location.z -= min_z
    "{target} snapped to ground"
else:
    "{target} not found"
"""
    # Simpler approach that's more reliable
    code = f"""
import bpy
from mathutils import Vector
obj = bpy.data.objects.get("{target}")
if obj:
    bbox_corners = [obj.matrix_world @ Vector(corner) for corner in obj.bound_box]
    min_z = min(c.z for c in bbox_corners)
    obj.location.z -= min_z
    "{target} snapped to ground"
else:
    "{target} not found"
"""
    return blender_bridge.send_command(code)


def _handle_center_origin(target: str | None, params: dict) -> dict:
    if not target:
        raise ValueError("Center origin requires a target object")
    code = f"""
import bpy
obj = bpy.data.objects.get("{target}")
if obj:
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.origin_set(type='ORIGIN_CENTER_OF_MASS', center='MEDIAN')
    "{target} origin centered"
else:
    "{target} not found"
"""
    return blender_bridge.send_command(code)


def _handle_focus_camera(target: str | None, params: dict) -> dict:
    if target:
        code = f"""
import bpy
obj = bpy.data.objects.get("{target}")
if obj:
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    for area in bpy.context.screen.areas:
        if area.type == 'VIEW_3D':
            override = bpy.context.copy()
            override['area'] = area
            override['region'] = area.regions[-1]
            with bpy.context.temp_override(**override):
                bpy.ops.view3d.view_selected()
            break
    "{target} focused"
else:
    "{target} not found"
"""
    else:
        code = """
import bpy
for area in bpy.context.screen.areas:
    if area.type == 'VIEW_3D':
        override = bpy.context.copy()
        override['area'] = area
        override['region'] = area.regions[-1]
        with bpy.context.temp_override(**override):
            bpy.ops.view3d.view_all()
        break
"viewport framed all"
"""
    return blender_bridge.send_command(code)


def _handle_toggle_wireframe(target: str | None, params: dict) -> dict:
    code = """
import bpy
for area in bpy.context.screen.areas:
    if area.type == 'VIEW_3D':
        for space in area.spaces:
            if space.type == 'VIEW_3D':
                if space.shading.type == 'WIREFRAME':
                    space.shading.type = 'SOLID'
                else:
                    space.shading.type = 'WIREFRAME'
                break
        break
"wireframe toggled"
"""
    return blender_bridge.send_command(code)


# ---------------------------------------------------------------------------
# Handler registry
# ---------------------------------------------------------------------------

_OPERATION_HANDLERS = {
    # Primitives
    "create_cube": _handle_create_cube,
    "create_cylinder": _handle_create_cylinder,
    "create_sphere": _handle_create_sphere,
    "create_plane": _handle_create_plane,
    "create_torus": _handle_create_torus,
    "create_profile_from_reference": _handle_create_profile_from_reference,
    # Transforms
    "move": _handle_move,
    "rotate": _handle_rotate,
    "scale": _handle_scale,
    "mirror": _handle_mirror,
    "duplicate": _handle_duplicate,
    "duplicate_array": _handle_duplicate_array,
    # Mesh ops
    "extrude": _handle_extrude,
    "inset": _handle_inset,
    "bevel": _handle_bevel,
    "taper": _handle_taper,
    "smooth": _handle_smooth,
    "subdivide": _handle_subdivide,
    # Booleans
    "boolean_union": _handle_boolean_union,
    "boolean_subtract": _handle_boolean_subtract,
    "hollow": _handle_hollow,
    # Materials
    "set_material": _handle_set_material,
    "set_finish": _handle_set_finish,
    "set_color": _handle_set_color,
    "set_colorway": _handle_set_colorway,
    "apply_studio_lighting": _handle_apply_studio_lighting,
    # Selection
    "select": _handle_select,
    "deselect_all": _handle_deselect_all,
    "select_all": _handle_select_all,
    # Visibility
    "hide": _handle_hide,
    "show": _handle_show,
    "show_all": _handle_show_all,
    # Scene management
    "clear_scene": _handle_clear_scene,
    "delete": _handle_delete,
    "rename": _handle_rename,
    "reset_transform": _handle_reset_transform,
    "snap_to_ground": _handle_snap_to_ground,
    "center_origin": _handle_center_origin,
    # Camera / viewport
    "focus_camera": _handle_focus_camera,
    "toggle_wireframe": _handle_toggle_wireframe,
    # History
    "undo": _handle_undo,
    "redo": _handle_redo,
    # Targeting
    "target_by_semantic_label": _handle_target_by_semantic_label,
    "target_by_region": _handle_target_by_region,
    "target_by_recent_reference": _handle_target_by_recent_reference,
    # Semantic
    "semantic_edit": _handle_semantic_edit,
}
