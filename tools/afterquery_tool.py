"""AfterQuery tool — structured queries against design database, analytics, and reporting."""

import json
import os
import sys
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config import config


# In-memory design database for structured queries (supplements ChromaDB's vector search)
_design_db: list[dict] = []


def register_design(scene: dict, prompt: str = "", metadata: dict = None) -> str:
    """Register a design in the structured query database.

    Args:
        scene: Scene graph JSON
        prompt: Original prompt
        metadata: Extra metadata

    Returns:
        Design ID
    """
    design_id = f"design_{len(_design_db):04d}"
    entry = {
        "id": design_id,
        "name": scene.get("name", "untitled"),
        "description": scene.get("description", ""),
        "prompt": prompt,
        "parts_count": len(scene.get("parts", [])),
        "shapes": [p.get("shape") for p in scene.get("parts", [])],
        "materials": _extract_materials(scene),
        "has_camera": "camera" in scene,
        "has_lighting": bool(scene.get("lighting")),
        "timestamp": datetime.now().isoformat(),
        "scene": scene,
    }
    if metadata:
        entry.update(metadata)
    _design_db.append(entry)
    return design_id


def query(filters: dict = None, sort_by: str = None, limit: int = 20) -> list[dict]:
    """Query the design database with structured filters.

    Args:
        filters: Dict of field->value or field->{"op": "gt|lt|eq|contains|in", "value": ...}
        sort_by: Field name to sort by (prefix with - for descending)
        limit: Max results

    Returns:
        List of matching design entries (without full scene graphs)
    """
    results = list(_design_db)

    if filters:
        for field, condition in filters.items():
            if isinstance(condition, dict):
                op = condition.get("op", "eq")
                val = condition.get("value")
                results = [r for r in results if _match(r.get(field), op, val)]
            else:
                results = [r for r in results if r.get(field) == condition]

    if sort_by:
        descending = sort_by.startswith("-")
        key = sort_by.lstrip("-")
        results.sort(key=lambda r: r.get(key, ""), reverse=descending)

    results = results[:limit]

    # Strip full scene graphs from query results for performance
    return [{k: v for k, v in r.items() if k != "scene"} for r in results]


def get_design(design_id: str) -> dict | None:
    """Get a full design entry including scene graph by ID."""
    for entry in _design_db:
        if entry["id"] == design_id:
            return entry
    return None


def stats() -> dict:
    """Get aggregate statistics about the design database.

    Returns:
        Dict with counts, shape distribution, material usage, etc.
    """
    if not _design_db:
        return {"total_designs": 0}

    all_shapes = []
    all_materials = []
    total_parts = 0
    for d in _design_db:
        all_shapes.extend(d.get("shapes", []))
        all_materials.extend(d.get("materials", []))
        total_parts += d.get("parts_count", 0)

    shape_counts = {}
    for s in all_shapes:
        shape_counts[s] = shape_counts.get(s, 0) + 1

    material_counts = {}
    for m in all_materials:
        material_counts[m] = material_counts.get(m, 0) + 1

    return {
        "total_designs": len(_design_db),
        "total_parts": total_parts,
        "avg_parts_per_design": round(total_parts / len(_design_db), 1),
        "shape_distribution": shape_counts,
        "material_usage": material_counts,
        "designs_with_camera": sum(1 for d in _design_db if d.get("has_camera")),
        "designs_with_lighting": sum(1 for d in _design_db if d.get("has_lighting")),
    }


def find_by_shape(shape: str) -> list[dict]:
    """Find all designs that use a specific shape primitive."""
    return query(filters={"shapes": {"op": "contains", "value": shape}})


def find_by_material(material: str) -> list[dict]:
    """Find all designs that use a specific material type."""
    return query(filters={"materials": {"op": "contains", "value": material}})


def clear_db() -> int:
    """Clear all designs from the in-memory database. Returns count deleted."""
    count = len(_design_db)
    _design_db.clear()
    return count


def _match(field_value, op: str, target) -> bool:
    """Apply a filter operation."""
    if field_value is None:
        return False
    if op == "eq":
        return field_value == target
    if op == "gt":
        return field_value > target
    if op == "lt":
        return field_value < target
    if op == "gte":
        return field_value >= target
    if op == "lte":
        return field_value <= target
    if op == "contains":
        if isinstance(field_value, list):
            return target in field_value
        return target in str(field_value)
    if op == "in":
        return field_value in target
    return False


def _extract_materials(scene: dict) -> list[str]:
    """Extract material descriptors from scene parts."""
    materials = []
    for part in scene.get("parts", []):
        metallic = part.get("metallic", 0)
        roughness = part.get("roughness", 0.5)
        if metallic > 0.7:
            materials.append("metal")
        elif roughness > 0.7:
            materials.append("matte")
        elif roughness < 0.1:
            materials.append("glossy")
        else:
            materials.append("standard")
    return materials
