"""
blender_bridge.py — Clean Python wrapper for BlenderMCP TCP socket connection.
Provides functions to control Blender remotely via the BlenderMCP addon.

Can auto-launch Blender with the MCP addon enabled via launch_blender().
"""

import shutil
import socket
import json
import os
import subprocess
import sys
import time
from typing import Any, Optional


DEFAULT_HOST = "localhost"
DEFAULT_PORT = 9876
RECV_BUFFER = 65536
TIMEOUT = 30

# Blender process reference for lifecycle management
_blender_process: subprocess.Popen | None = None

# Persistent connection for reduced latency on repeated commands
_persistent_sock: socket.socket | None = None
_persistent_lock = None

try:
    import threading
    _persistent_lock = threading.Lock()
except ImportError:
    pass


# ---------------------------------------------------------------------------
# Auto-launch Blender with MCP addon
# ---------------------------------------------------------------------------

# Known Blender binary locations (macOS, Linux, Windows)
_BLENDER_SEARCH_PATHS = [
    "/Applications/Blender.app/Contents/MacOS/Blender",  # macOS
    "/usr/bin/blender",                                    # Linux
    "/usr/local/bin/blender",
    "/snap/bin/blender",
    os.path.expanduser("~/blender/blender"),
]

# MCP addon & startup script locations
_MCP_ADDON_PATHS = [
    "/private/tmp/blender_mcp_addon.py",
    "/tmp/blender_mcp_addon.py",
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "blender_mcp_addon.py"),
]

_MCP_STARTUP_PATHS = [
    "/private/tmp/blender_mcp_startup.py",
    "/tmp/blender_mcp_startup.py",
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "blender_mcp_startup.py"),
]


def find_blender() -> str | None:
    """Find the Blender binary on this system."""
    # Check PATH first
    blender_in_path = shutil.which("blender")
    if blender_in_path:
        return blender_in_path
    # Check known locations
    for path in _BLENDER_SEARCH_PATHS:
        if os.path.isfile(path) and os.access(path, os.X_OK):
            return path
    return None


def find_mcp_addon() -> str | None:
    """Find the BlenderMCP addon script."""
    for path in _MCP_ADDON_PATHS:
        if os.path.isfile(path):
            return path
    return None


def find_mcp_startup() -> str | None:
    """Find the BlenderMCP startup script."""
    for path in _MCP_STARTUP_PATHS:
        if os.path.isfile(path):
            return path
    return None


def is_blender_mcp_running(host: str = DEFAULT_HOST, port: int = DEFAULT_PORT) -> bool:
    """Check if BlenderMCP server is already listening on the expected port."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(2)
        s.connect((host, port))
        s.close()
        return True
    except (ConnectionRefusedError, OSError, socket.timeout):
        return False


def _ensure_addon_installed(addon_path: str) -> str:
    """Copy the MCP addon to Blender's addons directory if not already there.

    Returns the path where the addon was placed.
    """
    # Find Blender user addons directory
    home = os.path.expanduser("~")
    blender_versions_dir = os.path.join(home, "Library", "Application Support", "Blender")

    # Try to find the version directory
    if os.path.isdir(blender_versions_dir):
        versions = sorted(os.listdir(blender_versions_dir), reverse=True)
        for v in versions:
            addons_dir = os.path.join(blender_versions_dir, v, "scripts", "addons")
            if os.path.isdir(addons_dir) or os.path.isdir(os.path.join(blender_versions_dir, v)):
                os.makedirs(addons_dir, exist_ok=True)
                dest = os.path.join(addons_dir, "blender_mcp_addon.py")
                if not os.path.isfile(dest):
                    shutil.copy2(addon_path, dest)
                return dest

    # Linux fallback
    for base in [
        os.path.join(home, ".config", "blender"),
        os.path.join(home, ".blender"),
    ]:
        if os.path.isdir(base):
            versions = sorted(os.listdir(base), reverse=True)
            for v in versions:
                addons_dir = os.path.join(base, v, "scripts", "addons")
                os.makedirs(addons_dir, exist_ok=True)
                dest = os.path.join(addons_dir, "blender_mcp_addon.py")
                if not os.path.isfile(dest):
                    shutil.copy2(addon_path, dest)
                return dest

    return addon_path


def _create_startup_script(addon_path: str) -> str:
    """Create a temporary startup script that enables the MCP addon and starts the server."""
    import tempfile
    script = f'''import bpy
import addon_utils
import sys
import os

# Install addon if needed
addon_path = r"{addon_path}"
addon_dir = os.path.dirname(addon_path)
if addon_dir not in sys.path:
    sys.path.insert(0, addon_dir)

# Try to enable the addon
try:
    addon_utils.enable("blender_mcp_addon", default_set=True, persistent=True)
except Exception as e:
    # If enable fails, try loading it directly
    import importlib.util
    spec = importlib.util.spec_from_file_location("blender_mcp_addon", addon_path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.register()

def start_server():
    try:
        bpy.ops.blendermcp.start_server()
        print("BlenderMCP server started on port 9876")
    except Exception as e:
        print(f"Failed to start BlenderMCP: {{e}}")
        # Fallback: start server directly
        try:
            from blender_mcp_addon import BlenderMCPServer
            server = BlenderMCPServer()
            server.start()
            print("BlenderMCP server started (direct) on port 9876")
        except Exception as e2:
            print(f"Direct start also failed: {{e2}}")
    return None

bpy.app.timers.register(start_server, first_interval=2.0)
print("Viblender: MCP addon loaded, server starting in 2s...")
'''
    fd, path = tempfile.mkstemp(suffix=".py", prefix="viblender_startup_")
    with os.fdopen(fd, "w") as f:
        f.write(script)
    return path


def launch_blender(
    blender_path: str | None = None,
    host: str = DEFAULT_HOST,
    port: int = DEFAULT_PORT,
    wait_for_connection: bool = True,
    timeout: int = 30,
) -> dict:
    """Launch Blender with the MCP addon enabled and wait for connection.

    Args:
        blender_path: Path to Blender binary (auto-detected if None)
        host: MCP server host
        port: MCP server port
        wait_for_connection: Block until MCP server is reachable
        timeout: Max seconds to wait for connection

    Returns:
        {"status": "connected"|"launched"|"already_running", "blender_path": str, "pid": int}
    """
    global _blender_process

    # Check if already running
    if is_blender_mcp_running(host, port):
        return {"status": "already_running", "blender_path": "", "pid": 0}

    # Find Blender
    blender = blender_path or find_blender()
    if not blender:
        raise FileNotFoundError(
            "Blender not found. Install Blender or provide the path. "
            "Checked: PATH, " + ", ".join(_BLENDER_SEARCH_PATHS)
        )

    # Find or create startup script
    addon_path = find_mcp_addon()
    if addon_path:
        _ensure_addon_installed(addon_path)
        startup_script = _create_startup_script(addon_path)
    else:
        existing_startup = find_mcp_startup()
        if existing_startup:
            startup_script = existing_startup
        else:
            raise FileNotFoundError(
                "BlenderMCP addon not found. Place blender_mcp_addon.py in /tmp/ or project root."
            )

    # Launch Blender with the startup script
    cmd = [blender, "--python", startup_script]
    _blender_process = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )

    result = {
        "status": "launched",
        "blender_path": blender,
        "pid": _blender_process.pid,
    }

    # Wait for MCP server to come up
    if wait_for_connection:
        start = time.time()
        while time.time() - start < timeout:
            if is_blender_mcp_running(host, port):
                result["status"] = "connected"
                return result
            # Check if process died
            if _blender_process.poll() is not None:
                stdout = _blender_process.stdout.read().decode() if _blender_process.stdout else ""
                stderr = _blender_process.stderr.read().decode() if _blender_process.stderr else ""
                raise RuntimeError(
                    f"Blender exited with code {_blender_process.returncode}.\n"
                    f"stdout: {stdout[-500:]}\nstderr: {stderr[-500:]}"
                )
            time.sleep(1)
        result["status"] = "launched"  # launched but connection not confirmed

    return result


def close_blender():
    """Terminate the Blender process if we launched it."""
    global _blender_process
    if _blender_process and _blender_process.poll() is None:
        _blender_process.terminate()
        try:
            _blender_process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            _blender_process.kill()
    _blender_process = None
    close_persistent()


def get_connection_status(host: str = DEFAULT_HOST, port: int = DEFAULT_PORT) -> dict:
    """Get the current connection status to Blender."""
    running = is_blender_mcp_running(host, port)
    blender_path = find_blender()
    return {
        "connected": running,
        "blender_found": blender_path is not None,
        "blender_path": blender_path or "",
        "host": host,
        "port": port,
        "process_running": _blender_process is not None and _blender_process.poll() is None,
    }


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


def _wrap_script(bpy_script: str) -> str:
    """Wrap bare string/expression lines in print() so MCP addon captures them.

    The BlenderMCP addon's execute_code uses exec() + redirect_stdout, so bare
    expressions like '"Cube created"' don't produce output. We find all lines
    that look like standalone expressions and wrap them in print().
    """
    _SKIP_PREFIXES = (
        "if ", "else", "elif ", "for ", "while ", "def ", "class ",
        "try", "except", "finally", "with ", "return ", "raise ",
        "import ", "from ", "pass", "break", "continue", "yield",
        "print(", "#", "@",
    )

    lines = bpy_script.split("\n")
    result = []
    for line in lines:
        stripped = line.lstrip()
        if not stripped:
            result.append(line)
            continue

        # Skip control flow, imports, prints, comments, assignments
        if stripped.startswith(_SKIP_PREFIXES):
            result.append(line)
            continue

        # Skip assignments (but not == comparisons or = inside strings/f-strings)
        # Only check for = before any quote or brace
        before_quote = stripped.split('"')[0].split("'")[0].split("{")[0].split("#")[0]
        if "=" in before_quote and "==" not in before_quote and "!=" not in before_quote:
            result.append(line)
            continue

        # Skip function/method calls that aren't bare expressions we care about
        # We want to wrap: "string literal", str(...), f"...", variable_name
        # But NOT: bpy.ops.something(), obj.method(), etc.
        # Detect bare expressions: strings, f-strings, str(), json.dumps()
        first_char = stripped[0]
        is_expr = (
            first_char in ('"', "'")
            or (first_char == 'f' and len(stripped) > 1 and stripped[1] in ('"', "'"))
            or stripped.startswith("str(")
            or stripped.startswith("json.dumps(")
        )
        if is_expr:
            indent = line[:len(line) - len(stripped)]
            result.append(f"{indent}print({stripped})")
        else:
            result.append(line)

    return "\n".join(result)


def send_command(bpy_script: str) -> dict:
    """Execute arbitrary bpy Python code inside Blender and return the result."""
    wrapped = _wrap_script(bpy_script)
    result = _send_raw({"type": "execute_code", "params": {"code": wrapped}})
    if result.get("status") == "error":
        raise RuntimeError(f"Blender error: {result.get('message', 'unknown')}")
    return result


def clear_scene() -> dict:
    """Remove all objects from the current Blender scene."""
    return send_command("""
import bpy
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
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
