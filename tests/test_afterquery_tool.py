"""Tests for afterquery_tool."""

import os
import sys
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


SAMPLE_SCENE = {
    "name": "Desk Lamp",
    "description": "A minimalist desk lamp",
    "parts": [
        {"name": "base", "shape": "cylinder", "metallic": 0.9, "roughness": 0.2},
        {"name": "arm", "shape": "cylinder", "metallic": 0.1, "roughness": 0.4},
        {"name": "shade", "shape": "cone", "metallic": 0.0, "roughness": 0.5},
    ],
    "camera": {"position": [3, -3, 2]},
    "lighting": [{"type": "SUN"}],
}


@pytest.fixture(autouse=True)
def clean_db():
    from tools.afterquery_tool import clear_db
    clear_db()
    yield
    clear_db()


def test_register_and_get():
    from tools.afterquery_tool import register_design, get_design
    design_id = register_design(SAMPLE_SCENE, prompt="minimalist desk lamp")
    assert design_id == "design_0000"

    result = get_design(design_id)
    assert result is not None
    assert result["name"] == "Desk Lamp"
    assert result["parts_count"] == 3
    assert result["prompt"] == "minimalist desk lamp"


def test_query_no_filters():
    from tools.afterquery_tool import register_design, query
    register_design(SAMPLE_SCENE)
    results = query()
    assert len(results) == 1
    assert "scene" not in results[0]  # Full scene stripped from query results


def test_query_with_filter():
    from tools.afterquery_tool import register_design, query

    register_design(SAMPLE_SCENE)
    register_design({
        "name": "Chair",
        "parts": [{"name": "seat", "shape": "cube", "metallic": 0.0, "roughness": 0.6}],
    })

    results = query(filters={"name": "Chair"})
    assert len(results) == 1
    assert results[0]["name"] == "Chair"


def test_query_with_gt_filter():
    from tools.afterquery_tool import register_design, query

    register_design(SAMPLE_SCENE)
    register_design({"name": "Simple", "parts": [{"name": "x", "shape": "cube"}]})

    results = query(filters={"parts_count": {"op": "gt", "value": 2}})
    assert len(results) == 1
    assert results[0]["name"] == "Desk Lamp"


def test_query_sort():
    from tools.afterquery_tool import register_design, query

    register_design({"name": "B", "parts": [{"name": "x", "shape": "cube"}]})
    register_design({"name": "A", "parts": [{"name": "x", "shape": "cube"}, {"name": "y", "shape": "sphere"}]})

    results = query(sort_by="-parts_count")
    assert results[0]["name"] == "A"


def test_stats():
    from tools.afterquery_tool import register_design, stats

    register_design(SAMPLE_SCENE)
    s = stats()
    assert s["total_designs"] == 1
    assert s["total_parts"] == 3
    assert "cylinder" in s["shape_distribution"]
    assert s["shape_distribution"]["cylinder"] == 2


def test_find_by_shape():
    from tools.afterquery_tool import register_design, find_by_shape

    register_design(SAMPLE_SCENE)
    results = find_by_shape("cone")
    assert len(results) == 1
    assert results[0]["name"] == "Desk Lamp"

    results = find_by_shape("torus")
    assert len(results) == 0


def test_find_by_material():
    from tools.afterquery_tool import register_design, find_by_material

    register_design(SAMPLE_SCENE)
    results = find_by_material("metal")
    assert len(results) == 1


def test_stats_empty():
    from tools.afterquery_tool import stats
    s = stats()
    assert s["total_designs"] == 0


def test_get_nonexistent():
    from tools.afterquery_tool import get_design
    assert get_design("design_9999") is None


def test_clear_db():
    from tools.afterquery_tool import register_design, clear_db, stats
    register_design(SAMPLE_SCENE)
    count = clear_db()
    assert count == 1
    assert stats()["total_designs"] == 0
