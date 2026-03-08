"""Full integration test — simulates the complete Viblender pipeline.

Tests the flow:
    Frontend (simulated) -> WebSocket server bridge -> Intent adapter -> Blender

Requires:
    1. Blender running with MCP addon (TCP :9876)
    2. server_bridge.py running (ws://localhost:8765)
    3. GEMINI_API_KEY set in environment
"""

import asyncio
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def test_blender_connection():
    """Verify Blender is reachable via TCP."""
    import blender_bridge
    result = blender_bridge.send_command("import bpy; str(bpy.app.version)")
    assert result["status"] == "success"
    print(f"  Blender version: {result['result']}")


def test_gemini_generation():
    """Verify Gemini can generate a scene graph."""
    from tools.gemini_tool import generate
    sg = generate("A simple cube on a table", lite=True)
    assert "parts" in sg
    assert len(sg["parts"]) > 0
    print(f"  Generated {len(sg['parts'])} parts: {[p['name'] for p in sg['parts']]}")


def test_scene_build():
    """Build a scene graph in Blender."""
    import blender_bridge
    import scene_builder
    blender_bridge.clear_scene()

    sg = {
        "name": "Integration Test",
        "parts": [
            {"name": "TestCube", "shape": "cube", "dimensions": {"size": 1},
             "position": [0, 0, 0.5], "color": "red"},
            {"name": "TestSphere", "shape": "sphere", "dimensions": {"radius": 0.3},
             "position": [2, 0, 0.3], "color": "blue"},
        ]
    }
    result = scene_builder.build_scene(sg)
    assert all(p["result"]["status"] == "success" for p in result["parts"])
    print(f"  Built {len(result['parts'])} parts in Blender")


def test_intent_operations():
    """Test intent adapter operations on live scene."""
    from tools.intent_adapter import execute_operation

    # Scale
    r = execute_operation("scale", "TestCube", {"factor": 1.5})
    assert r["status"] == "success"

    # Move
    r = execute_operation("move", "TestSphere", {"delta": [0, 0, 0.5]})
    assert r["status"] == "success"

    # Bevel
    r = execute_operation("bevel", "TestCube", {"width": 0.1, "segments": 3})
    assert r["status"] == "success"

    print("  Scale, move, bevel all passed")


def test_websocket_pipeline():
    """Test the WebSocket server bridge end-to-end."""
    from viblender_client import ViblenderClient

    async def run():
        client = ViblenderClient("ws://localhost:8765")
        await client.connect()

        # Create a cylinder via intent
        r = await client.execute_intent("create_cylinder", None, {
            "radius": 0.5, "depth": 2, "position": [4, 0, 1], "color": "green"
        })
        assert r["status"] == "executed"

        # List objects
        r = await client._send("list_scene_objects")
        assert "objects" in r

        # Capture viewport
        frame = await client.capture_viewport()
        assert frame is not None
        assert len(frame) > 1000  # Should be a real image

        await client.disconnect()
        print(f"  WebSocket pipeline passed (viewport: {len(frame)} bytes)")

    asyncio.run(run())


def test_ai_pipeline():
    """Test full AI pipeline: prompt -> Gemini -> Blender -> viewport."""
    from viblender_client import ViblenderClient

    async def run():
        client = ViblenderClient("ws://localhost:8765")
        await client.connect()

        # Clear and generate fresh
        await client.clear_scene()
        result = await client.prompt_to_3d("A small desk organizer with pen holder", lite=True)
        assert result["status"] == "built"
        parts = result["scene_graph"]["parts"]
        assert len(parts) > 0

        # Apply lighting + camera
        await client.studio_lighting(1.0)
        await client.auto_frame("hero")

        # Capture final
        frame = await client.capture_viewport()
        assert frame is not None

        await client.disconnect()
        print(f"  AI pipeline passed: {len(parts)} parts, viewport {len(frame)} bytes")

    asyncio.run(run())


if __name__ == "__main__":
    tests = [
        ("Blender connection", test_blender_connection),
        ("Gemini generation", test_gemini_generation),
        ("Scene build", test_scene_build),
        ("Intent operations", test_intent_operations),
        ("WebSocket pipeline", test_websocket_pipeline),
        ("Full AI pipeline", test_ai_pipeline),
    ]

    passed = 0
    failed = 0

    for name, test_fn in tests:
        try:
            print(f"\n[TEST] {name}...")
            start = time.time()
            test_fn()
            elapsed = time.time() - start
            print(f"  PASSED ({elapsed:.1f}s)")
            passed += 1
        except Exception as e:
            print(f"  FAILED: {e}")
            failed += 1

    print(f"\n{'='*50}")
    print(f"Results: {passed} passed, {failed} failed out of {len(tests)}")
    if failed == 0:
        print("ALL TESTS PASSED")
    else:
        print(f"SOME TESTS FAILED")
