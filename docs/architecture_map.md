# NEON Challenge — Architecture Map

## Domain Boundaries

| Module | Responsibility |
|--------|----------------|
| `neon_agent/protocol.py` | Fragment reconstruction, Pydantic response envelopes, JSON serialization |
| `neon_agent/config.py` | Environment loading (Cerebras, NEON, crew manifest) |
| `neon_agent/tools/` | Tool implementations (math, wiki, crew, recall) invoked by LLM |
| `neon_agent/agent.py` | LangGraph agent loop (agent ↔ tools → finalize) with JsonOutputParser |
| `neon_agent/simulator.py` | In-process mock NEON for offline dry-run |
| `neon_agent/main.py` | WebSocket client loop (dry-run / live) |

## LangGraph Flow

```
START → agent (ChatCerebras + tools)
          ├─ tool_calls? → tools → finalize
          └─ no tools   → finalize
finalize (JsonOutputParser) → END
```

- **No regex routing**: checkpoint interpretation is done by the LLM via system prompt.
- **JsonOutputParser**: finalize node enforces valid `enter_digits` / `speak_text` JSON.
- **InMemorySaver**: per-session `thread_id` preserves message history for recall checkpoints.

## Protocol Invariants

1. Reconstruct fragments by timestamp before sending to agent.
2. Outgoing messages are exactly one JSON object.
3. `speak_text` max 256 chars (truncated in `_to_envelope` if needed).
4. Pound key `#` only when prompt requires it (LLM instructed via system prompt).

## Secret Handling

- `NEON_CODE`, `CEREBRAS_API_KEY` in `.env` only.

## Verification

- Unit tests: protocol, tools (no LLM).
- Live E2E: `tests/test_simulator_e2e.py`, `tests/test_live_full.py` (requires `CEREBRAS_API_KEY`).
