"""NEON WebSocket client — dry-run (simulator) and live modes."""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import sys
import uuid

import websockets

from neon_agent.agent import run_checkpoint
from neon_agent.config import get_settings
from neon_agent.protocol import (
    parse_incoming,
    reconstruct_message,
    serialize_response,
)
from neon_agent.simulator import NeonSimulator
from neon_agent.tools.crew_tools import load_manifest
from neon_agent.tools.memory_tools import clear_transmission_history

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger(__name__)

CHECKPOINT_TIMEOUT = 45.0


async def run_live() -> int:
    """Connect to live NEON WebSocket and complete authentication."""
    settings = get_settings()
    if not settings.neon_code:
        logger.error("NEON_CODE not set in .env")
        return 1
    if not settings.cerebras_api_key:
        logger.error("CEREBRAS_API_KEY not set in .env")
        return 1

    try:
        load_manifest()
    except FileNotFoundError as e:
        logger.warning("Crew manifest not found: %s (crew checkpoints may fail)", e)

    thread_id = str(uuid.uuid4())
    clear_transmission_history()

    logger.info("Connecting to %s ...", settings.neon_ws_url)
    async with websockets.connect(settings.neon_ws_url) as ws:
        logger.info("Connection open!")

        while True:
            try:
                raw = await asyncio.wait_for(ws.recv(), timeout=CHECKPOINT_TIMEOUT)
            except asyncio.TimeoutError:
                logger.error("Timed out waiting for NEON transmission")
                return 1

            logger.info("Received: %s", raw[:300])
            msg = parse_incoming(raw)

            if msg.type == "success":
                logger.info("Authentication complete! NEON access granted.")
                return 0

            if msg.type == "error":
                logger.error("NEON rejected: %s", msg.message)
                return 1

            prompt = reconstruct_message(msg.message)
            logger.info("Reconstructed prompt: %s", prompt)

            try:
                response = run_checkpoint(prompt, thread_id, settings=settings)
            except Exception as e:
                logger.error("Failed to solve checkpoint: %s", e, exc_info=True)
                return 1

            payload = serialize_response(response)
            logger.info("Sending: %s", payload)
            await ws.send(payload)
            await asyncio.sleep(0.3)


async def run_dry_run() -> int:
    """Run checkpoint sequence against local simulator using the LLM agent."""
    settings = get_settings()
    if not settings.cerebras_api_key:
        logger.error("CEREBRAS_API_KEY required for dry-run")
        return 1

    clear_transmission_history()
    try:
        load_manifest()
    except FileNotFoundError as e:
        logger.warning("Crew manifest not found: %s", e)

    sim = NeonSimulator()
    sim.state.neon_code = settings.neon_code or "test-neon-code-123"
    thread_id = "dry-run"

    import neon_agent.tools.wiki_tools as wiki_mod

    original_fetch = wiki_mod.fetch_summary_word
    wiki_mod.fetch_summary_word = lambda title, pos: sim.state.wiki_expected_word

    def solver(prompt: str):
        return run_checkpoint(prompt, thread_id, settings=settings)

    try:
        result = sim.run_session(solver)
    finally:
        wiki_mod.fetch_summary_word = original_fetch

    if result.get("type") == "success":
        logger.info("Dry-run complete — all checkpoints passed!")
        return 0

    logger.error("Dry-run failed: %s", result.get("message", result))
    return 1


def main() -> None:
    parser = argparse.ArgumentParser(description="NEON WebSocket authentication agent")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Run against local simulator with LLM agent",
    )
    parser.add_argument(
        "--live",
        action="store_true",
        help="Connect to live NEON WebSocket",
    )
    args = parser.parse_args()

    if args.dry_run:
        exit_code = asyncio.run(run_dry_run())
    elif args.live:
        exit_code = asyncio.run(run_live())
    else:
        parser.print_help()
        exit_code = 1

    sys.exit(exit_code)


if __name__ == "__main__":
    main()
