"""
blender_bridge.py — Clean Python wrapper for BlenderMCP TCP socket connection.
Provides functions to control Blender remotely via the BlenderMCP addon.
"""

import socket
import json
import os
from typing import Any, Optional


DEFAULT_HOST = "localhost"
DEFAULT_PORT = 9876
RECV_BUFFER = 65536
TIMEOUT = 30

# Persistent connection for reduced latency on repeated commands
_persistent_sock: socket.socket | None = None
_persistent_lock = None

try:
    import threading
    _persistent_lock = threading.Lock()
except ImportError:
    pass


def _send_raw(command: dict, host: str = DEFAULT_HOST, port: int = DEFAULT_PORT, timeout: int = TIMEOUT) -> dict:
    """Send a raw JSON command to the BlenderMCP addon and return the response."""
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(timeout)
    try:
        s.connect((host, port))
        s.sendall(json.dumps(command).encode("utf-8"))

        response = b""
        while True:
            chunk = s.recv(RECV_BUFFER)
            if not chunk:
                break
            response += chunk
            try:
                return json.loads(response.decode("utf-8"))
            except json.JSONDecodeError:
                continue
    finally:
        s.close()

    if response:
        return json.loads(response.decode("utf-8"))
    raise ConnectionError("No response from Blender")


def get_persistent_connection(host: str = DEFAULT_HOST, port: int = DEFAULT_PORT) -> socket.socket:
    """Get or create a persistent TCP connection to Blender for reduced latency."""
    global _persistent_sock
    if _persistent_lock:
        _persistent_lock.acquire()
    try:
        if _persistent_sock is None:
            _persistent_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            _persistent_sock.connect((host, port))
        return _persistent_sock
    except Exception:
        _persistent_sock = None
        raise
    finally:
        if _persistent_lock:
            _persistent_lock.release()


def send_persistent(bpy_script: str) -> dict | None:
    """Send a command via persistent connection (faster, no socket setup overhead).

    Falls back to send_command() if persistent connection fails.
    """
    try:
        sock = get_persistent_connection()
        msg = json.dumps({"type": "execute_code", "params": {"code": bpy_script}})
        sock.sendall(msg.encode("utf-8"))
        sock.settimeout(TIMEOUT)
        response = b""
        while True:
            chunk = sock.recv(RECV_BUFFER)
            if not chunk:
                break
            response += chunk
            try:
                return json.loads(response.decode("utf-8"))
            except json.JSONDecodeError:
                continue
    except (BrokenPipeError, ConnectionResetError, OSError):
        global _persistent_sock
        if _persistent_sock:
            try:
                _persistent_sock.close()
            except Exception:
                pass
            _persistent_sock = None
        return send_command(bpy_script)


def close_persistent():
    """Close the persistent connection."""
    global _persistent_sock
    if _persistent_sock:
        try:
            _persistent_sock.close()
        except Exception:
            pass
        _persistent_sock = None


def send_command(bpy_script: str) -> dict:
    """Execute arbitrary bpy Python code inside Blender and return the result."""
    result = _send_raw({"type": "execute_code", "params": {"code": bpy_script}})
    if result.get("status") == "error":
        raise RuntimeError(f"Blender error: {result.get('message', 'unknown')}")
    return result


def clear_scene() -> dict:
    """Remove all objects from the current Blender scene."""
    return send_command("""
import bpy
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

# Also purge orphan data
bpy.ops.outliner.orphans_purge(do_local_ids=True, do_linked_ids=True, do_recursive=True)
"Scene cleared"
""")


def render_scene(output_path: str, resolution_x: int = 1920, resolution_y: int = 1080, engine: str = "CYCLES", samples: int = 64) -> dict:
    """Trigger a render of the current scene and save the image to output_path."""
    abs_path = os.path.abspath(output_path)
    return send_command(f"""
import bpy

scene = bpy.context.scene
scene.render.engine = '{engine}'
scene.render.resolution_x = {resolution_x}
scene.render.resolution_y = {resolution_y}
scene.render.filepath = '{abs_path}'

if '{engine}' == 'CYCLES':
    scene.cycles.samples = {samples}
    scene.cycles.use_denoising = True

bpy.ops.render.render(write_still=True)
"Rendered to {abs_path}"
""")


# Color presets for common material names
COLOR_MAP = {
    "red": (0.8, 0.05, 0.05, 1.0),
    "green": (0.05, 0.8, 0.05, 1.0),
    "blue": (0.05, 0.05, 0.8, 1.0),
    "white": (0.9, 0.9, 0.9, 1.0),
    "black": (0.02, 0.02, 0.02, 1.0),
    "yellow": (0.9, 0.8, 0.05, 1.0),
    "orange": (0.9, 0.4, 0.05, 1.0),
    "silver": (0.8, 0.8, 0.8, 1.0),
    "gold": (0.83, 0.69, 0.22, 1.0),
    "aluminum": (0.76, 0.76, 0.76, 1.0),
}


def create_primitive(
    shape: str,
    dimensions: Optional[dict] = None,
    position: tuple = (0, 0, 0),
    color: Any = "white",
    metallic: float = 0.0,
    roughness: float = 0.5,
    name: Optional[str] = None,
) -> dict:
    """
    Create a 3D primitive shape in Blender.

    Args:
        shape: One of 'sphere', 'cube', 'cylinder', 'cone', 'torus', 'plane'
        dimensions: Dict with shape-specific params (e.g. {"radius": 1} or {"size": 2})
        position: (x, y, z) tuple
        color: Color name (str), RGBA tuple, or hex string
        metallic: 0.0 to 1.0
        roughness: 0.0 to 1.0
        name: Optional name for the object
    """
    dims = dimensions or {}
    px, py, pz = position

    # Resolve color
    if isinstance(color, str):
        if color.startswith("#"):
            hex_color = color.lstrip("#")
            r, g, b = tuple(int(hex_color[i:i+2], 16) / 255.0 for i in (0, 2, 4))
            rgba = (r, g, b, 1.0)
        else:
            rgba = COLOR_MAP.get(color.lower(), (0.9, 0.9, 0.9, 1.0))
    elif isinstance(color, (list, tuple)):
        rgba = tuple(color) if len(color) == 4 else (*color, 1.0)
    else:
        rgba = (0.9, 0.9, 0.9, 1.0)

    # Build the bpy primitive creation command
    shape_commands = {
        "sphere": lambda d: f"bpy.ops.mesh.primitive_uv_sphere_add(radius={d.get('radius', 1)}, location=({px},{py},{pz}))",
        "cube": lambda d: f"bpy.ops.mesh.primitive_cube_add(size={d.get('size', 2)}, location=({px},{py},{pz}))",
        "cylinder": lambda d: f"bpy.ops.mesh.primitive_cylinder_add(radius={d.get('radius', 1)}, depth={d.get('depth', 2)}, location=({px},{py},{pz}))",
        "cone": lambda d: f"bpy.ops.mesh.primitive_cone_add(radius1={d.get('radius1', 1)}, radius2={d.get('radius2', 0)}, depth={d.get('depth', 2)}, location=({px},{py},{pz}))",
        "torus": lambda d: f"bpy.ops.mesh.primitive_torus_add(major_radius={d.get('major_radius', 1)}, minor_radius={d.get('minor_radius', 0.25)}, location=({px},{py},{pz}))",
        "plane": lambda d: f"bpy.ops.mesh.primitive_plane_add(size={d.get('size', 2)}, location=({px},{py},{pz}))",
    }

    if shape.lower() not in shape_commands:
        raise ValueError(f"Unknown shape: {shape}. Use one of: {list(shape_commands.keys())}")

    create_cmd = shape_commands[shape.lower()](dims)
    obj_name = name or f"{shape.capitalize()}"

    code = f"""
import bpy

{create_cmd}
obj = bpy.context.active_object
obj.name = "{obj_name}"

# Smooth shading for curved surfaces
if "{shape.lower()}" in ("sphere", "cylinder", "cone", "torus"):
    bpy.ops.object.shade_smooth()

# Create and assign material
mat = bpy.data.materials.new(name="{obj_name}_Material")
mat.use_nodes = True
bsdf = mat.node_tree.nodes.get("Principled BSDF")
bsdf.inputs["Base Color"].default_value = {rgba}
bsdf.inputs["Metallic"].default_value = {metallic}
bsdf.inputs["Roughness"].default_value = {roughness}
obj.data.materials.append(mat)

"{obj_name} created"
"""
    return send_command(code)


def import_asset(file_path: str) -> dict:
    """Import a 3D asset file into the current Blender scene.

    Supports: .glb, .gltf, .obj, .fbx, .stl, .usd, .usdc, .usda, .ply
    """
    abs_path = os.path.abspath(file_path)
    ext = os.path.splitext(abs_path)[1].lower()

    import_commands = {
        ".glb": f"bpy.ops.import_scene.gltf(filepath='{abs_path}')",
        ".gltf": f"bpy.ops.import_scene.gltf(filepath='{abs_path}')",
        ".obj": f"bpy.ops.wm.obj_import(filepath='{abs_path}')",
        ".fbx": f"bpy.ops.import_scene.fbx(filepath='{abs_path}')",
        ".stl": f"bpy.ops.wm.stl_import(filepath='{abs_path}')",
        ".usd": f"bpy.ops.wm.usd_import(filepath='{abs_path}')",
        ".usdc": f"bpy.ops.wm.usd_import(filepath='{abs_path}')",
        ".usda": f"bpy.ops.wm.usd_import(filepath='{abs_path}')",
        ".ply": f"bpy.ops.wm.ply_import(filepath='{abs_path}')",
    }

    if ext not in import_commands:
        raise ValueError(f"Unsupported import format: {ext}. Supported: {list(import_commands.keys())}")

    return send_command(f"""
import bpy
before = set(o.name for o in bpy.data.objects)
{import_commands[ext]}
after = set(o.name for o in bpy.data.objects)
new_objects = list(after - before)
str(new_objects)
""")
