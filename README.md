# Viblender

AI-powered 3D product design platform. Describe a product in natural language, and Viblender builds it in Blender automatically — then refine it with reference images, hand gestures, or iterative prompts.

## How It Works

```
Text Prompt ──→ Gemini AI ──→ Scene Graph JSON ──→ Blender (via TCP)
Reference Image ──→ NanoBanana Vision ──→ Gemini ──→ Blender
Hand Gestures ──→ Overshoot.ai ──→ Real-time Transforms ──→ Blender (<50ms)
```

## Features

**4 Design Modes**
- **Prompt → 3D** — Describe any product, get a 3D model in seconds
- **Image → 3D** — Upload a reference photo, NanoBanana analyzes it, Gemini builds it
- **Refine** — Iteratively modify designs with natural language ("make the base wider and gold")
- **Live Loop** — Real-time hand manipulation via Overshoot.ai at 60fps

**18 Tool Modules**

| Tool | Purpose |
|------|---------|
| `gemini_tool` | Scene graph generation, refinement, reference-based design |
| `nanobana_tool` | Image analysis, enhancement, measurement, cross-referencing |
| `overshoot_tool` | Real-time hand tracking bridge (WebSocket → Blender, <50ms) |
| `lyria_tool` | Audio analysis + sonic feedback (optional, off by default) |
| `reference_tool` | Image→3D, sketch→3D, reference-guided refinement |
| `export_tool` | Export to GLTF/OBJ/STL/FBX/USD/PLY |
| `turntable_tool` | 360° product showcase animations |
| `auto_camera_tool` | Intelligent camera framing + 3-point studio lighting |
| `material_library_tool` | 49 PBR material presets (metals, woods, glass, ceramics, fabrics) |
| `history_tool` | Undo/redo scene snapshots |
| `variation_tool` | Generate N design variations from a single prompt |
| `constraint_tool` | Physical plausibility checks (floating, overlaps, scale) |
| `screenshot_tool` | Viewport captures, before/after comparison |
| `chromadb_tool` | Vector similarity search, design library management |
| `browserbase_tool` | Headless browser scraping for reference images + design inspiration |
| `afterquery_tool` | Structured queries, analytics, and reporting on design database |
| `livekit_tool` | Real-time voice interface for hands-free design commands |
| `live_render_tool` | Continuous viewport streaming at configurable FPS |

## Architecture

```
vibecode/
  blender_bridge.py       # TCP socket wrapper for BlenderMCP
  gemini_client.py        # Raw Gemini API client
  scene_builder.py        # Scene graph → Blender + incremental diffing
  orchestrator.py         # 4-mode router
  config.py               # Env-based feature flags
  event_bus.py            # Pub/sub for optional integrations
  server_bridge.py        # WebSocket server (frontend ↔ tools ↔ Blender)
  tools/                  # 18 standalone tool modules
  tests/                  # 109 unit tests
  docs/plans/             # Design & implementation docs
```

## Quick Start

### Prerequisites
- **Blender 5.0+** installed
- **Python 3.11+**
- **Gemini API key**

### Setup

```bash
# Install dependencies
pip install google-generativeai opencv-python-headless Pillow numpy chromadb websockets

# Set your API key
export GEMINI_API_KEY="your-key-here"

# Install BlenderMCP addon
python -c "
import urllib.request
urllib.request.urlretrieve(
    'https://raw.githubusercontent.com/ahujasid/blender-mcp/main/addon.py',
    '$HOME/Library/Application Support/Blender/5.0/scripts/addons/blender_mcp_addon.py'
)
print('Addon installed')
"

# Launch Blender with MCP server
/Applications/Blender.app/Contents/MacOS/Blender --python - <<'PY'
import bpy, addon_utils
addon_utils.enable("blender_mcp_addon", default_set=True, persistent=True)
bpy.app.timers.register(lambda: (bpy.ops.blendermcp.start_server(), None)[1], first_interval=2.0)
PY
```

### Usage

```python
from orchestrator import prompt_to_3d, refine, image_to_3d, start_live_loop

# Mode 1: Text → 3D
result = prompt_to_3d("a minimalist aluminum desk lamp")

# Mode 2: Image → 3D
result = image_to_3d("reference_photo.jpg")

# Mode 3: Refine
result = refine(instruction="make the shade wider and copper")

# Mode 4: Live hand tracking
start_live_loop(ws_url="ws://localhost:8080")
```

### Export & Showcase

```python
from tools.export_tool import export_scene
from tools.turntable_tool import render_turntable
from tools.auto_camera_tool import auto_frame, add_studio_lighting
from tools.material_library_tool import apply_material

# Smart camera + studio lighting
auto_frame(preset="hero")
add_studio_lighting()

# Apply premium materials
apply_material("Lamp_Head", "brushed_aluminum")
apply_material("Base", "dark_walnut")

# Export for web
export_scene("product.glb", fmt="gltf")

# 360° turntable
render_turntable("./turntable/", frames=36)
```

### Frontend Integration (WebSocket Server)

```bash
# Start the server bridge
python server_bridge.py --port 8765
```

The frontend connects via WebSocket and sends JSON commands:

```javascript
const ws = new WebSocket("ws://localhost:8765");

// Generate a 3D model from text
ws.send(JSON.stringify({ action: "prompt_to_3d", params: { prompt: "a minimalist desk lamp" } }));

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
    // msg.data = base64 PNG frame from live viewport
    img.src = "data:image/png;base64," + msg.data;
  } else if (msg.type === "result") {
    console.log(msg.action, msg.data);
  } else if (msg.type === "event") {
    // Real-time events: object_moved, voice_command, etc.
    console.log(msg.event, msg.data);
  }
};
```

**Available Actions:** `prompt_to_3d`, `image_to_3d`, `refine`, `build_scene`, `apply_diff`, `start_live_render`, `stop_live_render`, `set_live_fps`, `set_live_resolution`, `start_live_loop`, `stop_live_loop`, `clear_scene`, `get_scene`, `render`, `capture_viewport`, `import_asset`, `export`, `auto_frame`, `studio_lighting`, `apply_material`, `list_materials`, `undo`, `redo`, `check_constraints`, `generate_variations`, `execute_code`, `search_designs`, `design_stats`

## Configuration

All config via environment variables:

| Variable | Default | Description |
|----------|---------|-------------|
| `GEMINI_API_KEY` | — | Google Gemini API key |
| `GEMINI_MODEL` | `gemini-2.5-flash` | Primary model for scene generation |
| `GEMINI_LITE_MODEL` | `gemini-3.1-flash-lite` | Lightweight model for fast/cheap generation |
| `OVERSHOOT_WS_URL` | `ws://localhost:8080` | Overshoot.ai WebSocket URL |
| `LYRIA_ENABLED` | `false` | Enable audio feedback |
| `BLENDER_HOST` | `localhost` | Blender MCP host |
| `BLENDER_PORT` | `9876` | Blender MCP port |
| `CHROMADB_PATH` | `./design_library` | ChromaDB storage path |
| `BROWSERBASE_API_KEY` | — | Browserbase API key for web scraping |
| `LIVEKIT_URL` | — | LiveKit server URL |
| `LIVEKIT_API_KEY` | — | LiveKit API key |
| `LIVEKIT_API_SECRET` | — | LiveKit API secret |

## Performance

| Operation | Latency |
|-----------|---------|
| Overshoot transform buffer (1000 pushes) | 2.4ms |
| Buffer flush + coalesce | 0.4ms |
| Event bus (10K emits) | 2.3ms |
| Lyria disabled overhead (1000 calls) | 4.6ms |
| Prompt → 3D (full pipeline) | ~5-14s |
| Refine (incremental diff) | ~2-4s |
| Live loop (Overshoot → Blender) | <50ms target |

## Tech Stack

- **Gemini 2.5 Flash/Pro** — Primary scene graph generation & refinement
- **Gemini 3.1 Flash-Lite** — Lightweight model for fast iteration and simple products
- **NanoBanana 2** — Visual analysis, image enhancement, measurement
- **Overshoot.ai** — Real-time hand/gesture tracking
- **Lyria 3** — Audio analysis & sonic feedback (optional)
- **BlenderMCP** — TCP bridge to Blender's Python API
- **ChromaDB** — Vector similarity search for design library
- **Browserbase** — Headless browser scraping for reference material
- **LiveKit** — Real-time voice interface for hands-free commands
- **OpenCV** — Image enhancement, ArUco marker measurement

## Tests

```bash
python -m pytest tests/ -v
# 109 tests, all passing
```

## License

MIT
