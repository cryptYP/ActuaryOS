"""History tool — scene graph version history with undo/redo. Critical for live loop recovery."""

import copy
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class SceneHistory:
    """Maintains a stack of scene graph snapshots for undo/redo."""

    def __init__(self, max_history: int = 50):
        self._undo_stack: list[dict] = []
        self._redo_stack: list[dict] = []
        self._max = max_history

    def push(self, scene_graph: dict, label: str = "") -> None:
        """Save a snapshot of the current scene graph."""
        snapshot = {
            "scene": copy.deepcopy(scene_graph),
            "label": label,
        }
        self._undo_stack.append(snapshot)
        if len(self._undo_stack) > self._max:
            self._undo_stack.pop(0)
        self._redo_stack.clear()

    def undo(self) -> dict | None:
        """Pop the last snapshot and return it. Returns None if nothing to undo."""
        if len(self._undo_stack) < 2:
            return None
        current = self._undo_stack.pop()
        self._redo_stack.append(current)
        return copy.deepcopy(self._undo_stack[-1]["scene"])

    def redo(self) -> dict | None:
        """Re-apply the last undone snapshot. Returns None if nothing to redo."""
        if not self._redo_stack:
            return None
        snapshot = self._redo_stack.pop()
        self._undo_stack.append(snapshot)
        return copy.deepcopy(snapshot["scene"])

    def peek(self) -> dict | None:
        """Get the current snapshot without modifying stacks."""
        if self._undo_stack:
            return copy.deepcopy(self._undo_stack[-1]["scene"])
        return None

    @property
    def undo_count(self) -> int:
        return max(0, len(self._undo_stack) - 1)

    @property
    def redo_count(self) -> int:
        return len(self._redo_stack)

    @property
    def labels(self) -> list[str]:
        """Return labels of all snapshots in undo stack."""
        return [s["label"] for s in self._undo_stack]

    def clear(self) -> None:
        self._undo_stack.clear()
        self._redo_stack.clear()


# Global instance
history = SceneHistory()
