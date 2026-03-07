import os
import sys
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tools.overshoot_tool import OvershootBridge, TransformBuffer


def test_transform_buffer_queue_and_flush():
    buf = TransformBuffer()
    buf.push({"object": "Cube", "type": "move", "delta": [0.1, 0, 0]})
    buf.push({"object": "Cube", "type": "move", "delta": [0.2, 0, 0]})
    batch = buf.flush()
    assert len(batch) == 2
    assert buf.flush() == []


def test_transform_buffer_coalesces():
    buf = TransformBuffer()
    buf.push({"object": "Cube", "type": "move", "delta": [0.1, 0, 0]})
    buf.push({"object": "Cube", "type": "move", "delta": [0.2, 0, 0]})
    coalesced = buf.flush_coalesced()
    assert len(coalesced) == 1
    assert abs(coalesced["Cube"]["move"][0] - 0.3) < 1e-9


def test_generate_bpy_move():
    bridge = OvershootBridge.__new__(OvershootBridge)
    code = bridge._transform_to_bpy("Cube", "move", [0.1, 0.2, 0.3])
    assert "obj.location" in code
    assert "0.1" in code


def test_generate_bpy_rotate():
    bridge = OvershootBridge.__new__(OvershootBridge)
    code = bridge._transform_to_bpy("Cube", "rotate", [10, 0, 0])
    assert "obj.rotation_euler" in code


def test_generate_bpy_scale():
    bridge = OvershootBridge.__new__(OvershootBridge)
    code = bridge._transform_to_bpy("Cube", "scale", [1.1, 1.1, 1.1])
    assert "obj.scale" in code
