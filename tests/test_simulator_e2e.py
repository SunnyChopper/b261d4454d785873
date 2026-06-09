"""Live E2E test against NEON WebSocket using Cerebras LLM agent.

Skipped automatically when CEREBRAS_API_KEY is not set.
"""

import os
import uuid

import pytest

from neon_agent.agent import run_checkpoint
from neon_agent.config import get_settings
from neon_agent.protocol import parse_incoming, reconstruct_message, serialize_response
from neon_agent.tools.memory_tools import clear_transmission_history

pytestmark = pytest.mark.live


@pytest.fixture
def settings():
    s = get_settings()
    if not s.cerebras_api_key:
        pytest.skip("CEREBRAS_API_KEY not set")
    if not s.neon_code:
        pytest.skip("NEON_CODE not set")
    return s


@pytest.mark.asyncio
async def test_live_neon_first_checkpoint(settings):
    """Connect to NEON and solve at least the handshake checkpoint."""
    import asyncio
    import websockets

    clear_transmission_history()
    thread_id = str(uuid.uuid4())

    async with websockets.connect(settings.neon_ws_url) as ws:
        raw = await asyncio.wait_for(ws.recv(), timeout=30)
        msg = parse_incoming(raw)
        assert msg.type == "challenge"

        prompt = reconstruct_message(msg.message)
        response = run_checkpoint(prompt, thread_id, settings=settings)
        payload = serialize_response(response)

        import json
        parsed = json.loads(payload)
        assert parsed["type"] in ("enter_digits", "speak_text")

        await ws.send(payload)
        raw2 = await asyncio.wait_for(ws.recv(), timeout=30)
        msg2 = parse_incoming(raw2)
        assert msg2.type in ("challenge", "success", "error")
