"""Tests for neon_agent.protocol."""

import json

import pytest

from neon_agent.protocol import (
    EnterDigits,
    Fragment,
    SpeakText,
    ChallengeMessage,
    reconstruct_message,
    serialize_response,
    parse_incoming,
)


def test_reconstruct_briefing_example():
  fragments = [
      {"word": "2", "timestamp": 1},
      {"word": "plus", "timestamp": 2},
      {"word": "What's", "timestamp": 0},
      {"word": "3?", "timestamp": 3},
  ]
  assert reconstruct_message(fragments) == "What's 2 plus 3?"


def test_reconstruct_live_style_payload():
  fragments = [
      Fragment(word="on", timestamp=5120),
      Fragment(word="excellent", timestamp=2640),
      Fragment(word="vessel", timestamp=560),
      Fragment(word="your", timestamp=1160),
      Fragment(word="an", timestamp=1520),
      Fragment(word="Incoming", timestamp=320),
      Fragment(word="respond", timestamp=3600),
      Fragment(word="vessels,", timestamp=4760),
      Fragment(word="co-pilot", timestamp=1920),
      Fragment(word="by", timestamp=2200),
      Fragment(word="frequency", timestamp=4000),
      Fragment(word="6.", timestamp=4120),
  ]
  text = reconstruct_message(fragments)
  assert "Incoming" in text
  assert "vessel" in text
  assert "frequency" in text or "6." in text


def test_enter_digits_serialize():
  resp = EnterDigits(digits="6")
  assert json.loads(serialize_response(resp)) == {
      "type": "enter_digits",
      "digits": "6",
  }


def test_speak_text_serialize():
  resp = SpeakText(text="Sun")
  assert json.loads(serialize_response(resp)) == {
      "type": "speak_text",
      "text": "Sun",
  }


def test_parse_challenge():
  raw = json.dumps({
      "type": "challenge",
      "message": [{"word": "Hello", "timestamp": 0}],
  })
  msg = parse_incoming(raw)
  assert isinstance(msg, ChallengeMessage)
  assert reconstruct_message(msg.message) == "Hello"


def test_speak_text_max_length():
  with pytest.raises(Exception):
      SpeakText(text="x" * 257)
