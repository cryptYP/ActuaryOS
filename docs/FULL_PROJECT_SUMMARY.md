# Viblender — Full Project Summary

**Repo:** https://github.com/cryptYP/Viblender
**Stack:** Python 3.11 + Blender 5.0 + Gemini AI
**Tests:** 109 passing
**License:** MIT

---

## What It Does

Viblender is an AI-powered 3D product design platform. You describe a product in natural language, and it gets built automatically in Blender. You can then refine it with reference images, hand gestures (Overshoot.ai), voice commands (LiveKit), or iterative text prompts.

**Pipeline:**
```
Text Prompt       --> Gemini AI        --> Scene Graph JSON --> Blender (via TCP)
Reference Image   --> NanoBanana Vision --> Gemini           --> Blender
Hand Gestures     --> Overshoot.ai     --> Real-time Transforms --> Blender (<50ms)
Voice Commands    --> LiveKit          --> Orchestrator      --> Blender
Web References    --> Browserbase      --> NanoBanana        --> Gemini --> Blender
Design Queries    --> AfterQuery       --> Structured Results
Similarity Search --> ChromaDB         --> Vector Matches
```

---

## 4 Design Modes

| Mode | What it does | Latency |
|------|-------------|---------|
| **Prompt -> 3D** | Text description -> Gemini generates scene graph -> built in Blender | ~5-14s |
| **Image -> 3D** | Upload reference photo -> NanoBanana analyzes -> Gemini builds | ~5-8s |
| **Refine** | Natural language edits ("make the base wider and gold") -> incremental diff applied | ~2-4s |
| **Live Loop** | Real-time hand tracking via Overshoot.ai at 60fps | <50ms |

---

## Gemini Model Support

Viblender supports multiple Gemini models with automatic switching:

| Model | Config Variable | Use Case |
|-------|----------------|----------|
| **Gemini 2.5 Flash** | `GEMINI_MODEL` (default) | Primary model — high-quality scene graph generation, complex products, detailed refinement |
| **Gemini 2.5 Pro** | `GEMINI_MODEL=gemini-2.5-pro` | Maximum quality — complex multi-part products, reference-based generation |
| **Gemini 3.1 Flash-Lite** | `GEMINI_LITE_MODEL` (default for lite mode) | Fast/cheap — simple products, rapid iteration, live refinement loops |

### Using Flash-Lite

Flash-Lite is optimized for speed and cost. Use it for:
- Quick prototyping (iterate faster, switch to Flash/Pro for final)
- Simple products with few parts
- Live refinement where latency matters more than detail
- Batch variation generation (lower cost per call)

```python
from orchestrator import prompt_to_3d, refine

# Use Flash-Lite for fast generation
result = prompt_to_3d("a simple coffee mug", lite=True)

# Use Flash-Lite for quick refinements
result = refine(instruction="make it taller", lite=True)

# Use default (2.5 Flash) for complex products
result = prompt_to_3d("a detailed ergonomic office chair with armrests and lumbar support")
```

**Via WebSocket (frontend):**
```javascript
// Use lite mode
ws.send(JSON.stringify({ action: "prompt_to_3d", params: { prompt: "a mug", lite: true } }));
ws.send(JSON.stringify({ action: "refine", params: { instruction: "add a handle", lite: true } }));
```

**Environment config:**
```bash
export GEMINI_MODEL="gemini-2.5-flash"          # Primary model
export GEMINI_LITE_MODEL="gemini-3.1-flash-lite" # Lite model
```

---

## MCP Integration

**BlenderMCP** is the only MCP used. It's a TCP socket server addon running inside Blender on port 9876. All communication to Blender goes through this:

- **Protocol:** JSON over TCP
- **Message format:** `{"type": "execute_code", "params": {"code": "bpy_python_script"}}`
- **Response:** `{"status": "ok", "result": "..."}` or `{"status": "error", "message": "..."}`
- **Connection modes:**
  - Per-command sockets (cold path) — simple, reliable
  - Persistent TCP socket (hot path) — reduced latency for live operations
  - Dedicated socket (Overshoot) — separate from cold path, <50ms

**`blender_bridge.py` wraps this with:**
- `send_command(bpy_script)` — execute arbitrary Python in Blender
- `send_persistent(bpy_script)` — same but reuses TCP connection
- `clear_scene()` — remove all objects
- `render_scene(path, resolution, engine, samples)` — full render to file
- `create_primitive(shape, dims, pos, color, metallic, roughness)` — create a 3D shape
- `import_asset(file_path)` — import GLTF/OBJ/FBX/STL/USD/PLY into scene
- `get_persistent_connection()` / `close_persistent()` — manage persistent socket

---

## Core Modules (7 files)

| File | Purpose |
|------|---------|
| `blender_bridge.py` | TCP socket wrapper for BlenderMCP — send commands, render, clear, create primitives, import assets, persistent connections |
| `gemini_client.py` | Raw Gemini API client — sends product descriptions, gets scene graph JSON. System prompt enforces exact JSON schema with parts, camera, lighting. Supports any Gemini model. |
| `scene_builder.py` | Converts scene graph JSON -> Blender commands. `build_scene()` for full rebuild, `apply_diff()` for incremental changes (add/modify/remove parts). Handles materials, rotation, scale, camera, lighting. |
| `orchestrator.py` | 4-mode router — `prompt_to_3d()`, `image_to_3d()`, `refine()`, `start_live_loop()`, `sketch_to_3d()`. Maintains current scene state. Supports `lite=True` for Gemini 3.1 Flash-Lite. |
| `config.py` | Environment-based configuration — API keys, model selection, feature flags, tool enable/disable. Supports `is_tool_enabled()` for lazy loading. |
| `event_bus.py` | Pub/sub system — `subscribe()`, `unsubscribe()`, `emit()`. Events: object_moved, object_scaled, object_rotated, object_created, object_deleted, voice_command, live_frame, etc. |
| `server_bridge.py` | **WebSocket server (ws://0.0.0.0:8765)** — bridges frontend to all 18 tools with 28 routable actions. Streams live viewport frames. Forwards event bus events to connected clients. |

---

## 18 Tool Modules

### AI Integration Tools

| Tool | What it does | Key Functions |
|------|-------------|---------------|
| `gemini_tool.py` | Scene graph generation via Gemini | `generate(prompt, lite)`, `refine(scene, instruction, lite)`, `from_reference(analysis)` |
| `nanobana_tool.py` | NanoBanana 2 visual analysis — image analysis, OpenCV enhancement (denoise + CLAHE), ArUco marker measurement, ChromaDB cross-referencing | `analyze_image()`, `analyze_viewport()`, `compare_reference()`, `enhance_image()`, `measure_from_reference()`, `cross_reference()` |
| `overshoot_tool.py` | Real-time hand tracking bridge — WebSocket listener + dedicated persistent TCP to Blender, double-buffered transform coalescing at ~60fps | `TransformBuffer` (push/flush/flush_coalesced), `OvershootBridge` (start/stop) |
| `lyria_tool.py` | Audio analysis + sonic feedback — OFF by default, lazy-loaded, zero overhead when disabled, subscribes to event bus only when LYRIA_ENABLED=true | `is_enabled()`, `generate_feedback()`, `analyze_audio()` |
| `reference_tool.py` | Generative referencing — combines NanoBanana analysis with Gemini generation | `from_image()`, `from_sketch()`, `refine_from_reference()` |
| `livekit_tool.py` | Real-time voice interface — VoiceDesignAgent parses spoken commands (add/remove/modify/transform/undo/redo), LiveKit room connection, token generation | `VoiceDesignAgent` (parse_voice_command, start/stop), `create_room_token()` |

### Data & Search Tools

| Tool | What it does | Key Functions |
|------|-------------|---------------|
| `chromadb_tool.py` | Vector similarity search with 3 collections (designs, references, prompts) | `store_design()`, `search_similar()`, `store_reference()`, `store_prompt()`, `list_collections()`, `delete_design()`, `clear_collection()` |
| `browserbase_tool.py` | Headless browser scraping — scrape product pages, download reference images, search Dribbble/Behance/Pinterest | `scrape_page()`, `screenshot_page()`, `scrape_product_images()`, `scrape_design_inspiration()` |
| `afterquery_tool.py` | Structured queries on design database — filter/sort/limit, aggregate stats (shape distribution, material usage) | `register_design()`, `query(filters, sort_by, limit)`, `stats()`, `find_by_shape()`, `find_by_material()`, `get_design()` |

### Scene & Rendering Tools

| Tool | What it does | Key Functions |
|------|-------------|---------------|
| `live_render_tool.py` | Continuous viewport streaming — captures Blender viewport at configurable FPS (1-60), serves frames as base64 PNG | `LiveRenderer` (start/stop/set_fps/set_resolution/capture_single), `start_live_render()`, `stop_live_render()` |
| `export_tool.py` | Export to 7 formats (GLTF, GLB, OBJ, STL, FBX, USD, PLY) | `export_scene(path, fmt)`, `export_all_formats(dir)` |
| `turntable_tool.py` | 360 degree product showcase — renders N frames orbiting the product, auto-calculates camera distance from scene bounds | `render_turntable(output_dir, frames, radius)` |
| `auto_camera_tool.py` | Intelligent camera framing with 6 presets + 3-point studio lighting | `auto_frame(preset)`, `frame_scene(angle_h, angle_v)`, `add_studio_lighting(intensity)` |
| `screenshot_tool.py` | Viewport captures — single, render, before/after comparison, 6-angle capture | `capture_viewport()`, `capture_render()`, `before_after(label)`, `capture_all_angles()` |

### Design Tools

| Tool | What it does | Key Functions |
|------|-------------|---------------|
| `material_library_tool.py` | 49 PBR material presets across 8 categories (metal, plastic, glass, wood, stone, fabric, rubber, emissive) | `apply_material(obj, mat)`, `list_materials(category)` |
| `history_tool.py` | Undo/redo scene snapshots — configurable max history (default 50), deep copies | `SceneHistory` (push/undo/redo/peek/clear) |
| `variation_tool.py` | Generate 2-8 design variations from a single prompt | `generate_variations(prompt, count)`, `render_variation_grid()` |
| `constraint_tool.py` | Physical plausibility checks — floating objects, overlapping parts, extreme scale, missing camera/lighting | `check_scene(scene_graph)` |

---

## Frontend Integration (WebSocket Server)

The **server_bridge.py** runs a WebSocket server. The frontend connects to `ws://localhost:8765` and sends/receives JSON.

### Starting the Server
```bash
python server_bridge.py --port 8765
```

### Protocol

**Request:** `{"action": "...", "params": {...}, "id": "optional-request-id"}`

**Response types:**
- `{"type": "result", "action": "...", "data": {...}}` — command result
- `{"type": "frame", "data": "<base64 PNG>", "frame_number": 42}` — live viewport frame
- `{"type": "event", "event": "object_moved", "data": {...}}` — real-time event
- `{"type": "error", "message": "...", "traceback": "..."}` — error

### Example Frontend Code
```javascript
const ws = new WebSocket("ws://localhost:8765");

// Generate a 3D model from text
ws.send(JSON.stringify({ action: "prompt_to_3d", params: { prompt: "a minimalist desk lamp" } }));

// Use Flash-Lite for fast generation
ws.send(JSON.stringify({ action: "prompt_to_3d", params: { prompt: "a coffee mug", lite: true } }));

// Start live viewport streaming (frames arrive as base64 PNG)
ws.send(JSON.stringify({ action: "start_live_render", params: { fps: 15, width: 960, height: 540 } }));

// Import a 3D asset from the frontend
ws.send(JSON.stringify({ action: "import_asset", params: { file_path: "/tmp/uploaded_model.glb" } }));

// Refine with natural language
ws.send(JSON.stringify({ action: "refine", params: { instruction: "make the base gold and wider" } }));

// Apply material from library
ws.send(JSON.stringify({ action: "apply_material", params: { object_name: "Base", material_name: "polished_gold" } }));

// Execute raw Blender Python (escape hatch)
ws.send(JSON.stringify({ action: "execute_code", params: { code: "bpy.ops.object.select_all(action='SELECT')" } }));

// Listen for responses
ws.onmessage = (event) => {
  const msg = JSON.parse(event.data);
  if (msg.type === "frame") {
    // Live viewport frame
    img.src = "data:image/png;base64," + msg.data;
  } else if (msg.type === "result") {
    console.log(msg.action, msg.data);
  } else if (msg.type === "event") {
    // Real-time events: object_moved, voice_command, etc.
    console.log(msg.event, msg.data);
  }
};
```

### All 28 Available Actions

| Category | Actions |
|----------|---------|
| **Design** | `prompt_to_3d`, `image_to_3d`, `refine`, `build_scene`, `apply_diff` |
| **Live** | `start_live_render`, `stop_live_render`, `set_live_fps`, `set_live_resolution`, `start_live_loop`, `stop_live_loop` |
| **Scene** | `clear_scene`, `get_scene`, `render`, `capture_viewport`, `import_asset` |
| **Tools** | `export`, `auto_frame`, `studio_lighting`, `apply_material`, `list_materials`, `undo`, `redo`, `check_constraints`, `generate_variations` |
| **Data** | `search_designs`, `design_stats` |
| **Escape hatch** | `execute_code` (raw bpy Python) |

### Asset Import

Frontend can import 3D files directly into the live Blender scene:
- **Supported formats:** `.glb`, `.gltf`, `.obj`, `.fbx`, `.stl`, `.usd`, `.usdc`, `.usda`, `.ply`
- **Action:** `{"action": "import_asset", "params": {"file_path": "/tmp/uploaded_model.glb"}}`
- Objects are tracked: response includes list of newly imported objects

---

## Architecture Diagram

```
Frontend (React/Next.js)
    |
    +-- ws://localhost:8765  <-- server_bridge.py
    |       |
    |       +-- action: "prompt_to_3d"      -> Gemini (2.5 Flash or 3.1 Flash-Lite)
    |       |                                   -> scene_builder -> Blender
    |       +-- action: "refine"            -> Gemini diff -> apply_diff -> Blender
    |       +-- action: "import_asset"      -> bpy.ops.import_scene -> Blender
    |       +-- action: "start_live_render" -> LiveRenderer captures viewport
    |       |       +-- type: "frame"       <- base64 PNG streamed back at 15fps
    |       +-- action: "apply_material"    -> material_library -> Blender
    |       +-- action: "execute_code"      -> raw bpy (escape hatch)
    |       +-- type: "event"               <- object_moved, voice_command, etc.
    |
    +-- ws://localhost:8080  <-- Overshoot.ai (hand tracking, <50ms)
    |
    +-- LiveKit (wss://...)  <-- Voice commands -> VoiceDesignAgent
```

---

## File Structure

```
vibecode/
  blender_bridge.py            # TCP socket wrapper for BlenderMCP
  gemini_client.py             # Raw Gemini API client (system prompt + JSON schema)
  scene_builder.py             # Scene graph -> Blender + incremental diffing
  orchestrator.py              # 4-mode router (prompt/image/refine/live)
  config.py                    # Env-based feature flags + model config
  event_bus.py                 # Pub/sub for inter-tool communication
  server_bridge.py             # WebSocket server (frontend <-> tools <-> Blender)
  tools/
    gemini_tool.py             # Scene graph generation (Flash + Flash-Lite)
    nanobana_tool.py           # NanoBanana 2 visual analysis
    overshoot_tool.py          # Real-time hand tracking bridge (<50ms)
    lyria_tool.py              # Audio feedback (optional, off by default)
    reference_tool.py          # Image/sketch -> 3D, reference-guided refinement
    livekit_tool.py            # Real-time voice interface
    chromadb_tool.py           # Vector similarity search, design library
    browserbase_tool.py        # Headless browser scraping
    afterquery_tool.py         # Structured queries + analytics
    live_render_tool.py        # Continuous viewport streaming
    export_tool.py             # Export GLTF/OBJ/STL/FBX/USD/PLY
    turntable_tool.py          # 360 degree showcase animations
    auto_camera_tool.py        # Smart camera framing + studio lighting
    material_library_tool.py   # 49 PBR material presets
    history_tool.py            # Undo/redo scene snapshots
    variation_tool.py          # Generate N design variations
    constraint_tool.py         # Physical plausibility checks
    screenshot_tool.py         # Viewport captures + before/after
  tests/                       # 109 unit tests (all passing)
  docs/plans/                  # Design & implementation docs
```

---

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `GEMINI_API_KEY` | -- | Google Gemini API key (required) |
| `GEMINI_MODEL` | `gemini-2.5-flash` | Primary model for scene generation |
| `GEMINI_LITE_MODEL` | `gemini-3.1-flash-lite` | Lightweight model for fast/cheap generation |
| `OVERSHOOT_WS_URL` | `ws://localhost:8080` | Overshoot.ai WebSocket URL |
| `LYRIA_ENABLED` | `false` | Enable audio feedback |
| `BLENDER_HOST` | `localhost` | Blender MCP host |
| `BLENDER_PORT` | `9876` | Blender MCP port |
| `CHROMADB_PATH` | `./design_library` | ChromaDB storage path |
| `BROWSERBASE_API_KEY` | -- | Browserbase API key for web scraping |
| `LIVEKIT_URL` | -- | LiveKit server URL |
| `LIVEKIT_API_KEY` | -- | LiveKit API key |
| `LIVEKIT_API_SECRET` | -- | LiveKit API secret |

---

## Performance

| Operation | Latency |
|-----------|---------|
| Overshoot transform buffer (1000 pushes) | 2.4ms |
| Buffer flush + coalesce | 0.4ms |
| Event bus (10K emits) | 2.3ms |
| Lyria disabled overhead (1000 calls) | 4.6ms |
| Prompt -> 3D (Gemini 2.5 Flash) | ~5-14s |
| Prompt -> 3D (Gemini 3.1 Flash-Lite) | ~2-6s |
| Refine (incremental diff) | ~2-4s |
| Live loop (Overshoot -> Blender) | <50ms target |
| Live viewport streaming | 15fps default (configurable 1-60) |

---

## Tech Stack

- **Gemini 2.5 Flash/Pro** -- Primary scene graph generation & refinement
- **Gemini 3.1 Flash-Lite** -- Lightweight model for fast iteration and simple products
- **NanoBanana 2** -- Visual analysis, image enhancement, measurement
- **Overshoot.ai** -- Real-time hand/gesture tracking
- **Lyria 3** -- Audio analysis & sonic feedback (optional)
- **BlenderMCP** -- TCP bridge to Blender's Python API
- **ChromaDB** -- Vector similarity search for design library
- **Browserbase** -- Headless browser scraping for reference material
- **LiveKit** -- Real-time voice interface for hands-free commands
- **OpenCV** -- Image enhancement, ArUco marker measurement
- **Pillow** -- Image processing
- **websockets** -- WebSocket server + client

---

## Setup

```bash
# Install dependencies
pip install google-generativeai opencv-python-headless Pillow numpy chromadb websockets

# Optional integrations
pip install browserbase livekit livekit-agents

# Set API keys
export GEMINI_API_KEY="your-key"
export GEMINI_MODEL="gemini-2.5-flash"
export GEMINI_LITE_MODEL="gemini-3.1-flash-lite"

# Launch Blender with MCP server
/Applications/Blender.app/Contents/MacOS/Blender --python - <<'PY'
import bpy, addon_utils
addon_utils.enable("blender_mcp_addon", default_set=True, persistent=True)
bpy.app.timers.register(lambda: (bpy.ops.blendermcp.start_server(), None)[1], first_interval=2.0)
PY

# Start the WebSocket server (for frontend)
python server_bridge.py --port 8765
```

---

## Tests

```bash
python -m pytest tests/ -v
# 109 tests, all passing
```
