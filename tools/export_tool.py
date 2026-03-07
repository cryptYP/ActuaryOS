"""Export tool — export Blender scenes to STL/OBJ/GLTF/FBX/USD for manufacturing, 3D printing, web viewers."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import blender_bridge

SUPPORTED_FORMATS = {
    "gltf": {"ext": ".glb", "op": "bpy.ops.export_scene.gltf(filepath='{path}', export_format='GLB')"},
    "glb": {"ext": ".glb", "op": "bpy.ops.export_scene.gltf(filepath='{path}', export_format='GLB')"},
    "obj": {"ext": ".obj", "op": "bpy.ops.wm.obj_export(filepath='{path}')"},
    "stl": {"ext": ".stl", "op": "bpy.ops.wm.stl_export(filepath='{path}')"},
    "fbx": {"ext": ".fbx", "op": "bpy.ops.export_scene.fbx(filepath='{path}')"},
    "usd": {"ext": ".usdc", "op": "bpy.ops.wm.usd_export(filepath='{path}')"},
    "ply": {"ext": ".ply", "op": "bpy.ops.wm.ply_export(filepath='{path}')"},
}


def export_scene(output_path: str, fmt: str = "gltf", selected_only: bool = False) -> dict:
    """Export the current scene to a file.

    Args:
        output_path: Destination file path (extension added automatically if missing)
        fmt: One of gltf, glb, obj, stl, fbx, usd, ply
        selected_only: If True, only export selected objects
    """
    fmt = fmt.lower()
    if fmt not in SUPPORTED_FORMATS:
        raise ValueError(f"Unsupported format: {fmt}. Use one of: {list(SUPPORTED_FORMATS.keys())}")

    spec = SUPPORTED_FORMATS[fmt]
    abs_path = os.path.abspath(output_path)
    if not abs_path.endswith(spec["ext"]):
        abs_path += spec["ext"]

    os.makedirs(os.path.dirname(abs_path) or ".", exist_ok=True)

    select_code = ""
    if selected_only:
        select_code = "bpy.ops.object.select_all(action='DESELECT')\nfor obj in bpy.context.selected_objects:\n    obj.select_set(True)"

    export_op = spec["op"].format(path=abs_path)

    result = blender_bridge.send_command(f"""
import bpy
{select_code}
{export_op}
"{abs_path}"
""")

    if os.path.exists(abs_path):
        return {"status": "success", "path": abs_path, "size_bytes": os.path.getsize(abs_path), "format": fmt}
    return {"status": "error", "message": "Export file not created", "result": result}


def export_all_formats(output_dir: str, base_name: str = "product") -> list[dict]:
    """Export scene to all common formats (GLTF, OBJ, STL, FBX)."""
    os.makedirs(output_dir, exist_ok=True)
    results = []
    for fmt in ["gltf", "obj", "stl", "fbx"]:
        path = os.path.join(output_dir, f"{base_name}{SUPPORTED_FORMATS[fmt]['ext']}")
        try:
            r = export_scene(path, fmt=fmt)
            results.append(r)
        except Exception as e:
            results.append({"status": "error", "format": fmt, "message": str(e)})
    return results
