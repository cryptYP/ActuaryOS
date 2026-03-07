"""Material library tool — rich PBR material presets beyond basic colors."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import blender_bridge

# Comprehensive material presets: (base_color_rgba, metallic, roughness, extra_settings)
MATERIALS = {
    # Metals
    "brushed_aluminum": {"color": (0.76, 0.76, 0.76, 1.0), "metallic": 1.0, "roughness": 0.3},
    "polished_aluminum": {"color": (0.81, 0.81, 0.81, 1.0), "metallic": 1.0, "roughness": 0.05},
    "anodized_black": {"color": (0.02, 0.02, 0.02, 1.0), "metallic": 1.0, "roughness": 0.15},
    "copper": {"color": (0.72, 0.45, 0.20, 1.0), "metallic": 1.0, "roughness": 0.25},
    "brass": {"color": (0.78, 0.57, 0.11, 1.0), "metallic": 1.0, "roughness": 0.3},
    "chrome": {"color": (0.55, 0.55, 0.55, 1.0), "metallic": 1.0, "roughness": 0.02},
    "matte_black_metal": {"color": (0.01, 0.01, 0.01, 1.0), "metallic": 1.0, "roughness": 0.6},
    "rose_gold": {"color": (0.72, 0.43, 0.47, 1.0), "metallic": 1.0, "roughness": 0.2},
    "steel": {"color": (0.59, 0.59, 0.59, 1.0), "metallic": 1.0, "roughness": 0.35},
    "gold_24k": {"color": (1.0, 0.84, 0.0, 1.0), "metallic": 1.0, "roughness": 0.1},
    "titanium": {"color": (0.54, 0.50, 0.50, 1.0), "metallic": 1.0, "roughness": 0.25},
    "cast_iron": {"color": (0.15, 0.14, 0.13, 1.0), "metallic": 0.9, "roughness": 0.7},

    # Plastics
    "glossy_white_plastic": {"color": (0.95, 0.95, 0.95, 1.0), "metallic": 0.0, "roughness": 0.1},
    "matte_white_plastic": {"color": (0.9, 0.9, 0.9, 1.0), "metallic": 0.0, "roughness": 0.5},
    "glossy_black_plastic": {"color": (0.02, 0.02, 0.02, 1.0), "metallic": 0.0, "roughness": 0.05},
    "matte_black_plastic": {"color": (0.02, 0.02, 0.02, 1.0), "metallic": 0.0, "roughness": 0.5},
    "soft_touch_plastic": {"color": (0.08, 0.08, 0.08, 1.0), "metallic": 0.0, "roughness": 0.8},
    "translucent_white": {"color": (0.95, 0.95, 0.97, 1.0), "metallic": 0.0, "roughness": 0.1, "transmission": 0.3},
    "red_plastic": {"color": (0.8, 0.05, 0.05, 1.0), "metallic": 0.0, "roughness": 0.3},
    "blue_plastic": {"color": (0.05, 0.2, 0.7, 1.0), "metallic": 0.0, "roughness": 0.3},

    # Glass & Transparent
    "clear_glass": {"color": (0.95, 0.95, 0.95, 1.0), "metallic": 0.0, "roughness": 0.0, "transmission": 1.0, "ior": 1.5},
    "frosted_glass": {"color": (0.9, 0.9, 0.92, 1.0), "metallic": 0.0, "roughness": 0.3, "transmission": 0.8, "ior": 1.5},
    "smoked_glass": {"color": (0.15, 0.15, 0.15, 1.0), "metallic": 0.0, "roughness": 0.0, "transmission": 0.7, "ior": 1.5},
    "amber_glass": {"color": (0.6, 0.3, 0.05, 1.0), "metallic": 0.0, "roughness": 0.0, "transmission": 0.8, "ior": 1.5},

    # Wood
    "light_oak": {"color": (0.62, 0.47, 0.28, 1.0), "metallic": 0.0, "roughness": 0.55},
    "dark_walnut": {"color": (0.22, 0.13, 0.07, 1.0), "metallic": 0.0, "roughness": 0.5},
    "maple": {"color": (0.72, 0.55, 0.35, 1.0), "metallic": 0.0, "roughness": 0.5},
    "cherry": {"color": (0.45, 0.18, 0.08, 1.0), "metallic": 0.0, "roughness": 0.45},
    "bamboo": {"color": (0.76, 0.66, 0.40, 1.0), "metallic": 0.0, "roughness": 0.6},
    "ebony": {"color": (0.06, 0.04, 0.03, 1.0), "metallic": 0.0, "roughness": 0.4},
    "pine": {"color": (0.82, 0.68, 0.42, 1.0), "metallic": 0.0, "roughness": 0.6},

    # Stone & Ceramic
    "white_marble": {"color": (0.92, 0.91, 0.88, 1.0), "metallic": 0.0, "roughness": 0.15},
    "black_granite": {"color": (0.05, 0.05, 0.05, 1.0), "metallic": 0.0, "roughness": 0.2},
    "concrete": {"color": (0.5, 0.48, 0.45, 1.0), "metallic": 0.0, "roughness": 0.85},
    "terracotta": {"color": (0.75, 0.35, 0.18, 1.0), "metallic": 0.0, "roughness": 0.7},
    "white_ceramic": {"color": (0.95, 0.93, 0.91, 1.0), "metallic": 0.0, "roughness": 0.15},
    "matte_ceramic": {"color": (0.88, 0.86, 0.82, 1.0), "metallic": 0.0, "roughness": 0.5},

    # Fabric & Soft
    "leather_brown": {"color": (0.3, 0.18, 0.08, 1.0), "metallic": 0.0, "roughness": 0.7},
    "leather_black": {"color": (0.03, 0.03, 0.03, 1.0), "metallic": 0.0, "roughness": 0.6},
    "canvas": {"color": (0.75, 0.72, 0.65, 1.0), "metallic": 0.0, "roughness": 0.9},
    "felt": {"color": (0.3, 0.3, 0.3, 1.0), "metallic": 0.0, "roughness": 0.95},

    # Rubber & Silicone
    "black_rubber": {"color": (0.02, 0.02, 0.02, 1.0), "metallic": 0.0, "roughness": 0.9},
    "white_silicone": {"color": (0.9, 0.9, 0.9, 1.0), "metallic": 0.0, "roughness": 0.75},
    "cork": {"color": (0.65, 0.5, 0.3, 1.0), "metallic": 0.0, "roughness": 0.85},

    # Emissive
    "warm_light": {"color": (1.0, 0.85, 0.6, 1.0), "metallic": 0.0, "roughness": 0.5, "emission_strength": 5.0},
    "cool_light": {"color": (0.8, 0.9, 1.0, 1.0), "metallic": 0.0, "roughness": 0.5, "emission_strength": 5.0},
    "led_white": {"color": (1.0, 1.0, 1.0, 1.0), "metallic": 0.0, "roughness": 0.5, "emission_strength": 10.0},
    "neon_red": {"color": (1.0, 0.05, 0.05, 1.0), "metallic": 0.0, "roughness": 0.5, "emission_strength": 8.0},
    "neon_blue": {"color": (0.05, 0.3, 1.0, 1.0), "metallic": 0.0, "roughness": 0.5, "emission_strength": 8.0},
}


def apply_material(object_name: str, material_name: str) -> dict:
    """Apply a preset material to a Blender object.

    Args:
        object_name: Name of the object in Blender
        material_name: Key from MATERIALS dict
    """
    if material_name not in MATERIALS:
        raise ValueError(f"Unknown material: {material_name}. Use list_materials() to see options.")

    mat = MATERIALS[material_name]
    color = mat["color"]
    metallic = mat["metallic"]
    roughness = mat["roughness"]
    transmission = mat.get("transmission", 0.0)
    ior = mat.get("ior", 1.45)
    emission_strength = mat.get("emission_strength", 0.0)

    emission_color = f"{color}" if emission_strength > 0 else "(0, 0, 0, 1)"

    return blender_bridge.send_command(f"""
import bpy

obj = bpy.data.objects.get("{object_name}")
if not obj:
    raise ValueError("Object not found: {object_name}")

# Create new material
mat = bpy.data.materials.new(name="{material_name}")
mat.use_nodes = True
bsdf = mat.node_tree.nodes.get("Principled BSDF")

bsdf.inputs["Base Color"].default_value = {color}
bsdf.inputs["Metallic"].default_value = {metallic}
bsdf.inputs["Roughness"].default_value = {roughness}
bsdf.inputs["Transmission Weight"].default_value = {transmission}
bsdf.inputs["IOR"].default_value = {ior}

if {emission_strength} > 0:
    bsdf.inputs["Emission Color"].default_value = {color}
    bsdf.inputs["Emission Strength"].default_value = {emission_strength}

# Replace existing materials
if obj.data.materials:
    obj.data.materials[0] = mat
else:
    obj.data.materials.append(mat)

"{material_name} applied to {object_name}"
""")


def list_materials(category: str = None) -> dict:
    """List available materials, optionally filtered by category."""
    categories = {
        "metal": [k for k in MATERIALS if any(w in k for w in ["aluminum", "copper", "brass", "chrome", "steel", "gold", "titanium", "iron", "rose_gold", "anodized"])],
        "plastic": [k for k in MATERIALS if "plastic" in k or k in ["soft_touch_plastic", "translucent_white"]],
        "glass": [k for k in MATERIALS if "glass" in k],
        "wood": [k for k in MATERIALS if any(w in k for w in ["oak", "walnut", "maple", "cherry", "bamboo", "ebony", "pine"])],
        "stone": [k for k in MATERIALS if any(w in k for w in ["marble", "granite", "concrete", "terracotta", "ceramic"])],
        "fabric": [k for k in MATERIALS if any(w in k for w in ["leather", "canvas", "felt"])],
        "rubber": [k for k in MATERIALS if any(w in k for w in ["rubber", "silicone", "cork"])],
        "emissive": [k for k in MATERIALS if any(w in k for w in ["light", "led", "neon"])],
    }

    if category:
        return {category: categories.get(category, [])}
    return categories
