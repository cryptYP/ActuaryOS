"""Gesture recognition engine -- converts MediaPipe hand landmarks into Blender operations.

Receives 21-point hand landmark data from the browser (via MediaPipe Hands),
classifies hand poses into discrete gestures, and maps those gestures to
executable operation dicts compatible with intent_adapter.execute_operation().

Key design:
- Pure geometric classification on normalized 0-1 landmark coordinates.
- Cooldown logic prevents the same gesture from firing repeatedly.
- Two-handed support via handedness parameter.
- Movement tracking across frames for continuous gestures (fist drag, pinch zoom).
- Event bus integration broadcasts every executed gesture operation.
"""

import math
import os
import sys
import time
from typing import Any

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from event_bus import bus

# Lazy import
_intent_adapter = None


def _get_intent_adapter():
    global _intent_adapter
    if _intent_adapter is None:
        import tools.intent_adapter as _ia
        _intent_adapter = _ia
    return _intent_adapter


# ---------------------------------------------------------------------------
# Landmark indices (MediaPipe Hands convention)
# ---------------------------------------------------------------------------

WRIST = 0
THUMB_CMC = 1
THUMB_MCP = 2
THUMB_IP = 3
THUMB_TIP = 4
INDEX_MCP = 5
INDEX_PIP = 6
INDEX_DIP = 7
INDEX_TIP = 8
MIDDLE_MCP = 9
MIDDLE_PIP = 10
MIDDLE_DIP = 11
MIDDLE_TIP = 12
RING_MCP = 13
RING_PIP = 14
RING_DIP = 15
RING_TIP = 16
PINKY_MCP = 17
PINKY_PIP = 18
PINKY_DIP = 19
PINKY_TIP = 20


# ---------------------------------------------------------------------------
# Operation builder (mirrors voice_inference._op)
# ---------------------------------------------------------------------------

def _op(operation: str, target: str | None = None, **params) -> dict:
    """Shorthand to build an operation dict."""
    return {"operation": operation, "target": target, "parameters": params}


# ---------------------------------------------------------------------------
# Geometry helpers
# ---------------------------------------------------------------------------

def _dist(a: dict, b: dict) -> float:
    """Euclidean distance between two landmark points."""
    return math.sqrt(
        (a["x"] - b["x"]) ** 2
        + (a["y"] - b["y"]) ** 2
        + (a["z"] - b["z"]) ** 2
    )


def _dist_2d(a: dict, b: dict) -> float:
    """2D (x, y) distance between two landmark points."""
    return math.sqrt((a["x"] - b["x"]) ** 2 + (a["y"] - b["y"]) ** 2)


def _finger_extended(landmarks: list[dict], tip: int, mcp: int) -> bool:
    """Check if a finger is extended (tip above MCP in screen-space, y increases downward)."""
    return landmarks[tip]["y"] < landmarks[mcp]["y"]


def _thumb_extended(landmarks: list[dict], handedness: str) -> bool:
    """Check if thumb is extended based on handedness.

    For a right hand, extended thumb tip is to the left of the IP joint (smaller x).
    For a left hand, it is to the right (larger x).
    """
    tip_x = landmarks[THUMB_TIP]["x"]
    ip_x = landmarks[THUMB_IP]["x"]
    if handedness == "Right":
        return tip_x < ip_x
    else:
        return tip_x > ip_x


def _finger_spread(landmarks: list[dict], tip_a: int, tip_b: int) -> float:
    """Distance between two fingertips (used to detect spread gesture)."""
    return _dist_2d(landmarks[tip_a], landmarks[tip_b])


def _hand_center(landmarks: list[dict]) -> dict:
    """Compute the centroid of the palm (average of wrist + all MCP joints)."""
    keys = [WRIST, INDEX_MCP, MIDDLE_MCP, RING_MCP, PINKY_MCP]
    cx = sum(landmarks[k]["x"] for k in keys) / len(keys)
    cy = sum(landmarks[k]["y"] for k in keys) / len(keys)
    cz = sum(landmarks[k]["z"] for k in keys) / len(keys)
    return {"x": cx, "y": cy, "z": cz}


# ---------------------------------------------------------------------------
# Gesture Engine
# ---------------------------------------------------------------------------


class GestureEngine:
    """Classifies MediaPipe hand landmarks into gestures and maps them to 3D operations.

    Usage::

        engine = GestureEngine()
        engine.set_context(selected_object="Cube", scene_objects=["Cube", "Sphere"])
        ops = engine.process_landmarks(landmarks_list, handedness="Right")
        # ops is a list of operation dicts ready for intent_adapter.execute_operation()
    """

    def __init__(self):
        self._last_gesture: str | None = None
        self._gesture_cooldown: float = 0.5  # seconds between same gesture
        self._last_gesture_time: float = 0
        self._selected_object: str | None = None
        self._scene_objects: list[str] = []

        # Frame-to-frame tracking for continuous gestures
        self._prev_hand_center: dict | None = None
        self._prev_pinch_dist: float | None = None

        # Pinch distance thresholds
        self._pinch_threshold: float = 0.06  # thumb-index distance to count as pinch
        self._spread_threshold: float = 0.25  # min avg fingertip spread for "spread"

    def set_context(self, selected_object: str | None, scene_objects: list[str] | None) -> None:
        """Update scene context for target resolution."""
        self._selected_object = selected_object
        self._scene_objects = list(scene_objects) if scene_objects else []

    def reset(self) -> None:
        """Reset all tracking state."""
        self._last_gesture = None
        self._last_gesture_time = 0
        self._prev_hand_center = None
        self._prev_pinch_dist = None

    # -- Main entry point ----------------------------------------------------

    def process_landmarks(self, landmarks: list[dict], handedness: str = "Right") -> list[dict]:
        """Process MediaPipe hand landmarks and return operations.

        Args:
            landmarks: List of 21 ``{x, y, z}`` dicts (MediaPipe hand landmarks,
                       normalized 0-1 in screen space).
            handedness: ``"Left"`` or ``"Right"``.

        Returns:
            List of operation dicts (may be empty if no gesture detected or
            cooldown is active).
        """
        if not landmarks or len(landmarks) < 21:
            return []

        gesture = self._classify_gesture(landmarks, handedness)
        if gesture is None:
            # Update tracking even when no gesture fires
            self._prev_hand_center = _hand_center(landmarks)
            self._prev_pinch_dist = _dist(landmarks[THUMB_TIP], landmarks[INDEX_TIP])
            return []

        now = time.time()

        # Cooldown: skip if the same gesture fired recently
        if gesture == self._last_gesture and (now - self._last_gesture_time) < self._gesture_cooldown:
            # Still update tracking for continuous gestures
            self._prev_hand_center = _hand_center(landmarks)
            self._prev_pinch_dist = _dist(landmarks[THUMB_TIP], landmarks[INDEX_TIP])
            return []

        # Map gesture to operations
        ops = self._gesture_to_operations(gesture, landmarks, handedness)

        if ops:
            self._last_gesture = gesture
            self._last_gesture_time = now

            # Emit events
            for op in ops:
                bus.emit("gesture_operation", {
                    "gesture": gesture,
                    "operation": op["operation"],
                    "target": op.get("target"),
                    "parameters": op.get("parameters", {}),
                    "handedness": handedness,
                    "source": "gesture",
                })

        # Update tracking state
        self._prev_hand_center = _hand_center(landmarks)
        self._prev_pinch_dist = _dist(landmarks[THUMB_TIP], landmarks[INDEX_TIP])

        return ops

    # -- Gesture classification ----------------------------------------------

    def _classify_gesture(self, landmarks: list[dict], handedness: str = "Right") -> str | None:
        """Classify hand pose into a gesture name.

        Uses geometric analysis of finger positions relative to MCP joints
        and inter-finger distances.

        Returns:
            Gesture name string, or None if no recognizable gesture.
        """
        # Finger extension states
        thumb_ext = _thumb_extended(landmarks, handedness)
        index_ext = _finger_extended(landmarks, INDEX_TIP, INDEX_MCP)
        middle_ext = _finger_extended(landmarks, MIDDLE_TIP, MIDDLE_MCP)
        ring_ext = _finger_extended(landmarks, RING_TIP, RING_MCP)
        pinky_ext = _finger_extended(landmarks, PINKY_TIP, PINKY_MCP)

        # Thumb-index pinch distance
        pinch_dist = _dist(landmarks[THUMB_TIP], landmarks[INDEX_TIP])

        all_extended = index_ext and middle_ext and ring_ext and pinky_ext
        all_closed = not index_ext and not middle_ext and not ring_ext and not pinky_ext

        # --- Thumbs up: only thumb extended, all fingers closed ---
        if thumb_ext and all_closed:
            # Verify thumb is pointing upward (tip y < CMC y significantly)
            if landmarks[THUMB_TIP]["y"] < landmarks[THUMB_CMC]["y"]:
                return "thumbs_up"

        # --- Thumbs down: only thumb extended downward, all fingers closed ---
        if not thumb_ext and all_closed:
            # Thumb tip below wrist = thumbs down
            if landmarks[THUMB_TIP]["y"] > landmarks[WRIST]["y"]:
                return "thumbs_down"

        # --- Pinch: thumb and index close together ---
        if pinch_dist < self._pinch_threshold and not middle_ext and not ring_ext and not pinky_ext:
            # Check if pinch is getting closer compared to last frame (scale down)
            if self._prev_pinch_dist is not None and pinch_dist < self._prev_pinch_dist - 0.01:
                return "pinch_close"
            return "pinch"

        # --- Point: only index finger extended ---
        if index_ext and not middle_ext and not ring_ext and not pinky_ext:
            return "point"

        # --- Peace: index + middle extended, others closed ---
        if index_ext and middle_ext and not ring_ext and not pinky_ext:
            return "peace"

        # --- Fist: all fingers closed (including thumb) ---
        if all_closed and not thumb_ext:
            return "fist"

        # --- Spread: all fingers extended AND wide apart ---
        if thumb_ext and all_extended:
            # Measure average spread between adjacent fingertips
            spreads = [
                _finger_spread(landmarks, INDEX_TIP, MIDDLE_TIP),
                _finger_spread(landmarks, MIDDLE_TIP, RING_TIP),
                _finger_spread(landmarks, RING_TIP, PINKY_TIP),
            ]
            avg_spread = sum(spreads) / len(spreads)
            if avg_spread > self._spread_threshold:
                return "spread"
            # Otherwise it is an open hand (fingers together)
            return "open_hand"

        # --- Open hand: all fingers extended (thumb may or may not be) ---
        if all_extended:
            return "open_hand"

        return None

    # -- Gesture to operation mapping ----------------------------------------

    def _gesture_to_operations(self, gesture: str, landmarks: list[dict], handedness: str) -> list[dict]:
        """Map a classified gesture to one or more operation dicts.

        Args:
            gesture: The gesture name from ``_classify_gesture``.
            landmarks: The 21 landmark points.
            handedness: ``"Left"`` or ``"Right"``.

        Returns:
            List of operation dicts.
        """
        target = self._selected_object

        # --- open_hand -> create_cube at hand position ---
        if gesture == "open_hand":
            center = _hand_center(landmarks)
            # Map normalized 0-1 screen coords to Blender world coords
            # x: 0-1 -> -5 to 5,  y (screen) -> z (blender height): 0-1 -> 0 to 5
            bx = (center["x"] - 0.5) * 10.0
            bz = (1.0 - center["y"]) * 5.0  # flip y for screen->world
            by = 0.0
            return [_op("create_cube", position=[bx, by, bz])]

        # --- fist -> move (delta based on hand movement from last frame) ---
        if gesture == "fist":
            if self._prev_hand_center is not None:
                center = _hand_center(landmarks)
                dx = (center["x"] - self._prev_hand_center["x"]) * 10.0
                dy = 0.0
                dz = -(center["y"] - self._prev_hand_center["y"]) * 5.0  # flip y
                # Only move if there is meaningful displacement
                if abs(dx) > 0.01 or abs(dz) > 0.01:
                    return [_op("move", target=target, delta=[dx, dy, dz])]
            return []

        # --- pinch -> scale (factor based on thumb-index distance) ---
        if gesture == "pinch":
            pinch_dist = _dist(landmarks[THUMB_TIP], landmarks[INDEX_TIP])
            # Map pinch distance to a scale factor around 1.0
            # Small pinch (~0.02) -> factor ~0.8, larger (~0.06) -> factor ~1.2
            factor = 0.8 + (pinch_dist / self._pinch_threshold) * 0.4
            factor = max(0.5, min(2.0, factor))  # clamp
            return [_op("scale", target=target, factor=round(factor, 3))]

        # --- pinch_close -> scale down ---
        if gesture == "pinch_close":
            return [_op("scale", target=target, factor=0.8)]

        # --- spread -> scale up ---
        if gesture == "spread":
            return [_op("scale", target=target, factor=1.5)]

        # --- point -> select nearest object ---
        if gesture == "point":
            if not self._scene_objects:
                return []
            # Use index fingertip position to select nearest object
            # For simplicity, cycle through objects or pick first if no position info
            tip = landmarks[INDEX_TIP]
            # Map to world space for proximity (simplified: just pick first or cycle)
            # In a real setup, we would raycast. Here we select the next object.
            if self._selected_object and self._selected_object in self._scene_objects:
                idx = self._scene_objects.index(self._selected_object)
                next_idx = (idx + 1) % len(self._scene_objects)
            else:
                next_idx = 0
            new_target = self._scene_objects[next_idx]
            self._selected_object = new_target
            return [_op("select", target=new_target)]

        # --- peace -> duplicate selected ---
        if gesture == "peace":
            if target:
                return [_op("duplicate", target=target)]
            return []

        # --- thumbs_up -> apply studio lighting ---
        if gesture == "thumbs_up":
            return [_op("apply_studio_lighting")]

        # --- thumbs_down -> undo ---
        if gesture == "thumbs_down":
            return [_op("undo")]

        return []


# ---------------------------------------------------------------------------
# Module-level convenience
# ---------------------------------------------------------------------------

_engine: GestureEngine | None = None


def get_engine() -> GestureEngine:
    """Get or create the singleton GestureEngine."""
    global _engine
    if _engine is None:
        _engine = GestureEngine()
    return _engine


def process_landmarks(landmarks: list[dict], handedness: str = "Right") -> list[dict]:
    """Module-level convenience: process landmarks through the singleton engine."""
    return get_engine().process_landmarks(landmarks, handedness)
