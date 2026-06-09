# NEON WebSocket Agent

AI co-pilot that authenticates with [Neon Health's Nerdsnipe challenge](https://neonhealth.software/agent-puzzle/challenge) over WebSocket. Built with **LangGraph**, **LangChain**, and **Cerebras**.

## How it works

NEON sends fragmented, timestamped signal bursts. The agent:

1. Reconstructs each transmission (sort fragments by timestamp, join words)
2. Runs a LangGraph loop: **agent → tools → finalize**
3. Uses tools for math, Wikipedia lookups, crew manifest, and transmission recall
4. Emits a single JSON response per checkpoint (`enter_digits` or `speak_text`)

```
START → agent (Cerebras + tools)
          ├─ tool_calls? → tools → finalize
          └─ no tools   → finalize
finalize (JsonOutputParser) → END
```

## Setup

```bash
python -m venv .venv
.venv\Scripts\activate   # Windows
pip install -r requirements.txt
cp .env.example .env     # then fill in your keys
```

### Environment variables

| Variable | Description |
|----------|-------------|
| `CEREBRAS_API_KEY` | Cerebras API key |
| `CEREBRAS_MODEL` | Model name (e.g. `gpt-oss-120b`) |
| `NEON_WS_URL` | WebSocket endpoint (default provided) |
| `NEON_CODE` | Your vessel authorization code from Neon |
| `CREW_MANIFEST_PATH` | Path to resume/crew manifest |

## Usage

```bash
# Live authentication against NEON
python -m neon_agent.main --live

# Offline dry-run against local simulator
python -m neon_agent.main --dry-run
```

## Tests

```bash
# Unit tests (no network)
pytest tests/ -m "not live"

# Live E2E (requires CEREBRAS_API_KEY + NEON_CODE)
pytest tests/ -m live
```

## Project structure

```
neon_agent/
  agent.py       # LangGraph nodes/edges + JsonOutputParser
  main.py        # WebSocket client CLI
  protocol.py    # Fragment reconstruction + response envelopes
  simulator.py   # Offline NEON mock
  tools/         # math, wiki, crew manifest, recall
docs/
  architecture_map.md
  contracts/neon_auth_protocol.md
tests/
```

## License

MIT
