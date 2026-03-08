"""Tests for viblender_client — the async client for Viblender backend integration."""

import os
import sys
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def test_client_init():
    from viblender_client import ViblenderClient
    client = ViblenderClient("ws://localhost:9999")
    assert client.ws_url == "ws://localhost:9999"
    assert client._ws is None
    assert client._request_id == 0


def test_client_default_url():
    from viblender_client import ViblenderClient
    client = ViblenderClient()
    assert client.ws_url == "ws://localhost:8765"


def test_client_not_connected_raises():
    from viblender_client import ViblenderClient
    import asyncio

    client = ViblenderClient()

    async def run():
        with pytest.raises(RuntimeError, match="Not connected"):
            await client._send("test", {})

    asyncio.run(run())


def test_on_event_callback():
    from viblender_client import ViblenderClient
    client = ViblenderClient()
    callback = lambda event, data: None
    client.on_event(callback)
    assert client._event_callback is callback
