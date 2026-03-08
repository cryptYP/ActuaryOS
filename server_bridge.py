"""Server bridge — WebSocket server that connects the frontend UI to all Viblender tools.

The frontend connects via WebSocket. Commands come in as JSON, get routed to the
appropriate tool/orchestrator, and results + live viewport frames stream back.

Protocol:
    Client -> Server: {"action": "...", "params": {...}}
    Server -> Client: {"type": "result|frame|event|error", "data": {...}}
"""

import asyncio
import json
import os
import sys
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

try:
    import websockets
    HAS_WS = True
except ImportError:
    HAS_WS = False

import blender_bridge
import scene_builder
from orchestrator import prompt_to_3d, image_to_3d, refine, start_live_loop, stop_live_loop, get_current_scene
from config import config
from event_bus import bus
from tools.live_render_tool import get_renderer


# Connected clients
_clients: set = set()

# Voice inference engine singleton (lazily initialized)
_voice_engine = None


def _get_voice_engine():
    global _voice_engine
    if _voice_engine is None:
        from tools.voice_inference import VoiceInferenceEngine
        _voice_engine = VoiceInferenceEngine()
    return _voice_engine


# Gesture engine singleton (lazily initialized)
_gesture_engine = None


def _get_gesture_engine():
    global _gesture_engine
    if _gesture_engine is None:
        from tools.gesture_engine import GestureEngine
        _gesture_engine = GestureEngine()
    return _gesture_engine


# Multimodal inference engine singleton
_multimodal_engine = None


def _get_multimodal_engine():
    global _multimodal_engine
    if _multimodal_engine is None:
        from tools.multimodal_inference import MultimodalInferenceEngine
        _multimodal_engine = MultimodalInferenceEngine()
    return _multimodal_engine


async def handle_client(websocket):
    """Handle a single WebSocket client connection."""
    _clients.add(websocket)
    renderer = get_renderer()

    # Start streaming frames to this client
    frame_task = asyncio.create_task(_stream_frames(websocket, renderer))

    try:
        async for message in websocket:
            try:
                msg = json.loads(message)
                action = msg.get("action", "")
                params = msg.get("params", {})
                request_id = msg.get("id")

                result = await asyncio.get_event_loop().run_in_executor(
                    None, lambda: _dispatch(action, params)
                )

                response = {"type": "result", "action": action, "data": result}
                if request_id:
                    response["id"] = request_id

                await websocket.send(json.dumps(response, default=str))

            except json.JSONDecodeError:
                await websocket.send(json.dumps({
                    "type": "error", "message": "Invalid JSON"
                }))
            except Exception as e:
                await websocket.send(json.dumps({
                    "type": "error",
                    "action": msg.get("action", "unknown"),
                    "message": str(e),
                    "traceback": traceback.format_exc(),
                }))
    finally:
        _clients.discard(websocket)
        frame_task.cancel()


async def _stream_frames(websocket, renderer):
    """Stream live viewport frames to a client."""
    last_frame_count = 0
    while True:
        try:
            if renderer.is_running and renderer.frame_count > last_frame_count:
                frame_b64 = renderer.latest_frame_b64
                if frame_b64:
                    await websocket.send(json.dumps({
                        "type": "frame",
                        "data": frame_b64,
                        "frame_number": renderer.frame_count,
                    }))
                    last_frame_count = renderer.frame_count
            await asyncio.sleep(1.0 / max(renderer.fps, 1))
        except asyncio.CancelledError:
            break
        except Exception:
            await asyncio.sleep(0.1)


def _dispatch(action: str, params: dict) -> dict:
    """Route an action to the appropriate tool/module."""
    handlers = {
        # Core design pipeline
        "prompt_to_3d": _handle_prompt_to_3d,
        "image_to_3d": _handle_image_to_3d,
        "refine": _handle_refine,
        "build_scene": _handle_build_scene,
        "apply_diff": _handle_apply_diff,

        # Live controls
        "start_live_render": _handle_start_live_render,
        "stop_live_render": _handle_stop_live_render,
        "set_live_fps": _handle_set_live_fps,
        "set_live_resolution": _handle_set_live_resolution,
        "start_live_loop": _handle_start_live_loop,
        "stop_live_loop": _handle_stop_live_loop,

        # Scene operations
        "clear_scene": _handle_clear_scene,
        "get_scene": _handle_get_scene,
        "render": _handle_render,
        "capture_viewport": _handle_capture_viewport,
        "import_asset": _handle_import_asset,

        # Tool operations
        "export": _handle_export,
        "auto_frame": _handle_auto_frame,
        "studio_lighting": _handle_studio_lighting,
        "apply_material": _handle_apply_material,
        "list_materials": _handle_list_materials,
        "undo": _handle_undo,
        "redo": _handle_redo,
        "check_constraints": _handle_check_constraints,
        "generate_variations": _handle_generate_variations,

        # Raw Blender command (escape hatch for frontend)
        "execute_code": _handle_execute_code,

        # Intent execution (Viblender integration)
        "execute_intent": _handle_execute_intent,
        "execute_intent_batch": _handle_execute_intent_batch,
        "list_scene_objects": _handle_list_scene_objects,

        # Visual prompting
        "visual_prompt": _handle_visual_prompt,
        "camera_frame_analyze": _handle_camera_frame,
        "sketch_to_3d": _handle_sketch_to_3d,
        "nanobanana_edit": _handle_nanobanana_edit,

        # Voice streaming
        "voice_interim": _handle_voice_interim,
        "voice_final": _handle_voice_final,
        "voice_reset": _handle_voice_reset,

        # Gesture recognition
        "gesture_landmarks": _handle_gesture_landmarks,
        "gesture_reset": _handle_gesture_reset,

        # Multimodal fusion
        "multimodal_fuse": _handle_multimodal_fuse,

        # Direct object management
        "delete_object": _handle_delete_object,
        "delete_selected": _handle_delete_selected,

        # Blender lifecycle
        "launch_blender": _handle_launch_blender,
        "close_blender": _handle_close_blender,
        "blender_status": _handle_blender_status,

        # Query
        "search_designs": _handle_search_designs,
        "design_stats": _handle_design_stats,
    }

    handler = handlers.get(action)
    if not handler:
        raise ValueError(f"Unknown action: {action}. Available: {list(handlers.keys())}")
    return handler(params)


# --- Core pipeline handlers ---

def _handle_prompt_to_3d(params: dict) -> dict:
    result = prompt_to_3d(params["prompt"], lite=params.get("lite", False))
    return {"scene_graph": result["scene_graph"], "status": "built"}


def _handle_image_to_3d(params: dict) -> dict:
    result = image_to_3d(params["image_path"])
    return {"scene_graph": result["scene_graph"], "status": "built"}


def _handle_refine(params: dict) -> dict:
    result = refine(
        current_scene=params.get("scene"),
        instruction=params.get("instruction", ""),
        reference_image=params.get("reference_image"),
        lite=params.get("lite", False),
    )
    return {"diff": result["diff"], "status": "refined"}


def _handle_build_scene(params: dict) -> dict:
    scene_graph = params["scene_graph"]
    result = scene_builder.build_scene(scene_graph)
    return {"status": "built", "result": result}


def _handle_apply_diff(params: dict) -> dict:
    diff = params["diff"]
    result = scene_builder.apply_diff(diff)
    return {"status": "applied", "result": result}


# --- Live controls ---

def _handle_start_live_render(params: dict) -> dict:
    renderer = get_renderer()
    renderer.set_fps(params.get("fps", 15))
    renderer.set_resolution(params.get("width", 960), params.get("height", 540))
    renderer.start()
    return {"status": "streaming", "fps": renderer.fps}


def _handle_stop_live_render(params: dict) -> dict:
    renderer = get_renderer()
    renderer.stop()
    return {"status": "stopped", "frames_captured": renderer.frame_count}


def _handle_set_live_fps(params: dict) -> dict:
    renderer = get_renderer()
    renderer.set_fps(params["fps"])
    return {"fps": renderer.fps}


def _handle_set_live_resolution(params: dict) -> dict:
    renderer = get_renderer()
    renderer.set_resolution(params["width"], params["height"])
    return {"width": renderer.resolution_x, "height": renderer.resolution_y}


def _handle_start_live_loop(params: dict) -> dict:
    start_live_loop(ws_url=params.get("ws_url"))
    return {"status": "live_loop_started"}


def _handle_stop_live_loop(params: dict) -> dict:
    stop_live_loop()
    return {"status": "live_loop_stopped"}


# --- Scene operations ---

def _handle_clear_scene(params: dict) -> dict:
    blender_bridge.clear_scene()
    return {"status": "cleared"}


def _handle_get_scene(params: dict) -> dict:
    scene = get_current_scene()
    return {"scene": scene}


def _handle_render(params: dict) -> dict:
    output = params.get("output_path", "/tmp/vibecode_render.png")
    blender_bridge.render_scene(
        output,
        resolution_x=params.get("width", 1920),
        resolution_y=params.get("height", 1080),
        engine=params.get("engine", "BLENDER_EEVEE"),
        samples=params.get("samples", 32),
    )
    if os.path.exists(output):
        import base64
        with open(output, "rb") as f:
            b64 = base64.b64encode(f.read()).decode("ascii")
        return {"status": "rendered", "path": output, "image_b64": b64}
    return {"status": "rendered", "path": output}


def _handle_capture_viewport(params: dict) -> dict:
    renderer = get_renderer()
    frame = renderer.capture_single()
    if frame:
        import base64
        return {"status": "captured", "image_b64": base64.b64encode(frame).decode("ascii")}
    return {"status": "failed"}


def _handle_import_asset(params: dict) -> dict:
    """Import a 3D asset file (GLTF/GLB/OBJ/FBX/STL/USD) into the current Blender scene."""
    file_path = params["file_path"]
    abs_path = os.path.abspath(file_path)

    if not os.path.exists(abs_path):
        raise FileNotFoundError(f"Asset file not found: {abs_path}")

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

    # Get objects before import to identify what was added
    result = blender_bridge.send_command(f"""
import bpy
before = set(o.name for o in bpy.data.objects)
{import_commands[ext]}
after = set(o.name for o in bpy.data.objects)
new_objects = list(after - before)

# Switch to material preview
for area in bpy.context.screen.areas:
    if area.type == 'VIEW_3D':
        for space in area.spaces:
            if space.type == 'VIEW_3D':
                space.shading.type = 'MATERIAL'
                break

str(new_objects)
""")

    return {"status": "imported", "format": ext, "file": abs_path, "result": result}


# --- Tool handlers ---

def _handle_export(params: dict) -> dict:
    from tools.export_tool import export_scene
    path = export_scene(params["output_path"], fmt=params.get("format", "gltf"))
    return {"status": "exported", "path": path}


def _handle_auto_frame(params: dict) -> dict:
    from tools.auto_camera_tool import auto_frame
    auto_frame(preset=params.get("preset", "hero"))
    return {"status": "framed", "preset": params.get("preset", "hero")}


def _handle_studio_lighting(params: dict) -> dict:
    from tools.auto_camera_tool import add_studio_lighting
    add_studio_lighting(intensity=params.get("intensity", 1.0))
    return {"status": "lighting_added"}


def _handle_apply_material(params: dict) -> dict:
    from tools.material_library_tool import apply_material
    apply_material(params["object_name"], params["material_name"])
    return {"status": "material_applied"}


def _handle_list_materials(params: dict) -> dict:
    from tools.material_library_tool import list_materials
    return list_materials(params.get("category"))


def _handle_undo(params: dict) -> dict:
    from tools.history_tool import SceneHistory
    # History is managed by the orchestrator; this sends undo to Blender directly
    blender_bridge.send_command("import bpy; bpy.ops.ed.undo()")
    return {"status": "undone"}


def _handle_redo(params: dict) -> dict:
    blender_bridge.send_command("import bpy; bpy.ops.ed.redo()")
    return {"status": "redone"}


def _handle_check_constraints(params: dict) -> dict:
    from tools.constraint_tool import check_scene
    scene = params.get("scene") or get_current_scene()
    if not scene:
        return {"valid": False, "issues": [{"type": "no_scene", "severity": "error", "message": "No scene loaded"}]}
    return check_scene(scene)


def _handle_generate_variations(params: dict) -> dict:
    from tools.variation_tool import generate_variations
    return {"variations": generate_variations(params["prompt"], count=params.get("count", 4))}


def _handle_execute_code(params: dict) -> dict:
    """Raw bpy code execution — escape hatch for the frontend."""
    result = blender_bridge.send_command(params["code"])
    return {"result": result}


def _handle_search_designs(params: dict) -> dict:
    from tools.chromadb_tool import search_similar
    return {"results": search_similar(params["query"], n_results=params.get("limit", 5))}


def _handle_design_stats(params: dict) -> dict:
    from tools.afterquery_tool import stats
    return stats()


# --- Intent execution (Viblender integration) ---

def _handle_execute_intent(params: dict) -> dict:
    """Execute a single ModelingOperation from Viblender's IntentService."""
    from tools.intent_adapter import execute_operation
    result = execute_operation(
        operation=params["operation"],
        target=params.get("target"),
        parameters=params.get("parameters", {}),
    )
    return {"status": "executed", "operation": params["operation"], "result": result}


def _handle_execute_intent_batch(params: dict) -> dict:
    """Execute multiple ModelingOperations in sequence."""
    from tools.intent_adapter import execute_operation
    operations = params.get("operations", [])
    results = []
    for op in operations:
        try:
            result = execute_operation(
                operation=op["operation"],
                target=op.get("target"),
                parameters=op.get("parameters", {}),
            )
            results.append({"operation": op["operation"], "status": "ok", "result": result})
        except Exception as e:
            results.append({"operation": op["operation"], "status": "error", "error": str(e)})
    return {"status": "batch_complete", "results": results, "total": len(results)}


def _handle_list_scene_objects(params: dict) -> dict:
    """List all objects in the current Blender scene with their transforms."""
    result = blender_bridge.send_command("""
import bpy
import json
objects = []
for obj in bpy.data.objects:
    if obj.type == 'MESH':
        objects.append({
            "name": obj.name,
            "type": obj.type,
            "position": list(obj.location),
            "rotation": [round(r, 4) for r in obj.rotation_euler],
            "scale": list(obj.scale),
            "visible": obj.visible_get(),
        })
json.dumps(objects)
""")
    return {"objects": result}


# --- Visual prompting handlers ---

def _handle_visual_prompt(params: dict) -> dict:
    """Analyze an image with Gemini Vision and optionally build the resulting scene."""
    from tools.visual_prompt_tool import analyze_image
    result = analyze_image(
        image_b64=params["image_b64"],
        mode=params.get("mode", "generate"),
        instruction=params.get("instruction", ""),
    )
    # If a scene_graph was returned, auto-build it in Blender
    if "scene_graph" in result:
        build_result = scene_builder.build_scene(result["scene_graph"])
        result["build_status"] = "built"
        result["build_result"] = build_result
    return result


def _handle_camera_frame(params: dict) -> dict:
    """Analyze a live camera frame and optionally build detected scene."""
    from tools.visual_prompt_tool import analyze_camera_frame
    context = params.get("context") or {}
    result = analyze_camera_frame(
        frame_b64=params["frame_b64"],
        context=context,
    )
    # If the analysis produced a scene_graph, auto-build it
    nested = result.get("result", {})
    if isinstance(nested, dict) and "scene_graph" in nested:
        build_result = scene_builder.build_scene(nested["scene_graph"])
        result["build_status"] = "built"
        result["build_result"] = build_result
    return result


def _handle_sketch_to_3d(params: dict) -> dict:
    """Convert a hand-drawn sketch to a 3D scene via Gemini Vision."""
    from tools.visual_prompt_tool import sketch_to_3d
    result = sketch_to_3d(sketch_b64=params["sketch_b64"])
    if "scene_graph" in result:
        build_result = scene_builder.build_scene(result["scene_graph"])
        result["build_status"] = "built"
        result["build_result"] = build_result
    return result


def _handle_nanobanana_edit(params: dict) -> dict:
    """NanoBanana-enhanced visual editing — deep image analysis + Gemini for precise edits."""
    from tools.visual_prompt_tool import nanobanana_enhanced_edit
    from tools.intent_adapter import execute_operation

    result = nanobanana_enhanced_edit(
        image_b64=params["image_b64"],
        instruction=params.get("instruction", ""),
        current_viewport_b64=params.get("viewport_b64"),
    )

    # Execute any operations returned
    executed = []
    for op in result.get("operations", []):
        try:
            op_result = execute_operation(
                operation=op["operation"],
                target=op.get("target"),
                parameters=op.get("parameters", {}),
            )
            executed.append({"operation": op["operation"], "status": "ok"})
        except Exception as e:
            executed.append({"operation": op["operation"], "status": "error", "error": str(e)})

    result["executed"] = executed
    return result


# --- Voice streaming handlers ---

def _handle_voice_interim(params: dict) -> dict:
    """Process an interim (non-final) voice transcript through the inference engine."""
    from tools.intent_adapter import execute_operation

    engine = _get_voice_engine()
    transcript = params["transcript"]

    engine.set_context(
        selected_object=params.get("selected_object"),
        scene_objects=params.get("scene_objects", []),
    )

    operations = engine.process_continuous(transcript, is_final=False)

    executed = []
    for op in operations:
        try:
            result = execute_operation(
                operation=op["operation"],
                target=op.get("target"),
                parameters=op.get("parameters", {}),
            )
            executed.append({"operation": op["operation"], "target": op.get("target"), "status": "ok", "result": result})
        except Exception as e:
            executed.append({"operation": op["operation"], "target": op.get("target"), "status": "error", "error": str(e)})

    return {"operations_executed": executed, "transcript": transcript}


def _handle_voice_final(params: dict) -> dict:
    """Process a final voice transcript, execute operations, and reset engine state."""
    from tools.intent_adapter import execute_operation

    engine = _get_voice_engine()
    transcript = params["transcript"]

    engine.set_context(
        selected_object=params.get("selected_object"),
        scene_objects=params.get("scene_objects", []),
    )

    # process_continuous with is_final=True returns a list and auto-resets
    operations = engine.process_continuous(transcript, is_final=True)

    executed = []
    for op in operations:
        try:
            op_result = execute_operation(
                operation=op["operation"],
                target=op.get("target"),
                parameters=op.get("parameters", {}),
            )
            executed.append({"operation": op["operation"], "target": op.get("target"), "status": "ok", "result": op_result})
        except Exception as e:
            executed.append({"operation": op["operation"], "target": op.get("target"), "status": "error", "error": str(e)})

    return {"operations_executed": executed, "transcript": transcript}


def _handle_voice_reset(params: dict) -> dict:
    """Reset the voice inference engine state."""
    engine = _get_voice_engine()
    engine.reset()
    return {"status": "reset"}


# --- Gesture recognition handlers ---

def _handle_gesture_landmarks(params: dict) -> dict:
    """Process hand landmarks from browser MediaPipe.

    Expected params::

        {
            "landmarks": [{x, y, z}, ...],   # 21 MediaPipe hand landmarks
            "handedness": "Left" | "Right",
            "selected_object": str | None,
            "scene_objects": ["Cube", "Sphere", ...]
        }

    Returns dict with executed operations and detected gesture info.
    """
    from tools.intent_adapter import execute_operation

    engine = _get_gesture_engine()
    engine.set_context(
        params.get("selected_object"),
        params.get("scene_objects", []),
    )

    operations = engine.process_landmarks(
        params["landmarks"],
        params.get("handedness", "Right"),
    )

    executed = []
    for op in operations:
        try:
            result = execute_operation(
                operation=op["operation"],
                target=op.get("target"),
                parameters=op.get("parameters", {}),
            )
            executed.append({
                "operation": op["operation"],
                "target": op.get("target"),
                "status": "ok",
                "result": result,
            })
        except Exception as e:
            executed.append({
                "operation": op["operation"],
                "target": op.get("target"),
                "status": "error",
                "error": str(e),
            })

    return {"operations_executed": executed, "gesture_count": len(executed)}


def _handle_gesture_reset(params: dict) -> dict:
    """Reset the gesture engine tracking state."""
    engine = _get_gesture_engine()
    engine.reset()
    return {"status": "reset"}


# --- Multimodal fusion handler ---

def _handle_multimodal_fuse(params: dict) -> dict:
    """Fuse voice + gesture + camera context and execute the combined intent.

    Expected params::

        {
            "transcript": str,           # voice transcript (may be empty)
            "gesture": str | None,       # detected gesture name
            "landmarks": [{x,y,z},...],  # 21 hand landmarks (optional)
            "camera_frame": str | None,  # base64 camera frame (optional)
            "selected_object": str | None,
            "scene_objects": [...]
        }
    """
    from tools.intent_adapter import execute_operation

    engine = _get_multimodal_engine()
    engine.set_context(
        params.get("selected_object"),
        params.get("scene_objects", []),
    )

    # Feed signals
    transcript = params.get("transcript", "")
    if transcript:
        engine.update_voice(transcript, params.get("selected_object"),
                           params.get("scene_objects", []))

    gesture = params.get("gesture")
    if gesture:
        engine.update_gesture(gesture, params.get("landmarks"))

    camera_frame = params.get("camera_frame")
    if camera_frame:
        engine.update_camera(camera_frame)

    # Process fused context
    operations = engine.process()

    # Execute operations
    executed = []
    for op in operations:
        # Special case: _build_scene from camera analysis
        if op["operation"] == "_build_scene":
            sg = op.get("parameters", {}).get("scene_graph")
            if sg:
                result = scene_builder.build_scene(sg)
                executed.append({"operation": "build_scene", "status": "ok", "result": result})
            continue

        try:
            result = execute_operation(
                operation=op["operation"],
                target=op.get("target"),
                parameters=op.get("parameters", {}),
            )
            executed.append({
                "operation": op["operation"],
                "target": op.get("target"),
                "status": "ok",
                "result": result,
            })
        except Exception as e:
            executed.append({
                "operation": op["operation"],
                "target": op.get("target"),
                "status": "error",
                "error": str(e),
            })

    return {
        "operations_executed": executed,
        "modalities": [m for m in ["voice", "gesture", "camera"]
                       if params.get({"voice": "transcript", "gesture": "gesture", "camera": "camera_frame"}[m])],
        "fused": len([m for m in ["voice", "gesture", "camera"]
                      if params.get({"voice": "transcript", "gesture": "gesture", "camera": "camera_frame"}[m])]) > 1,
    }


# --- Direct object management handlers ---

def _handle_delete_object(params: dict) -> dict:
    """Delete a specific object by name — used by UI delete buttons."""
    name = params.get("name", "")
    if not name:
        raise ValueError("delete_object requires a name")
    code = f"""
import bpy
obj = bpy.data.objects.get("{name}")
if obj:
    bpy.data.objects.remove(obj, do_unlink=True)
    "{name} deleted"
else:
    "{name} not found"
"""
    result = blender_bridge.send_command(code)
    bus.emit("object_deleted", {"name": name})
    return {"status": "deleted", "name": name, "result": result}


def _handle_delete_selected(params: dict) -> dict:
    """Delete all currently selected objects."""
    code = """
import bpy
names = [o.name for o in bpy.context.selected_objects]
bpy.ops.object.delete(use_global=False)
str(names)
"""
    result = blender_bridge.send_command(code)
    return {"status": "deleted", "result": result}


# --- Blender lifecycle handlers ---

def _handle_launch_blender(params: dict) -> dict:
    """Launch Blender with MCP addon and wait for connection."""
    return blender_bridge.launch_blender(
        blender_path=params.get("blender_path"),
        wait_for_connection=params.get("wait", True),
        timeout=params.get("timeout", 30),
    )


def _handle_close_blender(params: dict) -> dict:
    """Terminate the Blender process."""
    blender_bridge.close_blender()
    return {"status": "closed"}


def _handle_blender_status(params: dict) -> dict:
    """Get Blender connection status."""
    return blender_bridge.get_connection_status()


# --- Event forwarding ---

def _setup_event_forwarding():
    """Forward event bus events to all connected WebSocket clients."""
    events_to_forward = [
        "object_moved", "object_scaled", "object_rotated",
        "object_created", "object_deleted",
        "voice_command", "voice_agent_connected", "voice_agent_disconnected",
        "live_render_started", "live_render_stopped",
        "intent_executed",
        "gesture_operation",
    ]

    for event_name in events_to_forward:
        def _make_handler(name):
            def handler(data):
                msg = json.dumps({"type": "event", "event": name, "data": data}, default=str)
                for client in list(_clients):
                    try:
                        asyncio.run_coroutine_threadsafe(client.send(msg), _loop)
                    except Exception:
                        pass
            return handler
        bus.subscribe(event_name, _make_handler(event_name))


_loop = None


async def start_server(host: str = "0.0.0.0", port: int = 8765):
    """Start the WebSocket server."""
    if not HAS_WS:
        raise RuntimeError("websockets not installed. Run: pip install websockets")

    global _loop
    _loop = asyncio.get_event_loop()
    _setup_event_forwarding()

    async with websockets.serve(handle_client, host, port):
        print(f"Viblender server running on ws://{host}:{port}")
        print(f"Actions: prompt_to_3d, refine, import_asset, start_live_render, ...")
        await asyncio.Future()  # run forever


def run(host: str = "0.0.0.0", port: int = 8765):
    """Run the server (blocking)."""
    asyncio.run(start_server(host, port))


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Viblender WebSocket Server")
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    run(args.host, args.port)
