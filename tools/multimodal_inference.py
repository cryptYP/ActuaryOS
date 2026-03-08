"""Multimodal inference engine — fuses voice, gesture, and camera context
into unified intent operations for Blender.

When the user speaks while gesturing or showing something to the camera,
this module combines those signals so the AI understands the full context:
- "make THAT red" + point gesture → set_color on pointed-at object
- "something like this" + camera frame → visual prompt generation
- "move it here" + fist drag gesture → move to gesture position
- "delete this" + point gesture → delete pointed-at object

The module maintains a short-lived context window (~2s) that accumulates
signals from all modalities before flushing a combined intent.
"""

import base64
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from event_bus import bus

# Lazy imports
_intent_adapter = None
_gemini_tool = None


def _get_intent_adapter():
    global _intent_adapter
    if _intent_adapter is None:
        import tools.intent_adapter as _ia
        _intent_adapter = _ia
    return _intent_adapter


def _get_gemini_tool():
    global _gemini_tool
    if _gemini_tool is None:
        import tools.gemini_tool as _gt
        _gemini_tool = _gt
    return _gemini_tool


# ---------------------------------------------------------------------------
# Multimodal context buffer
# ---------------------------------------------------------------------------

class MultimodalContext:
    """Accumulates signals from voice, gesture, and camera within a time window."""

    def __init__(self, window_ms: float = 2000):
        self.window_ms = window_ms
        self.voice_transcript: str = ""
        self.voice_timestamp: float = 0
        self.gesture_name: str | None = None
        self.gesture_landmarks: list[dict] | None = None
        self.gesture_timestamp: float = 0
        self.camera_frame_b64: str | None = None
        self.camera_timestamp: float = 0
        self.selected_object: str | None = None
        self.scene_objects: list[str] = []

    def update_voice(self, transcript: str, selected_object: str | None = None,
                     scene_objects: list[str] | None = None):
        self.voice_transcript = transcript
        self.voice_timestamp = time.time() * 1000
        if selected_object is not None:
            self.selected_object = selected_object
        if scene_objects is not None:
            self.scene_objects = list(scene_objects)

    def update_gesture(self, gesture_name: str, landmarks: list[dict] | None = None):
        self.gesture_name = gesture_name
        self.gesture_landmarks = landmarks
        self.gesture_timestamp = time.time() * 1000

    def update_camera(self, frame_b64: str):
        self.camera_frame_b64 = frame_b64
        self.camera_timestamp = time.time() * 1000

    def has_voice(self) -> bool:
        now = time.time() * 1000
        return bool(self.voice_transcript) and (now - self.voice_timestamp) < self.window_ms

    def has_gesture(self) -> bool:
        now = time.time() * 1000
        return self.gesture_name is not None and (now - self.gesture_timestamp) < self.window_ms

    def has_camera(self) -> bool:
        now = time.time() * 1000
        return self.camera_frame_b64 is not None and (now - self.camera_timestamp) < self.window_ms

    def active_modalities(self) -> list[str]:
        mods = []
        if self.has_voice():
            mods.append("voice")
        if self.has_gesture():
            mods.append("gesture")
        if self.has_camera():
            mods.append("camera")
        return mods

    def clear(self):
        self.voice_transcript = ""
        self.voice_timestamp = 0
        self.gesture_name = None
        self.gesture_landmarks = None
        self.gesture_timestamp = 0
        self.camera_frame_b64 = None
        self.camera_timestamp = 0


# ---------------------------------------------------------------------------
# Deictic resolution — "this", "that", "here", "there" + gesture
# ---------------------------------------------------------------------------

_DEICTIC_WORDS = {"this", "that", "these", "those", "here", "there", "it"}


def _has_deictic(transcript: str) -> bool:
    words = set(transcript.lower().split())
    return bool(words & _DEICTIC_WORDS)


def _resolve_deictic_target(gesture_name: str, landmarks: list[dict] | None,
                            scene_objects: list[str], selected: str | None) -> str | None:
    """Resolve a deictic reference ("this", "that") using gesture context.

    If the user is pointing, we cycle through scene objects (simplified
    spatial resolution). If fist/pinch, we use the currently selected object.
    """
    if gesture_name == "point" and scene_objects:
        # In a full implementation we'd raycast from fingertip.
        # For now, use selected or first object.
        return selected or (scene_objects[0] if scene_objects else None)
    # For other gestures, the deictic refers to the selected object
    return selected


# ---------------------------------------------------------------------------
# Gemini multimodal fusion prompt
# ---------------------------------------------------------------------------

_FUSION_PROMPT = """You are a multimodal 3D design assistant. The user is interacting with
a Blender scene using MULTIPLE input modalities simultaneously. Combine all signals
to understand their full intent and return precise operations.

Context:
- Selected object: {selected_object}
- Scene objects: {scene_objects}
- Active modalities: {modalities}

{voice_section}
{gesture_section}
{camera_section}

Available operations:
  create_cube, create_sphere, create_cylinder, create_torus, create_plane,
  move (delta=[x,y,z]), rotate (angles=[rx,ry,rz]), scale (factor=float),
  mirror, duplicate, duplicate_array (count=int),
  extrude, inset, bevel, smooth, subdivide, hollow,
  boolean_union (other="name"), boolean_subtract (other="name"),
  set_material (material="name" or metallic/roughness), set_color (color="name"),
  select (target="name"), delete, hide, show, clear_scene,
  focus_camera, toggle_wireframe, apply_studio_lighting,
  reset_transform, snap_to_ground, center_origin, rename (name="new"),
  undo, redo, semantic_edit (instruction="...")

IMPORTANT: When the user says "this/that/here" while pointing, the target is the
object they're pointing at ({deictic_target}).

When the user shows a reference image while speaking, use visual_generate mode
to create what they're describing, incorporating visual details from the camera.

Return a JSON array of operation objects:
[{{"operation": "...", "target": "..." or null, "parameters": {{...}}}}]

Return ONLY the JSON array."""


# ---------------------------------------------------------------------------
# MultimodalInferenceEngine
# ---------------------------------------------------------------------------

class MultimodalInferenceEngine:
    """Fuses voice + gesture + camera signals into Blender operations.

    Usage::

        engine = MultimodalInferenceEngine()

        # Feed signals as they arrive
        engine.update_voice("make that red", selected="Cube", objects=["Cube","Sphere"])
        engine.update_gesture("point", landmarks=[...])

        # Process fused context
        ops = engine.process()
        # Returns [{"operation": "set_color", "target": "Cube", "parameters": {"color": "red"}}]
    """

    def __init__(self, context_window_ms: float = 2000):
        self.ctx = MultimodalContext(window_ms=context_window_ms)
        self._last_process_time: float = 0

    def update_voice(self, transcript: str, selected_object: str | None = None,
                     scene_objects: list[str] | None = None):
        self.ctx.update_voice(transcript, selected_object, scene_objects)

    def update_gesture(self, gesture_name: str, landmarks: list[dict] | None = None):
        self.ctx.update_gesture(gesture_name, landmarks)

    def update_camera(self, frame_b64: str):
        self.ctx.update_camera(frame_b64)

    def set_context(self, selected_object: str | None, scene_objects: list[str]):
        self.ctx.selected_object = selected_object
        self.ctx.scene_objects = list(scene_objects)

    def process(self) -> list[dict]:
        """Process all accumulated multimodal context and return operations.

        If only one modality is active, delegates to the appropriate
        single-modal engine. If multiple modalities are active, uses
        Gemini to fuse them intelligently.
        """
        modalities = self.ctx.active_modalities()

        if not modalities:
            return []

        # Single modality — delegate to existing engines
        if len(modalities) == 1:
            if modalities[0] == "voice":
                return self._process_voice_only()
            elif modalities[0] == "gesture":
                return self._process_gesture_only()
            elif modalities[0] == "camera":
                return self._process_camera_only()

        # Multiple modalities — fuse with AI
        ops = self._fuse_multimodal(modalities)

        bus.emit("multimodal_inference", {
            "modalities": modalities,
            "operation_count": len(ops),
            "transcript": self.ctx.voice_transcript,
            "gesture": self.ctx.gesture_name,
            "has_camera": self.ctx.has_camera(),
        })

        self.ctx.clear()
        return ops

    def _process_voice_only(self) -> list[dict]:
        """Delegate to the voice inference engine."""
        from tools.voice_inference import get_engine
        engine = get_engine()
        engine.set_context(self.ctx.selected_object, self.ctx.scene_objects)
        ops = engine.process_continuous(self.ctx.voice_transcript, is_final=True)
        self.ctx.clear()
        return ops

    def _process_gesture_only(self) -> list[dict]:
        """Delegate to the gesture engine."""
        from tools.gesture_engine import get_engine
        engine = get_engine()
        engine.set_context(self.ctx.selected_object, self.ctx.scene_objects)
        if self.ctx.gesture_landmarks:
            ops = engine.process_landmarks(self.ctx.gesture_landmarks)
        else:
            ops = []
        self.ctx.clear()
        return ops

    def _process_camera_only(self) -> list[dict]:
        """Delegate to visual prompt tool."""
        from tools.visual_prompt_tool import analyze_camera_frame
        result = analyze_camera_frame(self.ctx.camera_frame_b64)
        ops = []
        nested = result.get("result", {})
        if isinstance(nested, dict):
            if "scene_graph" in nested:
                ops.append({
                    "operation": "_build_scene",
                    "target": None,
                    "parameters": {"scene_graph": nested["scene_graph"]},
                })
            elif "operations" in nested:
                ops.extend(nested["operations"])
        self.ctx.clear()
        return ops

    def _fuse_multimodal(self, modalities: list[str]) -> list[dict]:
        """Use Gemini to fuse multiple modality signals into operations."""

        # Check for simple deictic + gesture cases we can handle without AI
        if "voice" in modalities and "gesture" in modalities:
            fast_ops = self._try_fast_deictic_resolve()
            if fast_ops:
                return fast_ops

        # Build Gemini prompt sections
        voice_section = ""
        if "voice" in modalities:
            voice_section = f'Voice transcript: "{self.ctx.voice_transcript}"'

        gesture_section = ""
        if "gesture" in modalities:
            gesture_section = f"Gesture detected: {self.ctx.gesture_name}"
            if self.ctx.gesture_name == "point":
                gesture_section += " (user is pointing at something)"
            elif self.ctx.gesture_name == "fist":
                gesture_section += " (user is grabbing/dragging)"
            elif self.ctx.gesture_name == "pinch":
                gesture_section += " (user is pinching to scale)"
            elif self.ctx.gesture_name == "open_hand":
                gesture_section += " (user has open hand — create gesture)"

        camera_section = ""
        if "camera" in modalities:
            camera_section = "Camera: User is showing something to the camera (a reference image, sketch, or object)"

        deictic_target = _resolve_deictic_target(
            self.ctx.gesture_name or "",
            self.ctx.gesture_landmarks,
            self.ctx.scene_objects,
            self.ctx.selected_object,
        )

        prompt = _FUSION_PROMPT.format(
            selected_object=self.ctx.selected_object or "None",
            scene_objects=", ".join(self.ctx.scene_objects) if self.ctx.scene_objects else "empty",
            modalities=", ".join(modalities),
            voice_section=voice_section,
            gesture_section=gesture_section,
            camera_section=camera_section,
            deictic_target=deictic_target or "unknown",
        )

        # If camera is active, use vision model
        if "camera" in modalities and self.ctx.camera_frame_b64:
            try:
                from tools.visual_prompt_tool import _call_gemini_vision
                raw = _call_gemini_vision(
                    self.ctx.camera_frame_b64,
                    prompt,
                    system_prompt="You are a multimodal 3D design assistant that fuses voice, gesture, and visual signals.",
                )
                return self._parse_ops(raw)
            except Exception as e:
                bus.emit("multimodal_error", {"error": str(e)})
                # Fall through to text-only Gemini

        # Text-only Gemini fusion
        try:
            gemini = _get_gemini_tool()
            result = gemini.generate(prompt, lite=True)
            if isinstance(result, dict) and "text" in result:
                return self._parse_ops(result["text"])
            elif isinstance(result, str):
                return self._parse_ops(result)
        except Exception as e:
            bus.emit("multimodal_error", {"error": str(e)})

        return []

    def _try_fast_deictic_resolve(self) -> list[dict] | None:
        """Try to resolve voice+gesture without AI for common deictic patterns.

        Returns operations if resolved, None if AI fusion is needed.
        """
        transcript = self.ctx.voice_transcript.lower().strip()
        gesture = self.ctx.gesture_name
        target = self.ctx.selected_object

        # Resolve deictic target from gesture
        if _has_deictic(transcript) and gesture == "point":
            target = _resolve_deictic_target(
                gesture, self.ctx.gesture_landmarks,
                self.ctx.scene_objects, self.ctx.selected_object,
            )

        if not target:
            return None

        # "delete this/that" + point
        if any(w in transcript for w in ("delete", "remove", "erase", "get rid of")):
            return [{"operation": "delete", "target": target, "parameters": {}}]

        # "make this/that [color]" + point
        from tools.voice_inference import _COLOR_MAP
        for color_name in _COLOR_MAP:
            if color_name in transcript and any(w in transcript for w in ("make", "set", "paint", "color")):
                return [{"operation": "set_color", "target": target, "parameters": {"color": color_name}}]

        # "scale/bigger/smaller this" + point/pinch
        if any(w in transcript for w in ("bigger", "larger", "scale up")):
            return [{"operation": "scale", "target": target, "parameters": {"factor": 1.5}}]
        if any(w in transcript for w in ("smaller", "tiny", "scale down")):
            return [{"operation": "scale", "target": target, "parameters": {"factor": 0.67}}]

        # "move this [direction]" + gesture
        from tools.voice_inference import _DIRECTION_VECTORS
        for direction, vec in _DIRECTION_VECTORS.items():
            if direction in transcript and any(w in transcript for w in ("move", "push", "shift")):
                return [{"operation": "move", "target": target, "parameters": {"delta": vec}}]

        # "hide this" + point
        if "hide" in transcript:
            return [{"operation": "hide", "target": target, "parameters": {}}]

        # "duplicate this" + point
        if any(w in transcript for w in ("duplicate", "copy", "clone")):
            return [{"operation": "duplicate", "target": target, "parameters": {}}]

        # "smooth this" + point
        if "smooth" in transcript:
            return [{"operation": "smooth", "target": target, "parameters": {}}]

        # "bevel this" + point
        if "bevel" in transcript:
            return [{"operation": "bevel", "target": target, "parameters": {"width": 0.1, "segments": 3}}]

        return None  # Needs AI fusion

    @staticmethod
    def _parse_ops(raw: str) -> list[dict]:
        """Parse a JSON response from Gemini into operation dicts."""
        cleaned = raw.strip()
        if cleaned.startswith("```"):
            lines = cleaned.split("\n")
            lines = [l for l in lines if not l.strip().startswith("```")]
            cleaned = "\n".join(lines)

        try:
            parsed = json.loads(cleaned)
        except json.JSONDecodeError:
            return []

        if isinstance(parsed, list):
            return [
                {
                    "operation": e["operation"],
                    "target": e.get("target"),
                    "parameters": e.get("parameters", {}),
                }
                for e in parsed
                if isinstance(e, dict) and "operation" in e
            ]
        elif isinstance(parsed, dict) and "operation" in parsed:
            return [{
                "operation": parsed["operation"],
                "target": parsed.get("target"),
                "parameters": parsed.get("parameters", {}),
            }]
        return []


# ---------------------------------------------------------------------------
# Singleton
# ---------------------------------------------------------------------------

_engine: MultimodalInferenceEngine | None = None


def get_engine() -> MultimodalInferenceEngine:
    global _engine
    if _engine is None:
        _engine = MultimodalInferenceEngine()
    return _engine
