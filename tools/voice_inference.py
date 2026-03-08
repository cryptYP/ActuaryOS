"""Voice-to-3D inference engine — converts streaming speech into Blender operations.

Takes interim and final speech transcripts and produces executable operation
dicts compatible with intent_adapter.execute_operation(). Designed for real-time
"building as I speak" workflow where partial transcripts arrive incrementally.

Key design:
- Interim transcripts use fast regex matching (< 5ms) for immediate execution.
- Final transcripts fall back to Gemini lite for complex/ambiguous commands.
- A deduplication set prevents re-firing operations from growing interim text.
- Event bus integration broadcasts every executed operation.
"""

import os
import re
import sys
import time
from typing import Any

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from event_bus import bus

# Lazy imports to avoid hard failures when optional deps are missing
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
# Color name to RGB mapping
# ---------------------------------------------------------------------------

_COLOR_MAP: dict[str, list[float]] = {
    "red":     [1.0, 0.0, 0.0, 1.0],
    "green":   [0.0, 0.8, 0.0, 1.0],
    "blue":    [0.0, 0.3, 1.0, 1.0],
    "yellow":  [1.0, 0.9, 0.0, 1.0],
    "orange":  [1.0, 0.5, 0.0, 1.0],
    "purple":  [0.6, 0.0, 0.8, 1.0],
    "pink":    [1.0, 0.4, 0.7, 1.0],
    "white":   [1.0, 1.0, 1.0, 1.0],
    "black":   [0.0, 0.0, 0.0, 1.0],
    "gray":    [0.5, 0.5, 0.5, 1.0],
    "grey":    [0.5, 0.5, 0.5, 1.0],
    "brown":   [0.5, 0.25, 0.0, 1.0],
    "gold":    [1.0, 0.84, 0.0, 1.0],
    "silver":  [0.75, 0.75, 0.75, 1.0],
    "cyan":    [0.0, 1.0, 1.0, 1.0],
    "magenta": [1.0, 0.0, 1.0, 1.0],
}

_COLOR_NAMES = "|".join(_COLOR_MAP.keys())

# ---------------------------------------------------------------------------
# Voice pattern definitions
#
# Each entry: (compiled_regex, handler_function)
# handler_function(match, context) -> dict  (an operation dict)
#
# Patterns are tested in order; first match wins per segment.
# ---------------------------------------------------------------------------


def _op(operation: str, target: str | None = None, **params) -> dict:
    """Shorthand to build an operation dict."""
    return {"operation": operation, "target": target, "parameters": params}


def _make_create(match: re.Match, ctx: dict) -> dict:
    shape = match.group("shape").strip().lower()
    # Normalize synonyms
    shape_map = {
        "cube": "create_cube",
        "box": "create_cube",
        "sphere": "create_sphere",
        "ball": "create_sphere",
        "cylinder": "create_cylinder",
        "tube": "create_cylinder",
        "torus": "create_torus",
        "donut": "create_torus",
        "ring": "create_torus",
        "plane": "create_plane",
        "floor": "create_plane",
    }
    op = shape_map.get(shape)
    if op is None:
        return _op("create_cube")
    return _op(op)


def _make_scale_up(match: re.Match, ctx: dict) -> dict:
    return _op("scale", target=ctx.get("selected_object"),
               factor=1.5)


def _make_scale_down(match: re.Match, ctx: dict) -> dict:
    return _op("scale", target=ctx.get("selected_object"),
               factor=0.67)


_DIRECTION_VECTORS: dict[str, list[float]] = {
    "up":       [0.0, 0.0, 1.0],
    "down":     [0.0, 0.0, -1.0],
    "left":     [-1.0, 0.0, 0.0],
    "right":    [1.0, 0.0, 0.0],
    "forward":  [0.0, 1.0, 0.0],
    "forwards": [0.0, 1.0, 0.0],
    "back":     [0.0, -1.0, 0.0],
    "backward": [0.0, -1.0, 0.0],
    "backwards": [0.0, -1.0, 0.0],
}


def _make_move(match: re.Match, ctx: dict) -> dict:
    direction = match.group("dir").strip().lower()
    vec = _DIRECTION_VECTORS.get(direction, [0.0, 0.0, 1.0])
    return _op("move", target=ctx.get("selected_object"),
               delta=vec)


def _make_rotate(match: re.Match, ctx: dict) -> dict:
    return _op("rotate", target=ctx.get("selected_object"),
               angles=[0, 0, 45])


def _make_color(match: re.Match, ctx: dict) -> dict:
    color_name = match.group("color").strip().lower()
    return _op("set_color", target=ctx.get("selected_object"),
               color=color_name)


def _make_delete(match: re.Match, ctx: dict) -> dict:
    return _op("delete", target=ctx.get("selected_object"))


def _make_smooth(match: re.Match, ctx: dict) -> dict:
    return _op("smooth", target=ctx.get("selected_object"))


def _make_bevel(match: re.Match, ctx: dict) -> dict:
    return _op("bevel", target=ctx.get("selected_object"),
               width=0.1, segments=3)


def _make_subdivide(match: re.Match, ctx: dict) -> dict:
    return _op("subdivide", target=ctx.get("selected_object"),
               levels=2)


def _make_extrude(match: re.Match, ctx: dict) -> dict:
    return _op("extrude", target=ctx.get("selected_object"),
               amount=1.0)


def _make_mirror(match: re.Match, ctx: dict) -> dict:
    return _op("mirror", target=ctx.get("selected_object"))


def _make_duplicate(match: re.Match, ctx: dict) -> dict:
    return _op("duplicate", target=ctx.get("selected_object"))


def _make_undo(_match: re.Match, ctx: dict) -> dict:
    return _op("undo")


def _make_redo(_match: re.Match, ctx: dict) -> dict:
    return _op("redo")


def _make_clear(_match: re.Match, ctx: dict) -> dict:
    return _op("clear_scene")


# Compiled pattern table — order matters (first match wins).
_VOICE_PATTERNS: list[tuple[re.Pattern, Any]] = [
    # Primitives
    (re.compile(
        r"\b(?:add|create|make|place|spawn|insert|put)\s+(?:a\s+)?(?P<shape>"
        r"cube|box|sphere|ball|cylinder|tube|torus|donut|ring|plane|floor)\b",
        re.IGNORECASE,
    ), _make_create),

    # Scale
    (re.compile(
        r"\b(?:make|scale)\s+(?:it\s+|that\s+)?(?:much\s+)?(?P<dir>bigger|larger|huge|enormous)\b",
        re.IGNORECASE,
    ), _make_scale_up),
    (re.compile(
        r"\b(?:make|scale)\s+(?:it\s+|that\s+)?(?:much\s+)?(?P<dir>smaller|tiny|tinier|little)\b",
        re.IGNORECASE,
    ), _make_scale_down),
    (re.compile(r"\bscale\s+up\b", re.IGNORECASE), _make_scale_up),
    (re.compile(r"\bscale\s+down\b", re.IGNORECASE), _make_scale_down),

    # Move
    (re.compile(
        r"\b(?:move|push|shift|slide|nudge)\s+(?:it\s+|that\s+)?(?P<dir>"
        r"up|down|left|right|forward|forwards|back|backward|backwards)\b",
        re.IGNORECASE,
    ), _make_move),

    # Rotate
    (re.compile(
        r"\b(?:rotate|spin|turn|twist)\s+(?:it|that)?\b",
        re.IGNORECASE,
    ), _make_rotate),

    # Color
    (re.compile(
        r"\b(?:make|set|change|paint|color|colour)\s+(?:it\s+|that\s+)?(?P<color>"
        + _COLOR_NAMES + r")\b",
        re.IGNORECASE,
    ), _make_color),

    # Delete / remove
    (re.compile(
        r"\b(?:delete|remove|destroy|erase|get rid of)\s*(?:it|that|this)?\b",
        re.IGNORECASE,
    ), _make_delete),

    # Mesh ops
    (re.compile(r"\bsmooth\s*(?:it|that|this)?\b", re.IGNORECASE), _make_smooth),
    (re.compile(r"\bbevel\s*(?:it|that|this)?\b", re.IGNORECASE), _make_bevel),
    (re.compile(r"\bsubdivide\s*(?:it|that|this)?\b", re.IGNORECASE), _make_subdivide),
    (re.compile(r"\bextrude\s*(?:it|that|this)?\b", re.IGNORECASE), _make_extrude),
    (re.compile(r"\bmirror\s*(?:it|that|this)?\b", re.IGNORECASE), _make_mirror),
    (re.compile(r"\b(?:duplicate|copy|clone)\s*(?:it|that|this)?\b", re.IGNORECASE), _make_duplicate),

    # Undo / redo
    (re.compile(r"\bundo\b", re.IGNORECASE), _make_undo),
    (re.compile(r"\bredo\b", re.IGNORECASE), _make_redo),

    # Clear scene
    (re.compile(r"\bclear\s+(?:everything|scene|all)\b", re.IGNORECASE), _make_clear),
]


# ---------------------------------------------------------------------------
# Gemini fallback prompt
# ---------------------------------------------------------------------------

_GEMINI_PARSE_PROMPT = """You are a voice-to-3D command parser. The user spoke the following command
while designing a 3D scene in Blender. Parse it into a list of operations.

Available operations: create_cube, create_sphere, create_cylinder, create_torus, create_plane,
move, rotate, scale, mirror, duplicate, duplicate_array, extrude, inset, bevel, taper, smooth,
subdivide, boolean_union, boolean_subtract, hollow, set_material, set_finish, set_color,
set_colorway, apply_studio_lighting, semantic_edit, delete.

Current scene context:
- Selected object: {selected_object}
- Scene objects: {scene_objects}

Return a JSON array of operation objects. Each object must have:
  "operation": string (one of the above),
  "target": string or null,
  "parameters": dict

If the command describes a complex object (e.g. "make a coffee table with four legs"),
break it into multiple create + move operations to approximate the shape.

User command: "{transcript}"

Return ONLY the JSON array, no markdown fences."""


# ---------------------------------------------------------------------------
# VoiceInferenceEngine
# ---------------------------------------------------------------------------


class VoiceInferenceEngine:
    """Converts streaming speech transcripts into executable Blender operations.

    Usage::

        engine = VoiceInferenceEngine()
        # As interim transcripts arrive:
        ops = engine.process_continuous("add a", is_final=False)   # []
        ops = engine.process_continuous("add a cube", is_final=False)  # [create_cube op]
        ops = engine.process_continuous("add a cube and make it red", is_final=True)
        # ^ returns [set_color op] (cube was already fired)

    The engine tracks which phrases it has already matched and executed to
    avoid duplicate firings as the interim transcript grows incrementally.
    """

    def __init__(self):
        # Deduplication: set of canonical strings for operations already fired
        self._executed_phrases: set[str] = set()

        # Scene context
        self._selected_object: str | None = None
        self._scene_objects: list[str] = []

        # Timing stats
        self._last_process_ms: float = 0.0

    # -- Context management --------------------------------------------------

    def set_context(self, selected_object: str | None, scene_objects: list[str]) -> None:
        """Update the current scene context for target resolution.

        Args:
            selected_object: Name of the currently selected object, or None.
            scene_objects: List of all object names in the scene.
        """
        self._selected_object = selected_object
        self._scene_objects = list(scene_objects)

    def reset(self) -> None:
        """Clear deduplication state between utterances."""
        self._executed_phrases.clear()

    @property
    def last_process_ms(self) -> float:
        """Time in ms for the most recent process call."""
        return self._last_process_ms

    # -- Internal context dict -----------------------------------------------

    def _ctx(self) -> dict:
        return {
            "selected_object": self._selected_object,
            "scene_objects": self._scene_objects,
        }

    # -- Deduplication key ---------------------------------------------------

    @staticmethod
    def _dedup_key(match_str: str, operation: dict) -> str:
        """Build a canonical dedup key from the matched text and operation."""
        # Use the matched text span to uniquely identify what was fired.
        return f"{match_str.strip().lower()}::{operation['operation']}"

    # -- Interim (keyword) processing ----------------------------------------

    def process_interim(self, transcript: str) -> list[dict]:
        """Fast keyword-based parsing of a partial (interim) transcript.

        Scans the transcript for all regex pattern matches, filters out any
        that have already been executed, and returns new operations.

        Args:
            transcript: The current interim transcript text.

        Returns:
            List of operation dicts (may be empty).
        """
        t0 = time.perf_counter()
        ops: list[dict] = []
        ctx = self._ctx()

        for pattern, handler in _VOICE_PATTERNS:
            for m in pattern.finditer(transcript):
                matched_text = m.group(0)
                op = handler(m, ctx)
                key = self._dedup_key(matched_text, op)
                if key not in self._executed_phrases:
                    self._executed_phrases.add(key)
                    op["_match"] = matched_text
                    op["_dedup_key"] = key
                    ops.append(op)

                    # If we just created something, auto-select it for
                    # subsequent commands in the same utterance.
                    if op["operation"].startswith("create_"):
                        shape = op["operation"].replace("create_", "").capitalize()
                        self._selected_object = shape
                        ctx["selected_object"] = shape

                    # Backfill target for ops that need one but got None
                    if op.get("target") is None and op["operation"] not in (
                        "create_cube", "create_sphere", "create_cylinder",
                        "create_torus", "create_plane", "clear_scene",
                        "undo", "redo", "apply_studio_lighting",
                    ):
                        op["target"] = ctx.get("selected_object")

        self._last_process_ms = (time.perf_counter() - t0) * 1000.0

        # Emit events
        for op in ops:
            bus.emit("voice_operation", {
                "operation": op["operation"],
                "target": op.get("target"),
                "parameters": op.get("parameters", {}),
                "source": "interim",
                "matched_text": op.get("_match", ""),
            })

        return ops

    # -- Final (Gemini-backed) processing ------------------------------------

    def process_final(self, transcript: str) -> list[dict]:
        """Process a finalized transcript.

        First attempts keyword matching for any un-executed patterns.
        If no keywords matched at all (the transcript is complex/ambiguous),
        falls back to Gemini lite for AI-based parsing.

        Args:
            transcript: The final transcript text.

        Returns:
            List of operation dicts.
        """
        t0 = time.perf_counter()

        # First pass — pick up any remaining keyword matches
        keyword_ops = self.process_interim(transcript)

        # If keywords matched, we're done — no need for Gemini
        if keyword_ops:
            self._last_process_ms = (time.perf_counter() - t0) * 1000.0
            return keyword_ops

        # Check if ANY pattern matches exist (even already-executed ones)
        has_any_match = False
        for pattern, _ in _VOICE_PATTERNS:
            if pattern.search(transcript):
                has_any_match = True
                break

        # If simple patterns cover the transcript, all ops were already
        # executed during interim — nothing new to do.
        if has_any_match:
            self._last_process_ms = (time.perf_counter() - t0) * 1000.0
            return []

        # Complex / ambiguous command — use Gemini
        ops = self._gemini_parse(transcript)
        self._last_process_ms = (time.perf_counter() - t0) * 1000.0
        return ops

    def _gemini_parse(self, transcript: str) -> list[dict]:
        """Use Gemini lite to parse a complex voice command into operations."""
        import json as _json

        prompt = _GEMINI_PARSE_PROMPT.format(
            selected_object=self._selected_object or "None",
            scene_objects=", ".join(self._scene_objects) if self._scene_objects else "empty scene",
            transcript=transcript,
        )

        try:
            gemini = _get_gemini_tool()
            result = gemini.generate(prompt, lite=True)
        except Exception as e:
            bus.emit("voice_inference_error", {
                "error": f"Gemini parse failed: {e}",
                "transcript": transcript,
            })
            return []

        # Extract the operations list from the Gemini response
        ops = self._extract_ops_from_gemini(result, transcript)

        # Emit events for Gemini-produced ops
        for op in ops:
            bus.emit("voice_operation", {
                "operation": op["operation"],
                "target": op.get("target"),
                "parameters": op.get("parameters", {}),
                "source": "gemini",
                "transcript": transcript,
            })

        return ops

    @staticmethod
    def _extract_ops_from_gemini(result: dict | str | Any, transcript: str) -> list[dict]:
        """Extract a list of operation dicts from a Gemini response.

        The generate() call may return a dict with a 'parts' key (scene graph)
        or a raw JSON string/list. We handle both formats.
        """
        import json as _json

        raw = result

        # If result is a dict with a 'text' or 'parts' key, extract text content
        if isinstance(raw, dict):
            if "text" in raw:
                raw = raw["text"]
            elif "parts" in raw:
                # Scene graph response — wrap each part as a create op
                parts = raw["parts"]
                ops = []
                for part in parts:
                    shape = part.get("shape", "cube")
                    op_name = f"create_{shape}" if not shape.startswith("create_") else shape
                    ops.append({
                        "operation": op_name,
                        "target": part.get("name"),
                        "parameters": {
                            k: v for k, v in part.items()
                            if k not in ("name", "shape")
                        },
                    })
                return ops

        # Try to parse as JSON string
        if isinstance(raw, str):
            # Strip markdown code fences if present
            cleaned = raw.strip()
            if cleaned.startswith("```"):
                lines = cleaned.split("\n")
                # Remove first and last lines (fences)
                lines = [l for l in lines if not l.strip().startswith("```")]
                cleaned = "\n".join(lines)

            try:
                parsed = _json.loads(cleaned)
            except _json.JSONDecodeError:
                return []

            if isinstance(parsed, list):
                # Validate each entry has required keys
                valid = []
                for entry in parsed:
                    if isinstance(entry, dict) and "operation" in entry:
                        valid.append({
                            "operation": entry["operation"],
                            "target": entry.get("target"),
                            "parameters": entry.get("parameters", {}),
                        })
                return valid
            elif isinstance(parsed, dict) and "operation" in parsed:
                return [{
                    "operation": parsed["operation"],
                    "target": parsed.get("target"),
                    "parameters": parsed.get("parameters", {}),
                }]

        # If result is already a list (unlikely but defensive)
        if isinstance(raw, list):
            return [
                {
                    "operation": e["operation"],
                    "target": e.get("target"),
                    "parameters": e.get("parameters", {}),
                }
                for e in raw
                if isinstance(e, dict) and "operation" in e
            ]

        return []

    # -- Main entry point ----------------------------------------------------

    def process_continuous(self, transcript: str, is_final: bool) -> list[dict]:
        """Main entry point for streaming transcript processing.

        Routes to interim or final processing and manages dedup state.

        Args:
            transcript: Current transcript text (grows incrementally for
                interim, complete sentence for final).
            is_final: True when the speech recognizer has finalized this
                utterance.

        Returns:
            List of new operation dicts to execute.
        """
        if not transcript or not transcript.strip():
            return []

        if is_final:
            ops = self.process_final(transcript)
            # Reset dedup state after a final transcript so the next
            # utterance starts fresh.
            self.reset()
            return ops
        else:
            return self.process_interim(transcript)


# ---------------------------------------------------------------------------
# Module-level convenience
# ---------------------------------------------------------------------------

# Singleton engine instance for simple usage
_engine: VoiceInferenceEngine | None = None


def get_engine() -> VoiceInferenceEngine:
    """Get or create the singleton VoiceInferenceEngine."""
    global _engine
    if _engine is None:
        _engine = VoiceInferenceEngine()
    return _engine


def process(transcript: str, is_final: bool = False) -> list[dict]:
    """Module-level convenience: process a transcript through the singleton engine."""
    return get_engine().process_continuous(transcript, is_final)
