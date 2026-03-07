"""
gemini_client.py — Gemini integration for generating 3D scene graph JSON from text prompts.
"""

import json
import os
import google.generativeai as genai

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")

SYSTEM_PROMPT = """You are a 3D product designer. Given a text description of a product, you return a JSON scene graph that describes how to build it from geometric primitives in Blender.

Return ONLY valid JSON (no markdown, no code fences). The JSON must follow this exact schema:

{
  "name": "Product Name",
  "description": "Brief description",
  "parts": [
    {
      "name": "part_name",
      "shape": "sphere|cube|cylinder|cone|torus|plane",
      "dimensions": { shape-specific dimensions },
      "position": [x, y, z],
      "rotation": [rx, ry, rz],
      "scale": [sx, sy, sz],
      "color": [r, g, b, a] or "color_name",
      "metallic": 0.0-1.0,
      "roughness": 0.0-1.0
    }
  ],
  "camera": {
    "position": [x, y, z],
    "rotation": [rx, ry, rz]
  },
  "lighting": [
    {
      "type": "SUN|POINT|SPOT|AREA",
      "position": [x, y, z],
      "energy": float,
      "color": [r, g, b]
    }
  ]
}

Shape dimension keys:
- sphere: {"radius": float}
- cube: {"size": float}
- cylinder: {"radius": float, "depth": float}
- cone: {"radius1": float, "radius2": float, "depth": float}
- torus: {"major_radius": float, "minor_radius": float}
- plane: {"size": float}

Rotation values are in degrees.
Position uses Blender coordinates (Z-up, right-handed).
Colors as RGBA floats 0-1, or named colors: red, green, blue, white, black, silver, gold, aluminum, etc.

Design guidelines:
- Use real-world proportions (units ≈ meters)
- Compose complex shapes from multiple primitives
- Use appropriate metallic/roughness for materials (metal=1.0/0.2, plastic=0.0/0.4, glass=0.0/0.05, rubber=0.0/0.9, wood=0.0/0.6)
- Place camera at a good viewing angle for the product
- Include appropriate lighting to showcase the product
- Keep the design minimal but recognizable — use 4-15 parts
- Center the product roughly at the origin"""


def design_product(prompt: str, model_name: str = "gemini-2.5-flash") -> dict:
    """
    Send a product design prompt to Gemini and return the scene graph JSON.

    Args:
        prompt: Text description of the product to design
        model_name: Gemini model to use

    Returns:
        dict: Scene graph JSON with parts, camera, and lighting
    """
    genai.configure(api_key=GEMINI_API_KEY)
    model = genai.GenerativeModel(
        model_name=model_name,
        system_instruction=SYSTEM_PROMPT,
    )

    response = model.generate_content(
        f"Design this product as a 3D scene graph: {prompt}",
        generation_config=genai.GenerationConfig(
            temperature=0.7,
            response_mime_type="application/json",
        ),
    )

    text = response.text.strip()

    # Parse and validate
    scene = json.loads(text)

    if "parts" not in scene or not isinstance(scene["parts"], list):
        raise ValueError("Invalid scene graph: missing 'parts' array")

    return scene
