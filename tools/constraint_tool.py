"""Constraint tool — physical plausibility checks for scene graphs."""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def check_scene(scene_graph: dict) -> dict:
    """Run plausibility checks on a scene graph.

    Returns:
        dict with warnings and errors
    """
    parts = scene_graph.get("parts", [])
    issues = []

    # Check 1: Floating objects (no support below them)
    _check_floating(parts, issues)

    # Check 2: Overlapping objects
    _check_overlaps(parts, issues)

    # Check 3: Unreasonable scale
    _check_scale(parts, issues)

    # Check 4: Missing parts (incomplete products)
    _check_completeness(scene_graph, issues)

    return {
        "valid": len([i for i in issues if i["severity"] == "error"]) == 0,
        "issues": issues,
        "parts_checked": len(parts),
    }


def _check_floating(parts: list, issues: list) -> None:
    """Check for objects that appear to float with nothing beneath them."""
    for part in parts:
        pos = part.get("position", [0, 0, 0])
        dims = part.get("dimensions", {})

        # Get the bottom Z of this part
        shape = part.get("shape", "")
        if shape == "sphere":
            bottom_z = pos[2] - dims.get("radius", 1)
        elif shape in ("cylinder", "cone"):
            bottom_z = pos[2] - dims.get("depth", 2) / 2
        elif shape == "cube":
            bottom_z = pos[2] - dims.get("size", 2) / 2
        else:
            bottom_z = pos[2]

        # Check if nothing supports it (no other part below, and not on ground)
        if bottom_z > 0.01:  # Not on ground
            has_support = False
            for other in parts:
                if other["name"] == part["name"]:
                    continue
                other_pos = other.get("position", [0, 0, 0])
                other_dims = other.get("dimensions", {})
                other_shape = other.get("shape", "")

                # Get top Z of other part
                if other_shape == "sphere":
                    top_z = other_pos[2] + other_dims.get("radius", 1)
                elif other_shape in ("cylinder", "cone"):
                    top_z = other_pos[2] + other_dims.get("depth", 2) / 2
                elif other_shape == "cube":
                    top_z = other_pos[2] + other_dims.get("size", 2) / 2
                else:
                    top_z = other_pos[2]

                # Close enough vertically and horizontally
                h_dist = math.sqrt((pos[0] - other_pos[0])**2 + (pos[1] - other_pos[1])**2)
                if abs(bottom_z - top_z) < 0.1 and h_dist < 1.0:
                    has_support = True
                    break

            if not has_support:
                issues.append({
                    "severity": "warning",
                    "type": "floating",
                    "part": part["name"],
                    "message": f"'{part['name']}' appears to float at Z={bottom_z:.2f} with no support below",
                })


def _check_overlaps(parts: list, issues: list) -> None:
    """Check for significantly overlapping objects."""
    for i, a in enumerate(parts):
        for b in parts[i+1:]:
            pa = a.get("position", [0, 0, 0])
            pb = b.get("position", [0, 0, 0])
            dist = math.sqrt(sum((pa[k] - pb[k])**2 for k in range(3)))

            # Rough size estimate
            ra = _estimated_radius(a)
            rb = _estimated_radius(b)

            if dist < (ra + rb) * 0.3:  # More than 70% overlap
                issues.append({
                    "severity": "warning",
                    "type": "overlap",
                    "parts": [a["name"], b["name"]],
                    "message": f"'{a['name']}' and '{b['name']}' significantly overlap (dist={dist:.3f})",
                })


def _check_scale(parts: list, issues: list) -> None:
    """Check for unreasonably sized parts."""
    for part in parts:
        dims = part.get("dimensions", {})
        scale = part.get("scale", [1, 1, 1])
        max_scale = max(abs(s) for s in scale)

        if max_scale > 100:
            issues.append({
                "severity": "error",
                "type": "scale",
                "part": part["name"],
                "message": f"'{part['name']}' has extreme scale {scale}",
            })

        for key, val in dims.items():
            if isinstance(val, (int, float)) and val > 50:
                issues.append({
                    "severity": "warning",
                    "type": "scale",
                    "part": part["name"],
                    "message": f"'{part['name']}' has large dimension {key}={val} (units are meters)",
                })


def _check_completeness(scene: dict, issues: list) -> None:
    """Basic completeness checks."""
    if not scene.get("parts"):
        issues.append({"severity": "error", "type": "empty", "message": "Scene has no parts"})
    if not scene.get("camera"):
        issues.append({"severity": "warning", "type": "missing_camera", "message": "Scene has no camera"})
    if not scene.get("lighting"):
        issues.append({"severity": "warning", "type": "missing_lighting", "message": "Scene has no lighting"})


def _estimated_radius(part: dict) -> float:
    """Rough bounding sphere radius for a part."""
    dims = part.get("dimensions", {})
    shape = part.get("shape", "")
    scale = part.get("scale", [1, 1, 1])
    max_s = max(abs(s) for s in scale)

    if shape == "sphere":
        return dims.get("radius", 1) * max_s
    elif shape in ("cylinder", "cone"):
        return max(dims.get("radius", dims.get("radius1", 1)), dims.get("depth", 2) / 2) * max_s
    elif shape == "cube":
        return dims.get("size", 2) / 2 * max_s * 1.73  # diagonal
    return 1.0 * max_s
