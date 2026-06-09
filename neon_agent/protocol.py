"""NEON protocol: fragment reconstruction and response envelopes."""

from __future__ import annotations

import json
from typing import Annotated, Literal, Union

from pydantic import BaseModel, Field, field_validator


class Fragment(BaseModel):
    word: str
    timestamp: int


class ChallengeMessage(BaseModel):
    type: Literal["challenge"] = "challenge"
    message: list[Fragment]


class ErrorMessage(BaseModel):
    type: Literal["error"] = "error"
    message: str


class SuccessMessage(BaseModel):
    type: Literal["success"] = "success"


IncomingMessage = Union[ChallengeMessage, ErrorMessage, SuccessMessage]


class EnterDigits(BaseModel):
    type: Literal["enter_digits"] = "enter_digits"
    digits: str


class SpeakText(BaseModel):
    type: Literal["speak_text"] = "speak_text"
    text: Annotated[str, Field(max_length=256)]

    @field_validator("text")
    @classmethod
    def non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("text must not be empty")
        return v


ResponseEnvelope = Union[EnterDigits, SpeakText]


def reconstruct_message(fragments: list[Fragment] | list[dict]) -> str:
    """Sort fragments by timestamp ascending and join words with spaces."""
    if not fragments:
        return ""
    if isinstance(fragments[0], dict):
        fragments = [Fragment(**f) for f in fragments]  # type: ignore[arg-type]
    sorted_frags = sorted(fragments, key=lambda f: f.timestamp)
    return " ".join(f.word for f in sorted_frags)


def parse_incoming(raw: str) -> IncomingMessage:
    data = json.loads(raw)
    msg_type = data.get("type")
    if msg_type == "challenge":
        return ChallengeMessage(**data)
    if msg_type == "error":
        return ErrorMessage(**data)
    if msg_type == "success":
        return SuccessMessage()
    raise ValueError(f"Unknown message type: {msg_type}")


def serialize_response(response: ResponseEnvelope) -> str:
    """Serialize to compact JSON with no extra text."""
    return response.model_dump_json()


def validate_length(text: str, min_len: int | None, max_len: int | None) -> str:
    """Trim or pad text to satisfy length requirements."""
    if max_len is not None and len(text) > max_len:
        text = text[:max_len]
    if min_len is not None and len(text) < min_len:
        raise ValueError(
            f"Text length {len(text)} is below minimum {min_len}"
        )
    return text
