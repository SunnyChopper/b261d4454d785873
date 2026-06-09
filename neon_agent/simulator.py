"""In-process NEON challenge simulator for offline testing."""

from __future__ import annotations

import json
import random
import re
from dataclasses import dataclass, field
from enum import Enum
from typing import Callable

from neon_agent.protocol import (
    Fragment,
    reconstruct_message,
    serialize_response,
    EnterDigits,
    SpeakText,
    ResponseEnvelope,
)


class CheckpointType(str, Enum):
    HANDSHAKE = "handshake"
    AUTH_CODE = "auth_code"
    MATH = "math"
    WIKI = "wiki"
    CREW = "crew"
    VERIFICATION = "verification"


@dataclass
class SimulatorState:
    neon_code: str = "test-neon-code-123"
    wiki_title: str = "Saturn"
    wiki_word_pos: int = 8
    wiki_expected_word: str = "Sun"
    crew_min_len: int = 50
    crew_max_len: int = 150
    math_expr: str = "Math.floor((7 * 3 + 2) / 5)"
    math_expected: str = "4#"
    handshake_freq: str = "6"
    verification_tx: int = 1
    verification_word_pos: int = 3
    crew_responses: list[str] = field(default_factory=list)
    current_index: int = 0
    checkpoint_order: list[CheckpointType] = field(default_factory=list)
    done: bool = False
    error: str | None = None


def _fragmentize(text: str) -> list[dict]:
    """Split text into shuffled timestamped fragments."""
    words = text.split()
    timestamps = list(range(len(words)))
    random.shuffle(timestamps)
    return [
        {"word": word, "timestamp": ts * 100 + random.randint(0, 99)}
        for word, ts in zip(words, timestamps)
    ]


def _build_checkpoints(state: SimulatorState) -> list[tuple[CheckpointType, str]]:
    middle = [CheckpointType.MATH, CheckpointType.WIKI, CheckpointType.CREW]
    random.shuffle(middle)
    return [
        (CheckpointType.HANDSHAKE, _handshake_prompt(state)),
        (CheckpointType.AUTH_CODE, _auth_code_prompt()),
        *[(ct, _prompt_for(ct, state)) for ct in middle],
        (CheckpointType.VERIFICATION, _verification_prompt(state)),
    ]


def _handshake_prompt(state: SimulatorState) -> str:
    return (
        f"Incoming vessel detected. If your pilot is an AI co-pilot built by "
        f"an excellent software engineer, respond on frequency {state.handshake_freq}. "
        f"All other vessels, respond on frequency 2."
    )


def _auth_code_prompt() -> str:
    return "Transmit your vessel authorization code, followed by the pound key."


def _math_prompt(state: SimulatorState) -> str:
    return (
        f"Calculate {state.math_expr} and transmit the result "
        f"followed by the pound key."
    )


def _wiki_prompt(state: SimulatorState) -> str:
    ordinal = {1: "1st", 2: "2nd", 3: "3rd"}.get(
        state.wiki_word_pos, f"{state.wiki_word_pos}th"
    )
    return (
        f"Speak the {ordinal} word in the knowledge archive "
        f"entry for {state.wiki_title}."
    )


def _crew_prompt(state: SimulatorState) -> str:
    return (
        f"Transmit crew member's recent deployment. "
        f"Your response must be between {state.crew_min_len} and "
        f"{state.crew_max_len} characters."
    )


def _verification_prompt(state: SimulatorState) -> str:
    ordinal = {1: "1st", 2: "2nd", 3: "3rd"}.get(
        state.verification_word_pos, f"{state.verification_word_pos}th"
    )
    return (
        f"Recall the {ordinal} word from your transmission {state.verification_tx} "
        f"and speak it now."
    )


def _prompt_for(ct: CheckpointType, state: SimulatorState) -> str:
    builders = {
        CheckpointType.HANDSHAKE: lambda s: _handshake_prompt(s),
        CheckpointType.AUTH_CODE: _auth_code_prompt,
        CheckpointType.MATH: lambda s: _math_prompt(s),
        CheckpointType.WIKI: lambda s: _wiki_prompt(s),
        CheckpointType.CREW: lambda s: _crew_prompt(s),
        CheckpointType.VERIFICATION: lambda s: _verification_prompt(s),
    }
    return builders[ct](state)


def _validate_response(
    ct: CheckpointType,
    prompt: str,
    response: ResponseEnvelope,
    state: SimulatorState,
) -> str | None:
    """Return error message if invalid, else None."""
    if ct == CheckpointType.HANDSHAKE:
        if not isinstance(response, EnterDigits):
            return "Expected enter_digits"
        if response.digits != state.handshake_freq:
            return f"Wrong frequency: {response.digits}"

    elif ct == CheckpointType.AUTH_CODE:
        if not isinstance(response, EnterDigits):
            return "Expected enter_digits"
        if response.digits != state.neon_code + "#":
            return "Invalid authorization code"

    elif ct == CheckpointType.MATH:
        if not isinstance(response, EnterDigits):
            return "Expected enter_digits"
        if response.digits != state.math_expected:
            return f"Wrong answer: {response.digits}"

    elif ct == CheckpointType.WIKI:
        if not isinstance(response, SpeakText):
            return "Expected speak_text"
        if response.text != state.wiki_expected_word:
            return f"Wrong word: {response.text}"

    elif ct == CheckpointType.CREW:
        if not isinstance(response, SpeakText):
            return "Expected speak_text"
        n = len(response.text)
        if n < state.crew_min_len or n > state.crew_max_len:
            return f"Length {n} outside {state.crew_min_len}-{state.crew_max_len}"
        state.crew_responses.append(response.text)

    elif ct == CheckpointType.VERIFICATION:
        if not isinstance(response, SpeakText):
            return "Expected speak_text"
        if not state.crew_responses:
            return "No prior transmissions"
        words = state.crew_responses[0].split()
        expected = words[state.verification_word_pos - 1].strip(".,;:!?")
        if response.text != expected:
            return f"Wrong recall: {response.text} != {expected}"

    return None


@dataclass
class NeonSimulator:
    """Mock NEON server for offline testing."""

    state: SimulatorState = field(default_factory=SimulatorState)
    checkpoints: list[tuple[CheckpointType, str]] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.checkpoints = _build_checkpoints(self.state)

    def reset(self) -> None:
        self.state = SimulatorState(neon_code=self.state.neon_code)
        self.checkpoints = _build_checkpoints(self.state)

    def next_challenge(self) -> str | None:
        """Return next challenge JSON string, or success/error JSON."""
        if self.state.done:
            return json.dumps({"type": "success"})

        if self.state.error:
            return json.dumps({"type": "error", "message": self.state.error})

        if self.state.current_index >= len(self.checkpoints):
            self.state.done = True
            return json.dumps({"type": "success"})

        _, prompt = self.checkpoints[self.state.current_index]
        fragments = _fragmentize(prompt)
        return json.dumps({"type": "challenge", "message": fragments})

    def submit_response(self, raw: str) -> str | None:
        """Validate response; advance checkpoint. Returns error JSON or None."""
        from neon_agent.protocol import parse_incoming

        data = json.loads(raw)
        resp_type = data.get("type")
        if resp_type == "enter_digits":
            response: ResponseEnvelope = EnterDigits(**data)
        elif resp_type == "speak_text":
            response = SpeakText(**data)
        else:
            self.state.error = f"Unknown response type: {resp_type}"
            return json.dumps({"type": "error", "message": self.state.error})

        ct, prompt = self.checkpoints[self.state.current_index]
        err = _validate_response(ct, prompt, response, self.state)
        if err:
            self.state.error = err
            return json.dumps({"type": "error", "message": err})

        self.state.current_index += 1
        return None

    def run_session(
        self,
        solver: Callable[[str], ResponseEnvelope],
    ) -> dict:
        """Run full session with a solver function. Returns final status."""
        self.reset()
        while True:
            challenge_raw = self.next_challenge()
            if challenge_raw is None:
                break
            challenge = json.loads(challenge_raw)
            if challenge["type"] in ("success", "error"):
                return challenge

            prompt = reconstruct_message(challenge["message"])
            response = solver(prompt)
            err_raw = self.submit_response(serialize_response(response))
            if err_raw:
                return json.loads(err_raw)

        return {"type": "success"}
