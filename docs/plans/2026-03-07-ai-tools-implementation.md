# AI Tools Integration — Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Build 5 AI tool modules, an event bus, config system, orchestrator, and scene diff system that together enable prompt→3D, image→3D, refinement, and real-time hand manipulation via Overshoot.ai.

**Architecture:** Plugin toolkit pattern — each AI model is a standalone tool with a consistent interface. An orchestrator routes between them based on input mode. Overshoot runs on a dedicated hot-path thread (<50ms). Lyria is lazy-loaded and off by default.

**Tech Stack:** Python 3.11, websockets, google-generativeai, chromadb, opencv-python, Pillow, numpy

---

### Task 1: Config Module

**Files:**
- Create: `config.py`
- Create: `tests/test_config.py`

**Step 1: Write the test**

```python
# tests/test_config.py
import os
import pytest

def test_config_loads_defaults():
    from config import Config
    cfg = Config()
    assert cfg.gemini_enabled is True
    assert cfg.lyria_enabled is False
    assert cfg.overshoot_ws_url == "ws://localhost:8080"
    assert cfg.blender_host == "localhost"
    assert cfg.blender_port == 9876

def test_config_reads_env(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key-123")
    monkeypatch.setenv("OVERSHOOT_WS_URL", "ws://remote:9090")
    monkeypatch.setenv("LYRIA_ENABLED", "true")
    from config import Config
    cfg = Config()
    assert cfg.gemini_api_key == "test-key-123"
    assert cfg.overshoot_ws_url == "ws://remote:9090"
    assert cfg.lyria_enabled is True

def test_config_tool_enabled():
    from config import Config
    cfg = Config()
    assert cfg.is_tool_enabled("gemini") is True
    assert cfg.is_tool_enabled("lyria") is False
    assert cfg.is_tool_enabled("nanobana") is True
    assert cfg.is_tool_enabled("overshoot") is True
```

**Step 2: Run test to verify it fails**

Run: `cd /Users/yashpatil/Desktop/vibecode && python3 -m pytest tests/test_config.py -v`
Expected: FAIL — `ModuleNotFoundError`

**Step 3: Write minimal implementation**

```python
# config.py
import os

class Config:
    def __init__(self):
        self.gemini_api_key = os.environ.get("GEMINI_API_KEY", "")
        self.gemini_model = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
        self.gemini_enabled = os.environ.get("GEMINI_ENABLED", "true").lower() == "true"

        self.nanobana_enabled = os.environ.get("NANOBANA_ENABLED", "true").lower() == "true"

        self.overshoot_enabled = os.environ.get("OVERSHOOT_ENABLED", "true").lower() == "true"
        self.overshoot_ws_url = os.environ.get("OVERSHOOT_WS_URL", "ws://localhost:8080")

        self.lyria_enabled = os.environ.get("LYRIA_ENABLED", "false").lower() == "true"

        self.blender_host = os.environ.get("BLENDER_HOST", "localhost")
        self.blender_port = int(os.environ.get("BLENDER_PORT", "9876"))

        self.chromadb_path = os.environ.get("CHROMADB_PATH", "./design_library")

    def is_tool_enabled(self, tool_name: str) -> bool:
        return getattr(self, f"{tool_name}_enabled", False)

config = Config()
```

**Step 4: Run test to verify it passes**

Run: `cd /Users/yashpatil/Desktop/vibecode && python3 -m pytest tests/test_config.py -v`
Expected: PASS

**Step 5: Commit**

```bash
git add config.py tests/test_config.py
git commit -m "feat: add config module with env-based feature flags"
```

---

### Task 2: Event Bus

**Files:**
- Create: `event_bus.py`
- Create: `tests/test_event_bus.py`

**Step 1: Write the test**

```python
# tests/test_event_bus.py
import pytest
from event_bus import EventBus

def test_subscribe_and_emit():
    bus = EventBus()
    received = []
    bus.subscribe("object_moved", lambda data: received.append(data))
    bus.emit("object_moved", {"name": "Cube", "delta": [1, 0, 0]})
    assert len(received) == 1
    assert received[0]["name"] == "Cube"

def test_no_subscribers_no_error():
    bus = EventBus()
    bus.emit("object_moved", {"name": "Cube"})  # should not raise

def test_unsubscribe():
    bus = EventBus()
    received = []
    handler = lambda data: received.append(data)
    bus.subscribe("object_moved", handler)
    bus.unsubscribe("object_moved", handler)
    bus.emit("object_moved", {"name": "Cube"})
    assert len(received) == 0

def test_multiple_events():
    bus = EventBus()
    moved = []
    scaled = []
    bus.subscribe("object_moved", lambda d: moved.append(d))
    bus.subscribe("object_scaled", lambda d: scaled.append(d))
    bus.emit("object_moved", {"n": 1})
    bus.emit("object_scaled", {"n": 2})
    assert len(moved) == 1
    assert len(scaled) == 1
```

**Step 2: Run test to verify it fails**

Run: `cd /Users/yashpatil/Desktop/vibecode && python3 -m pytest tests/test_event_bus.py -v`
Expected: FAIL

**Step 3: Write minimal implementation**

```python
# event_bus.py
from collections import defaultdict
from typing import Callable, Any

class EventBus:
    def __init__(self):
        self._subscribers: dict[str, list[Callable]] = defaultdict(list)

    def subscribe(self, event: str, handler: Callable) -> None:
        self._subscribers[event].append(handler)

    def unsubscribe(self, event: str, handler: Callable) -> None:
        self._subscribers[event] = [h for h in self._subscribers[event] if h is not handler]

    def emit(self, event: str, data: Any = None) -> None:
        for handler in self._subscribers.get(event, []):
            handler(data)

# Global instance
bus = EventBus()
```

**Step 4: Run test to verify it passes**

Run: `cd /Users/yashpatil/Desktop/vibecode && python3 -m pytest tests/test_event_bus.py -v`
Expected: PASS

**Step 5: Commit**

```bash
git add event_bus.py tests/test_event_bus.py
git commit -m "feat: add event bus with pub/sub for tool integration"
```

---

### Task 3: Scene Graph Diffing (apply_diff in scene_builder.py)

**Files:**
- Modify: `scene_builder.py:42` (add apply_diff after build_scene)
- Create: `tests/test_scene_diff.py`

**Step 1: Write the test**

```python
# tests/test_scene_diff.py
import pytest
from unittest.mock import patch, MagicMock

def test_apply_diff_add():
    with patch("blender_bridge.send_command") as mock_cmd:
        mock_cmd.return_value = {"status": "success", "result": {"executed": True}}
        from scene_builder import apply_diff
        diff = {
            "add": [{"name": "NewSphere", "shape": "sphere", "dimensions": {"radius": 0.5}, "position": [1, 0, 0], "color": "red", "metallic": 0.0, "roughness": 0.5}],
            "modify": [],
            "remove": []
        }
        result = apply_diff(diff)
        assert len(result["added"]) == 1
        assert result["added"][0]["name"] == "NewSphere"

def test_apply_diff_modify():
    with patch("blender_bridge.send_command") as mock_cmd:
        mock_cmd.return_value = {"status": "success", "result": {"executed": True}}
        from scene_builder import apply_diff
        diff = {
            "add": [],
            "modify": [{"name": "Lamp_Head", "position": [0, 0.3, 0.1]}],
            "remove": []
        }
        result = apply_diff(diff)
        assert len(result["modified"]) == 1

def test_apply_diff_remove():
    with patch("blender_bridge.send_command") as mock_cmd:
        mock_cmd.return_value = {"status": "success", "result": {"executed": True}}
        from scene_builder import apply_diff
        diff = {
            "add": [],
            "modify": [],
            "remove": ["Old_Part"]
        }
        result = apply_diff(diff)
        assert len(result["removed"]) == 1
```

**Step 2: Run test to verify it fails**

Run: `cd /Users/yashpatil/Desktop/vibecode && python3 -m pytest tests/test_scene_diff.py -v`
Expected: FAIL — `ImportError: cannot import name 'apply_diff'`

**Step 3: Add apply_diff to scene_builder.py**

Append after `build_scene` function (after line 42):

```python
def apply_diff(diff: dict) -> dict:
    """Apply incremental changes to the current Blender scene without full rebuild."""
    results = {"added": [], "modified": [], "removed": []}

    # Remove objects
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

    # Modify existing objects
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
                    from blender_bridge import COLOR_MAP
                    c = COLOR_MAP.get(c.lower(), (0.9, 0.9, 0.9, 1.0))
                elif len(c) == 3:
                    c = (*c, 1.0)
                lines.append(f'        bsdf.inputs["Base Color"].default_value = {tuple(c)}')
            if "metallic" in mod:
                lines.append(f'        bsdf.inputs["Metallic"].default_value = {mod["metallic"]}')
            if "roughness" in mod:
                lines.append(f'        bsdf.inputs["Roughness"].default_value = {mod["roughness"]}')

        lines.append(f'    "{name} modified"')
        result = blender_bridge.send_command("\n".join(lines))
        results["modified"].append({"name": name, "result": result})

    # Add new objects
    for part in diff.get("add", []):
        result = _create_part(part)
        results["added"].append({"name": part["name"], "result": result})

    return results
```

**Step 4: Run test to verify it passes**

Run: `cd /Users/yashpatil/Desktop/vibecode && python3 -m pytest tests/test_scene_diff.py -v`
Expected: PASS

**Step 5: Commit**

```bash
git add scene_builder.py tests/test_scene_diff.py
git commit -m "feat: add apply_diff for incremental scene updates"
```

---

### Task 4: Gemini Tool (wraps gemini_client.py)

**Files:**
- Create: `tools/__init__.py`
- Create: `tools/gemini_tool.py`
- Create: `tests/test_gemini_tool.py`

**Step 1: Write the test**

```python
# tests/test_gemini_tool.py
import pytest
from unittest.mock import patch, MagicMock

MOCK_SCENE = {
    "name": "Test Lamp",
    "parts": [{"name": "Base", "shape": "cylinder", "dimensions": {"radius": 0.1, "depth": 0.02}, "position": [0, 0, 0], "color": "silver", "metallic": 1.0, "roughness": 0.3}],
    "camera": {"position": [1, -1, 0.5], "rotation": [60, 0, 45]},
    "lighting": [{"type": "SUN", "position": [0, 0, 5], "energy": 3, "color": [1, 1, 1]}]
}

MOCK_DIFF = {
    "add": [],
    "modify": [{"name": "Base", "color": "gold"}],
    "remove": []
}

def test_generate():
    with patch("tools.gemini_tool.gemini_client") as mock_gc:
        mock_gc.design_product.return_value = MOCK_SCENE
        from tools.gemini_tool import generate
        result = generate("a desk lamp")
        assert "parts" in result
        assert result["parts"][0]["name"] == "Base"

def test_refine():
    with patch("tools.gemini_tool._call_gemini") as mock_call:
        mock_call.return_value = MOCK_DIFF
        from tools.gemini_tool import refine
        result = refine(MOCK_SCENE, "make the base gold")
        assert "modify" in result

def test_from_reference():
    with patch("tools.gemini_tool._call_gemini") as mock_call:
        mock_call.return_value = MOCK_SCENE
        from tools.gemini_tool import from_reference
        analysis = {"description": "a sleek aluminum lamp", "colors": ["silver"], "style": "minimalist"}
        result = from_reference(analysis)
        assert "parts" in result
```

**Step 2: Run test to verify it fails**

Run: `cd /Users/yashpatil/Desktop/vibecode && python3 -m pytest tests/test_gemini_tool.py -v`
Expected: FAIL

**Step 3: Write implementation**

```python
# tools/__init__.py
# Tool modules package

# tools/gemini_tool.py
"""Gemini scene graph generation tool — generate, refine, and from_reference."""

import json
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import gemini_client
from config import config
import google.generativeai as genai

REFINE_PROMPT = """You are a 3D product design assistant. You receive:
1. A current scene graph JSON (the existing 3D model)
2. A modification instruction

Return a DIFF JSON with this exact structure:
{
  "add": [{ new part objects, same schema as scene graph parts }],
  "modify": [{"name": "ExistingPartName", ...only changed fields...}],
  "remove": ["PartNameToDelete"]
}

Only include fields that actually change in "modify". Do NOT return the full scene graph — only the diff."""

REFERENCE_PROMPT = """You are a 3D product designer. You receive a visual analysis of a reference image (description, colors, style, measurements).

Generate a complete scene graph JSON to recreate a similar product from geometric primitives. Use the same schema as the design_product function."""


def generate(prompt: str) -> dict:
    """Generate a new scene graph from a text prompt."""
    return gemini_client.design_product(prompt, model_name=config.gemini_model)


def refine(current_scene: dict, instruction: str) -> dict:
    """Generate a scene graph diff from current scene + modification instruction."""
    prompt = f"""Current scene graph:
{json.dumps(current_scene, indent=2)}

Modification instruction: {instruction}

Return the diff JSON only."""
    return _call_gemini(REFINE_PROMPT, prompt)


def from_reference(nanobana_analysis: dict) -> dict:
    """Generate a scene graph from NanoBanana image analysis."""
    prompt = f"""Reference image analysis:
{json.dumps(nanobana_analysis, indent=2)}

Generate a complete scene graph JSON for this product."""
    return _call_gemini(REFERENCE_PROMPT, prompt)


def _call_gemini(system: str, user_prompt: str) -> dict:
    """Raw Gemini call with custom system prompt."""
    genai.configure(api_key=config.gemini_api_key)
    model = genai.GenerativeModel(
        model_name=config.gemini_model,
        system_instruction=system,
    )
    response = model.generate_content(
        user_prompt,
        generation_config=genai.GenerationConfig(
            temperature=0.4,
            response_mime_type="application/json",
        ),
    )
    return json.loads(response.text.strip())
```

**Step 4: Run test to verify it passes**

Run: `cd /Users/yashpatil/Desktop/vibecode && python3 -m pytest tests/test_gemini_tool.py -v`
Expected: PASS

**Step 5: Commit**

```bash
git add tools/__init__.py tools/gemini_tool.py tests/test_gemini_tool.py
git commit -m "feat: add gemini_tool with generate, refine, from_reference"
```

---

### Task 5: NanoBanana Tool

**Files:**
- Create: `tools/nanobana_tool.py`
- Create: `tests/test_nanobana_tool.py`

**Dependencies:** `pip3 install opencv-python-headless Pillow numpy chromadb`

**Step 1: Write the test**

```python
# tests/test_nanobana_tool.py
import pytest
from unittest.mock import patch, MagicMock
import tempfile, os
from PIL import Image

@pytest.fixture
def sample_image(tmp_path):
    img = Image.new("RGB", (100, 100), color=(200, 50, 50))
    path = tmp_path / "test.png"
    img.save(path)
    return str(path)

def test_analyze_image(sample_image):
    with patch("tools.nanobana_tool._call_vision") as mock_vision:
        mock_vision.return_value = {
            "description": "A red metallic sphere",
            "colors": [{"name": "red", "rgb": [200, 50, 50], "percentage": 90}],
            "style": "minimalist",
            "shapes_detected": ["sphere"],
            "estimated_dimensions": {"width_cm": 10, "height_cm": 10}
        }
        from tools.nanobana_tool import analyze_image
        result = analyze_image(sample_image)
        assert "description" in result
        assert "colors" in result

def test_enhance_image(sample_image):
    from tools.nanobana_tool import enhance_image
    result = enhance_image(sample_image)
    assert os.path.exists(result)
    assert result != sample_image  # copy, not original

def test_compare_reference(sample_image):
    with patch("tools.nanobana_tool._call_vision") as mock_vision:
        mock_vision.return_value = {
            "differences": ["color is warmer", "base is wider"],
            "suggestions": {"modify": [{"name": "Base", "scale": [1.2, 1.2, 1]}]}
        }
        from tools.nanobana_tool import compare_reference
        result = compare_reference(sample_image, sample_image)
        assert "differences" in result
        assert "suggestions" in result
```

**Step 2: Run test to verify it fails**

Run: `cd /Users/yashpatil/Desktop/vibecode && python3 -m pytest tests/test_nanobana_tool.py -v`
Expected: FAIL

**Step 3: Write implementation**

```python
# tools/nanobana_tool.py
"""NanoBanana 2 visual analysis tool — image analysis, enhancement, comparison, measurement."""

import json
import os
import sys
import shutil
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config import config
import google.generativeai as genai

try:
    import cv2
    import numpy as np
    HAS_CV2 = True
except ImportError:
    HAS_CV2 = False

from PIL import Image


def analyze_image(image_path: str) -> dict:
    """Analyze a reference image → description, colors, style, shapes, dimensions."""
    return _call_vision(
        image_path,
        """Analyze this product/object image for 3D reconstruction. Return JSON:
{
    "description": "detailed description of the object",
    "colors": [{"name": "color_name", "rgb": [r,g,b], "percentage": 0-100}],
    "style": "minimalist|industrial|organic|geometric|ornate",
    "shapes_detected": ["sphere", "cylinder", ...],
    "estimated_dimensions": {"width_cm": float, "height_cm": float, "depth_cm": float},
    "materials": [{"name": "aluminum", "metallic": 0.9, "roughness": 0.2}],
    "suggested_primitives": [{"shape": "cylinder", "purpose": "base", "relative_size": "large"}]
}"""
    )


def analyze_viewport() -> dict:
    """Screenshot the Blender viewport and analyze current scene state."""
    import blender_bridge
    # Get viewport screenshot via Blender
    tmp_path = os.path.join(tempfile.gettempdir(), "viewport_capture.png")
    blender_bridge.send_command(f"""
import bpy
bpy.context.scene.render.filepath = '{tmp_path}'
bpy.context.scene.render.resolution_x = 640
bpy.context.scene.render.resolution_y = 480
bpy.ops.render.opengl(write_still=True)
"Viewport captured"
""")
    return _call_vision(
        tmp_path,
        """Analyze this 3D viewport render. Describe what you see: objects, materials, composition, lighting.
Return JSON:
{
    "objects_visible": [{"name": "description", "position": "center/left/right", "material": "description"}],
    "composition": "description of the scene layout",
    "lighting_quality": "description",
    "suggestions": ["list of improvement suggestions"]
}"""
    )


def compare_reference(reference_path: str, viewport_path: str) -> dict:
    """Compare a reference image to current viewport, return refinement suggestions."""
    return _call_vision(
        reference_path,
        f"""Compare this reference image to the current 3D model viewport.
The viewport image is also provided. Identify differences and suggest specific modifications.
Return JSON:
{{
    "differences": ["list of differences"],
    "suggestions": {{
        "modify": [{{"name": "PartName", ...changed_fields...}}],
        "add": [{{"description": "what to add"}}],
        "remove": ["what to remove"]
    }},
    "match_score": 0.0-1.0
}}""",
        second_image_path=viewport_path
    )


def enhance_image(image_path: str) -> str:
    """Enhance a reference image (denoise, auto-levels). Returns path to enhanced copy."""
    img = Image.open(image_path)
    enhanced_path = os.path.join(
        tempfile.gettempdir(),
        f"enhanced_{os.path.basename(image_path)}"
    )

    if HAS_CV2:
        arr = np.array(img)
        # Denoise
        denoised = cv2.fastNlMeansDenoisingColored(arr, None, 10, 10, 7, 21)
        # CLAHE auto-levels
        lab = cv2.cvtColor(denoised, cv2.COLOR_RGB2LAB)
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        lab[:, :, 0] = clahe.apply(lab[:, :, 0])
        enhanced = cv2.cvtColor(lab, cv2.COLOR_LAB2RGB)
        Image.fromarray(enhanced).save(enhanced_path)
    else:
        # Fallback: just copy
        shutil.copy2(image_path, enhanced_path)

    return enhanced_path


def measure_from_reference(image_path: str, reference_type: str = "auto") -> dict:
    """Estimate real-world measurements from image using reference objects or ArUco markers."""
    if HAS_CV2:
        img = cv2.imread(image_path)
        aruco_dict = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
        detector = cv2.aruco.ArucoDetector(aruco_dict)
        corners, ids, _ = detector.detectMarkers(img)

        if ids is not None:
            marker_perimeter = cv2.arcLength(corners[0][0], True)
            pixels_per_mm = marker_perimeter / (4 * 50)
            return {"scale": pixels_per_mm, "unit": "mm", "confidence": "high", "method": "aruco"}

    # Fallback to AI estimation
    return _call_vision(
        image_path,
        """Estimate real-world measurements of the object in this image.
Look for reference objects (coins, rulers, hands, pens) for scale.
Return JSON:
{
    "estimated_width_cm": float,
    "estimated_height_cm": float,
    "estimated_depth_cm": float,
    "reference_object_used": "description or null",
    "confidence": "low|medium|high"
}"""
    )


def cross_reference(description: str, n_results: int = 5) -> list:
    """Search ChromaDB design library for similar designs."""
    try:
        import chromadb
        client = chromadb.PersistentClient(path=config.chromadb_path)
        collection = client.get_or_create_collection(name="designs")

        if collection.count() == 0:
            return []

        results = collection.query(query_texts=[description], n_results=n_results)
        matches = []
        for i, doc in enumerate(results["documents"][0]):
            matches.append({
                "description": doc,
                "metadata": results["metadatas"][0][i],
                "distance": results["distances"][0][i],
            })
        return matches
    except Exception:
        return []


def _call_vision(image_path: str, prompt: str, second_image_path: str = None) -> dict:
    """Call Gemini vision model with an image and prompt."""
    genai.configure(api_key=config.gemini_api_key)
    model = genai.GenerativeModel(model_name="gemini-2.5-flash")

    img = Image.open(image_path)
    parts = [prompt, img]
    if second_image_path:
        parts.append(Image.open(second_image_path))

    response = model.generate_content(
        parts,
        generation_config=genai.GenerationConfig(
            temperature=0.2,
            response_mime_type="application/json",
        ),
    )
    return json.loads(response.text.strip())
```

**Step 4: Run test to verify it passes**

Run: `cd /Users/yashpatil/Desktop/vibecode && python3 -m pytest tests/test_nanobana_tool.py -v`
Expected: PASS

**Step 5: Commit**

```bash
git add tools/nanobana_tool.py tests/test_nanobana_tool.py
git commit -m "feat: add nanobana_tool with image analysis, enhancement, comparison, measurement"
```

---

### Task 6: Overshoot Tool (Hot Path)

**Files:**
- Create: `tools/overshoot_tool.py`
- Create: `tests/test_overshoot_tool.py`

**Dependencies:** `pip3 install websockets`

**Step 1: Write the test**

```python
# tests/test_overshoot_tool.py
import pytest
import json
import time
from unittest.mock import patch, MagicMock
from tools.overshoot_tool import OvershootBridge, TransformBuffer

def test_transform_buffer_queue_and_flush():
    buf = TransformBuffer()
    buf.push({"object": "Cube", "type": "move", "delta": [0.1, 0, 0]})
    buf.push({"object": "Cube", "type": "move", "delta": [0.2, 0, 0]})
    batch = buf.flush()
    assert len(batch) == 2
    assert buf.flush() == []  # empty after flush

def test_transform_buffer_coalesces():
    buf = TransformBuffer()
    buf.push({"object": "Cube", "type": "move", "delta": [0.1, 0, 0]})
    buf.push({"object": "Cube", "type": "move", "delta": [0.2, 0, 0]})
    coalesced = buf.flush_coalesced()
    assert len(coalesced) == 1  # merged into one move
    assert coalesced["Cube"]["move"] == [0.3, 0, 0]  # summed deltas

def test_generate_bpy_from_transform():
    bridge = OvershootBridge.__new__(OvershootBridge)
    code = bridge._transform_to_bpy("Cube", "move", [0.1, 0.2, 0.3])
    assert "obj.location" in code
    assert "0.1" in code

def test_generate_bpy_rotate():
    bridge = OvershootBridge.__new__(OvershootBridge)
    code = bridge._transform_to_bpy("Cube", "rotate", [10, 0, 0])
    assert "obj.rotation_euler" in code

def test_generate_bpy_scale():
    bridge = OvershootBridge.__new__(OvershootBridge)
    code = bridge._transform_to_bpy("Cube", "scale", [1.1, 1.1, 1.1])
    assert "obj.scale" in code
```

**Step 2: Run test to verify it fails**

Run: `cd /Users/yashpatil/Desktop/vibecode && python3 -m pytest tests/test_overshoot_tool.py -v`
Expected: FAIL

**Step 3: Write implementation**

```python
# tools/overshoot_tool.py
"""Overshoot.ai real-time hand tracking tool — HOT PATH (<50ms).

Maintains a persistent WebSocket to Overshoot and a dedicated TCP socket to Blender.
Transforms are double-buffered and applied in batches per frame.
"""

import json
import math
import socket
import threading
import time
import os
import sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config import config
from event_bus import bus

try:
    import asyncio
    import websockets
    HAS_WS = True
except ImportError:
    HAS_WS = False


class TransformBuffer:
    """Thread-safe double buffer for transform deltas."""

    def __init__(self):
        self._buffer: list[dict] = []
        self._lock = threading.Lock()

    def push(self, transform: dict) -> None:
        with self._lock:
            self._buffer.append(transform)

    def flush(self) -> list[dict]:
        with self._lock:
            batch = self._buffer[:]
            self._buffer.clear()
            return batch

    def flush_coalesced(self) -> dict:
        """Merge transforms per object to reduce Blender calls."""
        batch = self.flush()
        coalesced = defaultdict(lambda: defaultdict(lambda: [0.0, 0.0, 0.0]))

        for t in batch:
            obj = t["object"]
            ttype = t["type"]
            delta = t["delta"]
            for i in range(3):
                coalesced[obj][ttype][i] += delta[i]

        return {obj: dict(transforms) for obj, transforms in coalesced.items()}


class OvershootBridge:
    """Bridges Overshoot.ai WebSocket to Blender TCP socket."""

    def __init__(self, ws_url: str = None, blender_host: str = None, blender_port: int = None):
        self.ws_url = ws_url or config.overshoot_ws_url
        self.blender_host = blender_host or config.blender_host
        self.blender_port = blender_port or config.blender_port

        self.buffer = TransformBuffer()
        self._running = False
        self._blender_sock = None
        self._ws_thread = None
        self._apply_thread = None

    def start(self) -> None:
        """Start the hot path: WebSocket listener + Blender applier."""
        if self._running:
            return

        self._running = True

        # Dedicated persistent TCP socket to Blender
        self._blender_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._blender_sock.connect((self.blender_host, self.blender_port))

        # WebSocket listener thread
        self._ws_thread = threading.Thread(target=self._ws_loop, daemon=True)
        self._ws_thread.start()

        # Blender apply thread (~60fps)
        self._apply_thread = threading.Thread(target=self._apply_loop, daemon=True)
        self._apply_thread.start()

    def stop(self) -> None:
        """Stop the hot path."""
        self._running = False
        if self._blender_sock:
            try:
                self._blender_sock.close()
            except Exception:
                pass
            self._blender_sock = None

    def _ws_loop(self) -> None:
        """Listen to Overshoot WebSocket and buffer transforms."""
        if not HAS_WS:
            return

        async def _listen():
            async with websockets.connect(self.ws_url) as ws:
                while self._running:
                    try:
                        msg = await asyncio.wait_for(ws.recv(), timeout=0.1)
                        data = json.loads(msg)
                        # Overshoot sends: {"object": "name", "type": "move|rotate|scale|select", "delta": [x,y,z]}
                        if "type" in data and "object" in data:
                            if data["type"] == "select":
                                self._handle_select(data)
                            else:
                                self.buffer.push(data)
                    except asyncio.TimeoutError:
                        continue
                    except Exception:
                        if not self._running:
                            break
                        time.sleep(0.01)

        asyncio.run(_listen())

    def _apply_loop(self) -> None:
        """Flush buffer and apply coalesced transforms to Blender at ~60fps."""
        while self._running:
            start = time.perf_counter()

            coalesced = self.buffer.flush_coalesced()
            if coalesced:
                code_parts = ["import bpy", "import math"]
                for obj_name, transforms in coalesced.items():
                    code_parts.append(f'obj = bpy.data.objects.get("{obj_name}")')
                    code_parts.append("if obj:")
                    for ttype, delta in transforms.items():
                        code_parts.append("    " + self._transform_to_bpy(obj_name, ttype, delta))

                        # Emit events for optional listeners (Lyria etc.)
                        event_map = {"move": "object_moved", "rotate": "object_rotated", "scale": "object_scaled"}
                        if ttype in event_map:
                            bus.emit(event_map[ttype], {"name": obj_name, "delta": delta})

                code = "\n".join(code_parts)
                self._send_to_blender(code)

            # Target ~60fps = 16.6ms per frame
            elapsed = time.perf_counter() - start
            sleep_time = max(0, 0.016 - elapsed)
            if sleep_time > 0:
                time.sleep(sleep_time)

    def _transform_to_bpy(self, obj_name: str, ttype: str, delta: list) -> str:
        """Convert a transform delta to a bpy code line."""
        if ttype == "move":
            return f"obj.location.x += {delta[0]}; obj.location.y += {delta[1]}; obj.location.z += {delta[2]}"
        elif ttype == "rotate":
            rx, ry, rz = math.radians(delta[0]), math.radians(delta[1]), math.radians(delta[2])
            return f"obj.rotation_euler.x += {rx}; obj.rotation_euler.y += {ry}; obj.rotation_euler.z += {rz}"
        elif ttype == "scale":
            return f"obj.scale.x *= {delta[0]}; obj.scale.y *= {delta[1]}; obj.scale.z *= {delta[2]}"
        return ""

    def _handle_select(self, data: dict) -> None:
        """Handle object selection from Overshoot."""
        code = f"""
import bpy
bpy.ops.object.select_all(action='DESELECT')
obj = bpy.data.objects.get("{data['object']}")
if obj:
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
"""
        self._send_to_blender(code)

    def _send_to_blender(self, code: str) -> None:
        """Send code to Blender via the dedicated persistent socket."""
        if not self._blender_sock:
            return
        try:
            msg = json.dumps({"type": "execute_code", "params": {"code": code}})
            self._blender_sock.sendall(msg.encode("utf-8"))
            # Read response to keep socket clean (non-blocking drain)
            self._blender_sock.settimeout(0.05)
            try:
                self._blender_sock.recv(65536)
            except socket.timeout:
                pass
            self._blender_sock.settimeout(None)
        except (BrokenPipeError, ConnectionResetError):
            # Reconnect
            try:
                self._blender_sock.close()
            except Exception:
                pass
            try:
                self._blender_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                self._blender_sock.connect((self.blender_host, self.blender_port))
            except Exception:
                self._blender_sock = None
```

**Step 4: Run test to verify it passes**

Run: `cd /Users/yashpatil/Desktop/vibecode && python3 -m pytest tests/test_overshoot_tool.py -v`
Expected: PASS

**Step 5: Commit**

```bash
git add tools/overshoot_tool.py tests/test_overshoot_tool.py
git commit -m "feat: add overshoot_tool with hot-path transform bridge (<50ms)"
```

---

### Task 7: Lyria Tool (Optional, Off by Default)

**Files:**
- Create: `tools/lyria_tool.py`
- Create: `tests/test_lyria_tool.py`

**Step 1: Write the test**

```python
# tests/test_lyria_tool.py
import pytest
import importlib

def test_lyria_not_imported_when_disabled(monkeypatch):
    monkeypatch.setenv("LYRIA_ENABLED", "false")
    # Force reimport
    import tools.lyria_tool as lt
    importlib.reload(lt)
    assert lt.is_enabled() is False

def test_lyria_enabled_when_flag_set(monkeypatch):
    monkeypatch.setenv("LYRIA_ENABLED", "true")
    import tools.lyria_tool as lt
    importlib.reload(lt)
    assert lt.is_enabled() is True

def test_generate_feedback_returns_none_when_disabled(monkeypatch):
    monkeypatch.setenv("LYRIA_ENABLED", "false")
    import tools.lyria_tool as lt
    importlib.reload(lt)
    result = lt.generate_feedback("object_moved", {"name": "Cube", "delta": [1, 0, 0]})
    assert result is None

def test_subscribe_to_bus_when_enabled(monkeypatch):
    monkeypatch.setenv("LYRIA_ENABLED", "true")
    import tools.lyria_tool as lt
    importlib.reload(lt)
    from event_bus import bus
    # Should have subscribed to events
    assert any(len(bus._subscribers.get(e, [])) > 0
               for e in ["object_moved", "object_scaled", "object_rotated"])
```

**Step 2: Run test to verify it fails**

Run: `cd /Users/yashpatil/Desktop/vibecode && python3 -m pytest tests/test_lyria_tool.py -v`
Expected: FAIL

**Step 3: Write implementation**

```python
# tools/lyria_tool.py
"""Lyria 3 audio analysis + sonic feedback tool. OFF BY DEFAULT.

Lazy-loaded: zero import cost when disabled. Subscribes to event bus only when enabled.
Backend-agnostic: can swap between ElevenLabs, Suno, or native Lyria.
"""

import os
import sys
import json

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config import Config

_enabled = None
_subscribed = False


def is_enabled() -> bool:
    global _enabled
    _enabled = Config().lyria_enabled
    return _enabled


def generate_feedback(event_type: str, params: dict) -> dict | None:
    """Generate audio feedback for a scene event. Returns None if disabled."""
    if not is_enabled():
        return None

    # Map events to audio parameters
    audio_map = {
        "object_moved": {"tone": "slide", "pitch_delta": _magnitude(params.get("delta", [0, 0, 0]))},
        "object_scaled": {"tone": "swell", "pitch_delta": _magnitude(params.get("delta", [1, 1, 1])) - 1},
        "object_rotated": {"tone": "whoosh", "pitch_delta": _magnitude(params.get("delta", [0, 0, 0]))},
        "object_created": {"tone": "chime", "pitch_delta": 0},
        "object_deleted": {"tone": "thud", "pitch_delta": 0},
    }

    cue = audio_map.get(event_type)
    if not cue:
        return None

    return {
        "event": event_type,
        "audio_cue": cue,
        "object": params.get("name", "unknown"),
    }


def analyze_audio(audio_path: str) -> dict | None:
    """Analyze an audio file for mood/tempo/texture. Returns None if disabled."""
    if not is_enabled():
        return None

    # Lazy import heavy audio libs
    try:
        import google.generativeai as genai
        from config import config
        genai.configure(api_key=config.gemini_api_key)
        model = genai.GenerativeModel("gemini-2.5-flash")

        audio_file = genai.upload_file(audio_path)
        response = model.generate_content(
            ["Analyze this audio. Return JSON: {\"mood\": str, \"tempo_bpm\": int, \"texture\": str, \"energy\": 0-1}", audio_file],
            generation_config=genai.GenerationConfig(response_mime_type="application/json"),
        )
        return json.loads(response.text.strip())
    except Exception as e:
        return {"error": str(e)}


def _magnitude(delta: list) -> float:
    return sum(d * d for d in delta) ** 0.5


def _on_event(event_type: str):
    """Create a handler for a specific event type."""
    def handler(data):
        generate_feedback(event_type, data or {})
    return handler


# Auto-subscribe to event bus if enabled
if is_enabled():
    from event_bus import bus
    _events = ["object_moved", "object_scaled", "object_rotated", "object_created", "object_deleted"]
    for evt in _events:
        bus.subscribe(evt, _on_event(evt))
    _subscribed = True
```

**Step 4: Run test to verify it passes**

Run: `cd /Users/yashpatil/Desktop/vibecode && python3 -m pytest tests/test_lyria_tool.py -v`
Expected: PASS

**Step 5: Commit**

```bash
git add tools/lyria_tool.py tests/test_lyria_tool.py
git commit -m "feat: add lyria_tool (optional audio feedback, off by default)"
```

---

### Task 8: Reference Tool

**Files:**
- Create: `tools/reference_tool.py`
- Create: `tests/test_reference_tool.py`

**Step 1: Write the test**

```python
# tests/test_reference_tool.py
import pytest
from unittest.mock import patch, MagicMock
from PIL import Image

MOCK_ANALYSIS = {
    "description": "A sleek aluminum desk lamp",
    "colors": [{"name": "silver", "rgb": [200, 200, 200], "percentage": 80}],
    "style": "minimalist",
    "shapes_detected": ["cylinder", "cone"],
    "estimated_dimensions": {"width_cm": 15, "height_cm": 40},
    "materials": [{"name": "aluminum", "metallic": 0.9, "roughness": 0.2}],
}

MOCK_SCENE = {
    "name": "Desk Lamp",
    "parts": [{"name": "Base", "shape": "cylinder", "dimensions": {"radius": 0.08, "depth": 0.02}, "position": [0, 0, 0], "color": "silver", "metallic": 1.0, "roughness": 0.2}],
    "camera": {"position": [1, -1, 0.5], "rotation": [60, 0, 45]},
    "lighting": [{"type": "SUN", "position": [0, 0, 5], "energy": 3, "color": [1, 1, 1]}],
}

@pytest.fixture
def sample_image(tmp_path):
    img = Image.new("RGB", (100, 100), color=(200, 200, 200))
    path = tmp_path / "ref.png"
    img.save(path)
    return str(path)

def test_from_image(sample_image):
    with patch("tools.reference_tool.nanobana_tool") as mock_nb, \
         patch("tools.reference_tool.gemini_tool") as mock_gt:
        mock_nb.analyze_image.return_value = MOCK_ANALYSIS
        mock_gt.from_reference.return_value = MOCK_SCENE
        from tools.reference_tool import from_image
        result = from_image(sample_image)
        assert "parts" in result
        mock_nb.analyze_image.assert_called_once()
        mock_gt.from_reference.assert_called_once()

def test_refine_from_reference(sample_image):
    with patch("tools.reference_tool.nanobana_tool") as mock_nb, \
         patch("tools.reference_tool.gemini_tool") as mock_gt:
        mock_nb.compare_reference.return_value = {
            "differences": ["base is wider"],
            "suggestions": {"modify": [{"name": "Base", "scale": [1.2, 1.2, 1]}]},
            "match_score": 0.6,
        }
        mock_gt.refine.return_value = {"add": [], "modify": [{"name": "Base", "scale": [1.2, 1.2, 1]}], "remove": []}
        from tools.reference_tool import refine_from_reference
        result = refine_from_reference(sample_image, MOCK_SCENE)
        assert "modify" in result

def test_from_sketch(sample_image):
    with patch("tools.reference_tool.nanobana_tool") as mock_nb, \
         patch("tools.reference_tool.gemini_tool") as mock_gt:
        mock_nb.enhance_image.return_value = "/tmp/enhanced.png"
        mock_nb.analyze_image.return_value = MOCK_ANALYSIS
        mock_gt.from_reference.return_value = MOCK_SCENE
        from tools.reference_tool import from_sketch
        result = from_sketch(sample_image)
        assert "parts" in result
        mock_nb.enhance_image.assert_called_once()
```

**Step 2: Run test to verify it fails**

Run: `cd /Users/yashpatil/Desktop/vibecode && python3 -m pytest tests/test_reference_tool.py -v`
Expected: FAIL

**Step 3: Write implementation**

```python
# tools/reference_tool.py
"""Generative referencing tool — image→3D, refine from reference, sketch→3D."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tools import nanobana_tool, gemini_tool
from config import config

try:
    import chromadb
    HAS_CHROMA = True
except ImportError:
    HAS_CHROMA = False


def from_image(image_path: str) -> dict:
    """Reference image → NanoBanana analysis → Gemini scene graph."""
    analysis = nanobana_tool.analyze_image(image_path)
    scene = gemini_tool.from_reference(analysis)
    _store_design(scene, analysis)
    return scene


def refine_from_reference(reference_image: str, current_scene: dict) -> dict:
    """Compare reference to current scene → generate targeted diff."""
    # Get viewport screenshot for comparison
    viewport_path = None
    try:
        viewport_analysis = nanobana_tool.analyze_viewport()
        import tempfile
        viewport_path = os.path.join(tempfile.gettempdir(), "viewport_capture.png")
    except Exception:
        pass

    if viewport_path and os.path.exists(viewport_path):
        comparison = nanobana_tool.compare_reference(reference_image, viewport_path)
    else:
        # Fall back to analyzing just the reference
        analysis = nanobana_tool.analyze_image(reference_image)
        comparison = {"differences": [analysis["description"]], "suggestions": {}}

    instruction = f"Based on reference comparison: {comparison.get('differences', [])}. Suggestions: {comparison.get('suggestions', {})}"
    diff = gemini_tool.refine(current_scene, instruction)
    return diff


def from_sketch(sketch_path: str) -> dict:
    """Hand-drawn sketch → enhanced → analyzed → scene graph."""
    enhanced = nanobana_tool.enhance_image(sketch_path)
    analysis = nanobana_tool.analyze_image(enhanced)
    scene = gemini_tool.from_reference(analysis)
    _store_design(scene, analysis)
    return scene


def _store_design(scene: dict, analysis: dict) -> None:
    """Store design in ChromaDB for future reference matching."""
    if not HAS_CHROMA:
        return
    try:
        client = chromadb.PersistentClient(path=config.chromadb_path)
        collection = client.get_or_create_collection(name="designs")
        import hashlib, json
        doc = json.dumps({"scene": scene, "analysis": analysis})
        doc_id = hashlib.sha256(doc.encode()).hexdigest()[:16]
        collection.add(
            documents=[analysis.get("description", "")],
            metadatas=[{"name": scene.get("name", ""), "style": analysis.get("style", ""), "parts_count": len(scene.get("parts", []))}],
            ids=[doc_id],
        )
    except Exception:
        pass
```

**Step 4: Run test to verify it passes**

Run: `cd /Users/yashpatil/Desktop/vibecode && python3 -m pytest tests/test_reference_tool.py -v`
Expected: PASS

**Step 5: Commit**

```bash
git add tools/reference_tool.py tests/test_reference_tool.py
git commit -m "feat: add reference_tool with image→3D, refine, sketch→3D"
```

---

### Task 9: Orchestrator

**Files:**
- Create: `orchestrator.py`
- Create: `tests/test_orchestrator.py`

**Step 1: Write the test**

```python
# tests/test_orchestrator.py
import pytest
from unittest.mock import patch, MagicMock

MOCK_SCENE = {
    "name": "Lamp",
    "parts": [{"name": "Base", "shape": "cylinder", "dimensions": {"radius": 0.1, "depth": 0.02}, "position": [0,0,0], "color": "silver", "metallic": 1.0, "roughness": 0.2}],
    "camera": {"position": [1, -1, 0.5], "rotation": [60, 0, 45]},
    "lighting": [{"type": "SUN", "position": [0, 0, 5], "energy": 3, "color": [1, 1, 1]}],
}

MOCK_DIFF = {"add": [], "modify": [{"name": "Base", "color": "gold"}], "remove": []}

def test_prompt_to_3d():
    with patch("orchestrator.gemini_tool") as mock_gt, \
         patch("orchestrator.scene_builder") as mock_sb:
        mock_gt.generate.return_value = MOCK_SCENE
        mock_sb.build_scene.return_value = {"parts": [{"name": "Base", "result": {"status": "success"}}]}
        from orchestrator import prompt_to_3d
        result = prompt_to_3d("a desk lamp")
        assert result["scene_graph"] == MOCK_SCENE
        mock_sb.build_scene.assert_called_once_with(MOCK_SCENE)

def test_image_to_3d():
    with patch("orchestrator.reference_tool") as mock_rt, \
         patch("orchestrator.scene_builder") as mock_sb:
        mock_rt.from_image.return_value = MOCK_SCENE
        mock_sb.build_scene.return_value = {"parts": []}
        from orchestrator import image_to_3d
        result = image_to_3d("/tmp/ref.png")
        assert result["scene_graph"] == MOCK_SCENE

def test_refine():
    with patch("orchestrator.gemini_tool") as mock_gt, \
         patch("orchestrator.scene_builder") as mock_sb:
        mock_gt.refine.return_value = MOCK_DIFF
        mock_sb.apply_diff.return_value = {"added": [], "modified": [{"name": "Base"}], "removed": []}
        from orchestrator import refine
        result = refine(MOCK_SCENE, "make the base gold")
        assert result["diff"] == MOCK_DIFF

def test_start_live_loop():
    with patch("orchestrator.OvershootBridge") as mock_ob:
        instance = MagicMock()
        mock_ob.return_value = instance
        from orchestrator import start_live_loop, stop_live_loop
        start_live_loop()
        instance.start.assert_called_once()
        stop_live_loop()
        instance.stop.assert_called_once()
```

**Step 2: Run test to verify it fails**

Run: `cd /Users/yashpatil/Desktop/vibecode && python3 -m pytest tests/test_orchestrator.py -v`
Expected: FAIL

**Step 3: Write implementation**

```python
# orchestrator.py
"""Orchestrator — routes between AI tools based on input mode.

Mode 1: prompt_to_3d (cold path, ~3-5s)
Mode 2: image_to_3d (warm path, ~5-8s)
Mode 3: refine (warm path, ~3-5s)
Mode 4: live loop (hot path, <50ms via Overshoot)
"""

import os
import sys

from tools import gemini_tool, reference_tool
import scene_builder
from tools.overshoot_tool import OvershootBridge
from config import config

_overshoot: OvershootBridge | None = None
_current_scene: dict | None = None


def prompt_to_3d(prompt: str) -> dict:
    """Mode 1: Text prompt → Gemini → Blender."""
    global _current_scene
    scene_graph = gemini_tool.generate(prompt)
    build_result = scene_builder.build_scene(scene_graph)
    _current_scene = scene_graph
    return {"scene_graph": scene_graph, "build_result": build_result}


def image_to_3d(image_path: str) -> dict:
    """Mode 2: Reference image → NanoBanana → Gemini → Blender."""
    global _current_scene
    scene_graph = reference_tool.from_image(image_path)
    build_result = scene_builder.build_scene(scene_graph)
    _current_scene = scene_graph
    return {"scene_graph": scene_graph, "build_result": build_result}


def refine(current_scene: dict | None = None, instruction: str = "",
           reference_image: str | None = None) -> dict:
    """Mode 3: Refine current scene via instruction or reference image."""
    global _current_scene
    scene = current_scene or _current_scene
    if not scene:
        raise ValueError("No current scene to refine. Use prompt_to_3d or image_to_3d first.")

    if reference_image:
        diff = reference_tool.refine_from_reference(reference_image, scene)
    else:
        diff = gemini_tool.refine(scene, instruction)

    apply_result = scene_builder.apply_diff(diff)

    # Update current scene with modifications
    if _current_scene:
        _apply_diff_to_scene(_current_scene, diff)

    return {"diff": diff, "apply_result": apply_result}


def start_live_loop(ws_url: str = None) -> None:
    """Mode 4: Start Overshoot real-time hand tracking."""
    global _overshoot
    if _overshoot:
        _overshoot.stop()

    _overshoot = OvershootBridge(ws_url=ws_url)
    _overshoot.start()


def stop_live_loop() -> None:
    """Stop the Overshoot live loop."""
    global _overshoot
    if _overshoot:
        _overshoot.stop()
        _overshoot = None


def sketch_to_3d(sketch_path: str) -> dict:
    """Bonus: Hand-drawn sketch → 3D."""
    global _current_scene
    scene_graph = reference_tool.from_sketch(sketch_path)
    build_result = scene_builder.build_scene(scene_graph)
    _current_scene = scene_graph
    return {"scene_graph": scene_graph, "build_result": build_result}


def get_current_scene() -> dict | None:
    """Return the current scene graph."""
    return _current_scene


def _apply_diff_to_scene(scene: dict, diff: dict) -> None:
    """Update in-memory scene graph with diff changes."""
    parts = {p["name"]: p for p in scene.get("parts", [])}

    for name in diff.get("remove", []):
        parts.pop(name, None)

    for mod in diff.get("modify", []):
        name = mod["name"]
        if name in parts:
            for k, v in mod.items():
                if k != "name":
                    parts[name][k] = v

    for part in diff.get("add", []):
        parts[part["name"]] = part

    scene["parts"] = list(parts.values())
```

**Step 4: Run test to verify it passes**

Run: `cd /Users/yashpatil/Desktop/vibecode && python3 -m pytest tests/test_orchestrator.py -v`
Expected: PASS

**Step 5: Commit**

```bash
git add orchestrator.py tests/test_orchestrator.py
git commit -m "feat: add orchestrator with 4 modes (prompt, image, refine, live loop)"
```

---

### Task 10: Install Dependencies & Integration Test

**Step 1: Install all dependencies**

```bash
pip3 install opencv-python-headless Pillow numpy chromadb websockets
```

**Step 2: Create integration test**

```python
# tests/test_integration.py
"""Integration test — full pipeline with Blender (requires running Blender + MCP addon)."""
import pytest
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Skip if Blender not running
def blender_available():
    import socket
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(1)
    try:
        s.connect(("localhost", 9876))
        s.close()
        return True
    except Exception:
        return False

pytestmark = pytest.mark.skipif(not blender_available(), reason="Blender MCP not running")

def test_full_prompt_to_3d():
    from orchestrator import prompt_to_3d
    result = prompt_to_3d("a simple red cube on a white plane")
    assert result["scene_graph"]["parts"]
    assert all(p["result"]["status"] == "success" for p in result["build_result"]["parts"])

def test_refine_flow():
    from orchestrator import prompt_to_3d, refine
    prompt_to_3d("a blue sphere")
    result = refine(instruction="make the sphere larger and gold")
    assert result["diff"] is not None
```

**Step 3: Run unit tests (no Blender needed)**

```bash
cd /Users/yashpatil/Desktop/vibecode && python3 -m pytest tests/ -v --ignore=tests/test_integration.py
```
Expected: ALL PASS

**Step 4: Run integration test (needs Blender)**

```bash
cd /Users/yashpatil/Desktop/vibecode && python3 -m pytest tests/test_integration.py -v
```
Expected: PASS (if Blender running)

**Step 5: Commit**

```bash
git add tests/test_integration.py
git commit -m "test: add integration tests for full pipeline"
```
