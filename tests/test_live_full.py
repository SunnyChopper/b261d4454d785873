"""Full live NEON authentication E2E test."""

import asyncio
import logging
import uuid

import pytest
import websockets

from neon_agent.agent import run_checkpoint
from neon_agent.config import get_settings
from neon_agent.protocol import parse_incoming, reconstruct_message, serialize_response
from neon_agent.tools.crew_tools import load_manifest
from neon_agent.tools.memory_tools import clear_transmission_history

pytestmark = pytest.mark.live

logger = logging.getLogger(__name__)
MAX_CHECKPOINTS = 20
TIMEOUT = 45.0


@pytest.fixture
def settings():
    s = get_settings()
    if not s.cerebras_api_key:
        pytest.skip("CEREBRAS_API_KEY not set")
    if not s.neon_code:
        pytest.skip("NEON_CODE not set")
    return s


@pytest.mark.asyncio
async def test_live_neon_full_authentication(settings):
    """Run full NEON authentication until success or failure."""
    try:
        load_manifest()
    except FileNotFoundError:
        pytest.skip("CREW_MANIFEST_PATH not found")

    clear_transmission_history()
    thread_id = str(uuid.uuid4())

    async with websockets.connect(settings.neon_ws_url) as ws:
        for step in range(MAX_CHECKPOINTS):
            raw = await asyncio.wait_for(ws.recv(), timeout=TIMEOUT)
            msg = parse_incoming(raw)
            logger.info("Step %d: type=%s", step, msg.type)

            if msg.type == "success":
                return

            if msg.type == "error":
                pytest.fail(f"NEON error at step {step}: {msg.message}")

            prompt = reconstruct_message(msg.message)
            logger.info("Prompt: %s", prompt)

            response = run_checkpoint(prompt, thread_id, settings=settings)
            payload = serialize_response(response)
            logger.info("Response: %s", payload)
            await ws.send(payload)
            await asyncio.sleep(0.3)

    pytest.fail(f"Exceeded {MAX_CHECKPOINTS} checkpoints without success")
