import os
import sys
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from event_bus import EventBus


def test_subscribe_and_emit():
    bus = EventBus()
    received = []
    bus.subscribe("object_moved", lambda data: received.append(data))
    bus.emit("object_moved", {"name": "Cube", "delta": [1, 0, 0]})
    assert len(received) == 1
    assert received[0]["name"] == "Cube"


def test_no_subscribers_no_error():
    bus = EventBus()
    bus.emit("object_moved", {"name": "Cube"})


def test_unsubscribe():
    bus = EventBus()
    received = []
    handler = lambda data: received.append(data)
    bus.subscribe("object_moved", handler)
    bus.unsubscribe("object_moved", handler)
    bus.emit("object_moved", {"name": "Cube"})
    assert len(received) == 0


def test_multiple_events():
    bus = EventBus()
    moved = []
    scaled = []
    bus.subscribe("object_moved", lambda d: moved.append(d))
    bus.subscribe("object_scaled", lambda d: scaled.append(d))
    bus.emit("object_moved", {"n": 1})
    bus.emit("object_scaled", {"n": 2})
    assert len(moved) == 1
    assert len(scaled) == 1
