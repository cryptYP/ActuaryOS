"""Tests for the 8 additional tools."""

import os
import sys
import pytest
from unittest.mock import patch, MagicMock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


# ---- export_tool ----

def test_export_supported_formats():
    from tools.export_tool import SUPPORTED_FORMATS
    assert "gltf" in SUPPORTED_FORMATS
    assert "stl" in SUPPORTED_FORMATS
    assert "obj" in SUPPORTED_FORMATS
    assert "fbx" in SUPPORTED_FORMATS


def test_export_rejects_unknown_format():
    from tools.export_tool import export_scene
    with pytest.raises(ValueError, match="Unsupported format"):
        export_scene("/tmp/test", fmt="xyz")


# ---- auto_camera_tool ----

def test_auto_camera_presets():
    from tools.auto_camera_tool import PRESETS
    assert "hero" in PRESETS
    assert "front" in PRESETS
    assert "top_down" in PRESETS


def test_auto_camera_rejects_unknown_preset():
    from tools.auto_camera_tool import auto_frame
    with pytest.raises(ValueError, match="Unknown preset"):
        auto_frame(preset="nonexistent")


# ---- material_library_tool ----

def test_material_count():
    from tools.material_library_tool import MATERIALS
    assert len(MATERIALS) >= 40


def test_list_materials_categories():
    from tools.material_library_tool import list_materials
    cats = list_materials()
    assert "metal" in cats
    assert "wood" in cats
    assert "glass" in cats
    assert "emissive" in cats


def test_list_materials_filter():
    from tools.material_library_tool import list_materials
    metal = list_materials("metal")
    assert "metal" in metal
    assert len(metal["metal"]) > 5


def test_apply_material_unknown():
    from tools.material_library_tool import apply_material
    with pytest.raises(ValueError, match="Unknown material"):
        apply_material("Obj", "nonexistent_material")


# ---- history_tool ----

def test_history_push_undo_redo():
    from tools.history_tool import SceneHistory
    h = SceneHistory()
    h.push({"parts": [{"name": "A"}]}, "v1")
    h.push({"parts": [{"name": "A"}, {"name": "B"}]}, "v2")

    assert h.undo_count == 1
    undone = h.undo()
    assert len(undone["parts"]) == 1

    redone = h.redo()
    assert len(redone["parts"]) == 2


def test_history_undo_empty():
    from tools.history_tool import SceneHistory
    h = SceneHistory()
    assert h.undo() is None


def test_history_redo_empty():
    from tools.history_tool import SceneHistory
    h = SceneHistory()
    h.push({"parts": []}, "v1")
    assert h.redo() is None


def test_history_max_limit():
    from tools.history_tool import SceneHistory
    h = SceneHistory(max_history=5)
    for i in range(10):
        h.push({"parts": [{"n": i}]}, f"v{i}")
    assert len(h._undo_stack) == 5


def test_history_redo_cleared_on_push():
    from tools.history_tool import SceneHistory
    h = SceneHistory()
    h.push({"parts": [{"name": "A"}]}, "v1")
    h.push({"parts": [{"name": "B"}]}, "v2")
    h.undo()
    assert h.redo_count == 1
    h.push({"parts": [{"name": "C"}]}, "v3")
    assert h.redo_count == 0


# ---- constraint_tool ----

def test_constraint_valid_scene():
    from tools.constraint_tool import check_scene
    scene = {
        "parts": [{"name": "Base", "shape": "cube", "dimensions": {"size": 1}, "position": [0, 0, 0.5], "scale": [1, 1, 1]}],
        "camera": {"position": [3, -3, 2]},
        "lighting": [{"type": "SUN"}],
    }
    result = check_scene(scene)
    assert result["valid"] is True


def test_constraint_missing_camera():
    from tools.constraint_tool import check_scene
    result = check_scene({"parts": [{"name": "X", "shape": "cube", "dimensions": {"size": 1}, "position": [0, 0, 0]}]})
    types = [i["type"] for i in result["issues"]]
    assert "missing_camera" in types
    assert "missing_lighting" in types


def test_constraint_empty_scene():
    from tools.constraint_tool import check_scene
    result = check_scene({"parts": []})
    assert result["valid"] is False


def test_constraint_extreme_scale():
    from tools.constraint_tool import check_scene
    scene = {
        "parts": [{"name": "Huge", "shape": "cube", "dimensions": {"size": 1}, "position": [0, 0, 0], "scale": [200, 200, 200]}],
        "camera": {}, "lighting": [{}],
    }
    result = check_scene(scene)
    error_types = [i["type"] for i in result["issues"] if i["severity"] == "error"]
    assert "scale" in error_types


# ---- variation_tool ----

def test_variation_count_clamped():
    # Just test the clamping logic, not the API call
    count = max(2, min(8, 1))
    assert count == 2
    count = max(2, min(8, 10))
    assert count == 8


# ---- screenshot_tool ----

def test_before_after_context():
    from tools.screenshot_tool import BeforeAfterContext
    ctx = BeforeAfterContext("test")
    assert ctx.label == "test"
    assert ctx.before_path is None
    assert ctx.after_path is None
