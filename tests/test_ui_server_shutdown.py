"""The windowed UI must be stoppable without Task Manager or Ctrl+C."""

import asyncio

import pytest
from aiohttp.test_utils import TestClient, TestServer

from bookget.config import Config
from bookget.server.app import create_app


@pytest.mark.asyncio
async def test_shutdown_endpoint_signals_local_server_to_stop():
    app = create_app(Config())
    async with TestClient(TestServer(app)) as client:
        response = await client.post("/api/shutdown")
        assert response.status == 200
        assert await response.json() == {"ok": True}
        await asyncio.sleep(0.3)
        assert app["shutdown_event"].is_set()
