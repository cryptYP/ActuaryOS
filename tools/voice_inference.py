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
    color = match.group("color")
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
        op = "create_cube"
    if color:
        return _op(op, color=color.strip().lower())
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


def _make_select(match: re.Match, ctx: dict) -> dict:
    name = match.group("name").strip()
    return _op("select", target=name)


def _make_deselect(_match: re.Match, ctx: dict) -> dict:
    return _op("deselect_all")


def _make_select_all(_match: re.Match, ctx: dict) -> dict:
    return _op("select_all")


def _make_hide(match: re.Match, ctx: dict) -> dict:
    return _op("hide", target=ctx.get("selected_object"))


def _make_show(match: re.Match, ctx: dict) -> dict:
    return _op("show", target=ctx.get("selected_object"))


def _make_show_all(_match: re.Match, ctx: dict) -> dict:
    return _op("show_all")


def _make_rename(match: re.Match, ctx: dict) -> dict:
    new_name = match.group("name").strip()
    return _op("rename", target=ctx.get("selected_object"), name=new_name)


def _make_focus(_match: re.Match, ctx: dict) -> dict:
    return _op("focus_camera", target=ctx.get("selected_object"))


def _make_wireframe(_match: re.Match, ctx: dict) -> dict:
    return _op("toggle_wireframe")


def _make_studio_light(_match: re.Match, ctx: dict) -> dict:
    return _op("apply_studio_lighting")


def _make_material(match: re.Match, ctx: dict) -> dict:
    mat = match.group("mat").strip().lower().replace(" ", "_")
    return _op("set_material", target=ctx.get("selected_object"), material=mat)


def _make_metallic(_match: re.Match, ctx: dict) -> dict:
    return _op("set_material", target=ctx.get("selected_object"),
               metallic=1.0, roughness=0.2)


def _make_matte(_match: re.Match, ctx: dict) -> dict:
    return _op("set_material", target=ctx.get("selected_object"),
               metallic=0.0, roughness=0.9)


def _make_glossy(_match: re.Match, ctx: dict) -> dict:
    return _op("set_material", target=ctx.get("selected_object"),
               metallic=0.0, roughness=0.05)


def _make_transparent(_match: re.Match, ctx: dict) -> dict:
    return _op("set_material", target=ctx.get("selected_object"),
               metallic=0.0, roughness=0.1, color=[1.0, 1.0, 1.0, 0.3])


def _make_hollow(match: re.Match, ctx: dict) -> dict:
    return _op("hollow", target=ctx.get("selected_object"), thickness=0.1)


def _make_boolean_subtract(match: re.Match, ctx: dict) -> dict:
    other = match.group("other").strip()
    return _op("boolean_subtract", target=ctx.get("selected_object"), other=other)


def _make_boolean_union(match: re.Match, ctx: dict) -> dict:
    other = match.group("other").strip()
    return _op("boolean_union", target=ctx.get("selected_object"), other=other)


def _make_array(match: re.Match, ctx: dict) -> dict:
    try:
        count = int(match.group("count"))
    except (IndexError, ValueError):
        count = 3
    return _op("duplicate_array", target=ctx.get("selected_object"), count=count)


def _make_inset(_match: re.Match, ctx: dict) -> dict:
    return _op("inset", target=ctx.get("selected_object"), thickness=0.1)


def _make_taper(_match: re.Match, ctx: dict) -> dict:
    return _op("taper", target=ctx.get("selected_object"), factor=0.5)


def _make_reset_transform(_match: re.Match, ctx: dict) -> dict:
    return _op("reset_transform", target=ctx.get("selected_object"))


def _make_snap_to_ground(_match: re.Match, ctx: dict) -> dict:
    return _op("snap_to_ground", target=ctx.get("selected_object"))


def _make_center_origin(_match: re.Match, ctx: dict) -> dict:
    return _op("center_origin", target=ctx.get("selected_object"))


def _make_move_to_center(_match: re.Match, ctx: dict) -> dict:
    return _op("move", target=ctx.get("selected_object"),
               delta=[0, 0, 0], absolute=True)


def _make_rotate_angle(match: re.Match, ctx: dict) -> dict:
    angle = int(match.group("angle"))
    axis = match.group("axis").strip().lower() if match.groupdict().get("axis") else "z"
    angles = [0, 0, 0]
    axis_idx = {"x": 0, "y": 1, "z": 2}.get(axis, 2)
    angles[axis_idx] = angle
    return _op("rotate", target=ctx.get("selected_object"), angles=angles)


def _make_move_amount(match: re.Match, ctx: dict) -> dict:
    try:
        amount = float(match.group("amount"))
    except (IndexError, ValueError):
        amount = 1.0
    direction = match.group("dir").strip().lower()
    vec = _DIRECTION_VECTORS.get(direction, [0.0, 0.0, 1.0])
    delta = [v * amount for v in vec]
    return _op("move", target=ctx.get("selected_object"), delta=delta)


def _make_scale_amount(match: re.Match, ctx: dict) -> dict:
    try:
        factor = float(match.group("factor"))
    except (IndexError, ValueError):
        factor = 2.0
    return _op("scale", target=ctx.get("selected_object"), factor=factor)


# Compiled pattern table — order matters (first match wins).
_VOICE_PATTERNS: list[tuple[re.Pattern, Any]] = [
    # Primitives (with optional color adjective like "add a red cube")
    (re.compile(
        r"\b(?:add|create|make|place|spawn|insert|put)\s+(?:a\s+)?(?:(?P<color>"
        + _COLOR_NAMES +
        r")\s+)?(?P<shape>"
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

    # Delete everything (must come before single delete)
    (re.compile(
        r"\b(?:delete|remove|erase)\s+(?:everything|all|all\s+objects)\b",
        re.IGNORECASE,
    ), _make_clear),

    # Delete / remove single object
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

    # Clear scene — many natural phrasings
    (re.compile(r"\b(?:clear|clean|wipe|reset|empty|nuke)\s+(?:the\s+)?(?:everything|scene|all|canvas|workspace|screen|viewport|board)\b", re.IGNORECASE), _make_clear),
    (re.compile(r"\bstart\s+(?:over|fresh|from\s+scratch|again)\b", re.IGNORECASE), _make_clear),

    # Select (specific patterns before general)
    (re.compile(r"\bdeselect\s+(?:everything|all)\b", re.IGNORECASE), _make_deselect),
    (re.compile(r"\bselect\s+all\b", re.IGNORECASE), _make_select_all),
    (re.compile(r"\bselect\s+(?:the\s+)?(?P<name>\w+)\b", re.IGNORECASE), _make_select),

    # Hide / show (show_all must come before show)
    (re.compile(r"\bhide\s+(?:it|that|this|the\s+\w+)?\b", re.IGNORECASE), _make_hide),
    (re.compile(r"\b(?:show|unhide|reveal)\s+(?:everything|all)\b", re.IGNORECASE), _make_show_all),
    (re.compile(r"\b(?:show|unhide|reveal)\s+(?:it|that|this|the\s+\w+)?\b", re.IGNORECASE), _make_show),

    # Rename
    (re.compile(r"\brename\s+(?:it\s+|that\s+|this\s+)?(?:to\s+)?(?P<name>\w+)\b", re.IGNORECASE), _make_rename),

    # Camera / viewport
    (re.compile(r"\b(?:focus|zoom\s+to|frame|look\s+at)\s+(?:it|that|this|the\s+\w+|selected)?\b", re.IGNORECASE), _make_focus),
    (re.compile(r"\btoggle\s+wireframe\b", re.IGNORECASE), _make_wireframe),
    (re.compile(r"\b(?:show|switch\s+to)\s+wireframe\b", re.IGNORECASE), _make_wireframe),

    # Lighting
    (re.compile(r"\b(?:add|apply|set\s+up|turn\s+on)\s+(?:studio\s+)?light(?:s|ing)?\b", re.IGNORECASE), _make_studio_light),

    # Materials by name
    (re.compile(r"\b(?:apply|use|set)\s+(?:a\s+)?(?P<mat>brushed\s+aluminum|matte\s+black|glossy\s+white|wood\s+oak|concrete|glass|rubber|copper|marble|steel|chrome|plastic)\s*(?:material)?\b", re.IGNORECASE), _make_material),
    (re.compile(r"\bmake\s+(?:it\s+|that\s+)?metallic\b", re.IGNORECASE), _make_metallic),
    (re.compile(r"\bmake\s+(?:it\s+|that\s+)?matte\b", re.IGNORECASE), _make_matte),
    (re.compile(r"\bmake\s+(?:it\s+|that\s+)?(?:glossy|shiny)\b", re.IGNORECASE), _make_glossy),
    (re.compile(r"\bmake\s+(?:it\s+|that\s+)?(?:transparent|see\s+through|glass(?:y)?)\b", re.IGNORECASE), _make_transparent),

    # Mesh ops with natural language
    (re.compile(r"\b(?:make\s+(?:it\s+)?hollow|hollow\s+(?:it|that|this)\s*(?:out)?)\b", re.IGNORECASE), _make_hollow),
    (re.compile(r"\bsubtract\s+(?:the\s+)?(?P<other>\w+)\b", re.IGNORECASE), _make_boolean_subtract),
    (re.compile(r"\b(?:combine|merge|union)\s+(?:with\s+)?(?:the\s+)?(?P<other>\w+)\b", re.IGNORECASE), _make_boolean_union),
    (re.compile(r"\b(?:array|repeat|copy)\s+(?:it\s+)?(?P<count>\d+)\s+times\b", re.IGNORECASE), _make_array),
    (re.compile(r"\binset\s*(?:it|that|this|faces?)?\b", re.IGNORECASE), _make_inset),
    (re.compile(r"\btaper\s*(?:it|that|this)?\b", re.IGNORECASE), _make_taper),

    # Transform helpers
    (re.compile(r"\breset\s+(?:the\s+)?(?:transform|position|rotation|scale)\b", re.IGNORECASE), _make_reset_transform),
    (re.compile(r"\bsnap\s+(?:it\s+)?(?:to\s+)?(?:the\s+)?(?:ground|floor)\b", re.IGNORECASE), _make_snap_to_ground),
    (re.compile(r"\bcenter\s+(?:the\s+)?origin\b", re.IGNORECASE), _make_center_origin),
    (re.compile(r"\b(?:move|put|place)\s+(?:it\s+)?(?:at|to|in)\s+(?:the\s+)?(?:center|origin|middle)\b", re.IGNORECASE), _make_move_to_center),

    # Rotate with specific angle
    (re.compile(r"\brotate\s+(?:it\s+)?(?P<angle>\d+)\s*(?:degrees?)?\s*(?:on\s+)?(?:the\s+)?(?P<axis>[xyz])?\b", re.IGNORECASE), _make_rotate_angle),

    # Move with amount
    (re.compile(r"\b(?:move|push|shift)\s+(?:it\s+)?(?P<amount>\d+(?:\.\d+)?)\s*(?:meters?\s+)?(?P<dir>up|down|left|right|forward|forwards|back|backward|backwards)\b", re.IGNORECASE), _make_move_amount),

    # Scale with factor
    (re.compile(r"\bscale\s+(?:it\s+)?(?:by\s+)?(?:a\s+factor\s+of\s+)?(?P<factor>\d+(?:\.\d+)?)\b", re.IGNORECASE), _make_scale_amount),
]


# ---------------------------------------------------------------------------
# Gemini fallback prompt
# ---------------------------------------------------------------------------

_GEMINI_PARSE_PROMPT = """You are a voice-to-3D command parser. The user spoke the following command
while designing a 3D scene in Blender. Parse it into a list of operations.

Available operations:
  Primitives: create_cube, create_sphere, create_cylinder, create_torus, create_plane
  Transforms: move (delta=[x,y,z] or absolute=true), rotate (angles=[rx,ry,rz] in degrees),
    scale (factor=float), mirror (axis="x"|"y"|"z"), duplicate, duplicate_array (count=int)
  Mesh: extrude (amount=float), inset (thickness=float), bevel (width=float, segments=int),
    taper (factor=float), smooth, subdivide (levels=int)
  Booleans: boolean_union (other="name"), boolean_subtract (other="name"), hollow (thickness=float)
  Materials: set_material (material="name" or metallic/roughness floats), set_color (color="name"),
    set_finish, set_colorway, apply_studio_lighting
  Selection: select (target="name"), deselect_all, select_all
  Visibility: hide (target="name"), show (target="name"), show_all
  Scene: clear_scene, delete, rename (name="new_name"),
    reset_transform, snap_to_ground, center_origin
  Camera: focus_camera (target="name"), toggle_wireframe
  History: undo, redo
  AI: semantic_edit (instruction="description of desired change")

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
                    _NO_TARGET_OPS = {
                        "create_cube", "create_sphere", "create_cylinder",
                        "create_torus", "create_plane", "clear_scene",
                        "undo", "redo", "apply_studio_lighting",
                        "deselect_all", "select_all", "show_all",
                        "toggle_wireframe", "focus_camera",
                    }
                    if op.get("target") is None and op["operation"] not in _NO_TARGET_OPS:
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
