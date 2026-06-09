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

## Memory: how the agent recalls exact words

The final checkpoint — **Transmission verification** — asks the co-pilot to speak a specific word from an earlier `speak_text` answer (e.g. *"Speak the 10th word of that transmission"*). Getting this right requires remembering the **exact text that was sent**, not a paraphrase. The agent uses two complementary memory layers:

### 1. LangGraph conversation history (`InMemorySaver`)

Each live session gets a stable `thread_id` (a UUID generated in `main.py`). The LangGraph graph is compiled with `InMemorySaver`, so every checkpoint appends to the same message thread:

- **HumanMessage** — the reconstructed NEON prompt
- **AIMessage** — the model's reasoning and tool-call requests
- **ToolMessage** — results returned by tools

This gives the LLM conversational context across the full authentication sequence. It can see what was discussed earlier, but it does not by itself guarantee character-for-character recall of a prior answer.

### 2. Transmission history store (`record_transmission` / `recall_transmission`)

For deterministic, exact-word recall, every `speak_text` response is logged **at send time** in `neon_agent/tools/memory_tools.py`:

```python
# After each speak_text checkpoint is solved:
record_transmission(prompt_text, envelope.text)
```

This appends an entry to an ordered in-session list:

```python
{"prompt": "<the NEON prompt>", "text": "<the exact string sent to NEON>"}
```

When the verification checkpoint arrives, the LLM calls the `recall_transmission` tool with 1-based indices:

```python
recall_transmission(transmission_number=3, word_position=10)
```

The tool then:

1. Looks up the Nth stored `speak_text` transmission (1-based)
2. Splits that exact stored string on whitespace
3. Returns the word at the requested position (1-based), stripping trailing punctuation

So if the agent previously sent:

> *"Led the Fintech Ledger Integration at Gravie, designing an event-driven ledger abstraction…"*

and NEON asks for the **10th word**, `recall_transmission` returns `"event-driven"` (or `"event‑driven"` depending on tokenization) — pulled from the **literal text that was transmitted**, not regenerated from the resume.

The transmission list is cleared at the start of each session (`clear_transmission_history()` in `main.py`) so a new run starts with a clean slate.

### Why both layers?


| Layer                   | Purpose                                                |
| ----------------------- | ------------------------------------------------------ |
| `InMemorySaver`         | Cross-checkpoint reasoning; tool results; LLM context  |
| `_transmission_history` | Exact-word verification against what was actually sent |


## Tools

The agent binds four LangChain tools. The LLM decides which to call based on the checkpoint prompt — no hard-coded routing.

### `evaluate_expression`

**File:** `neon_agent/tools/math_tools.py`

Evaluates JavaScript-style arithmetic expressions safely via an AST sandbox (no raw `eval` on arbitrary code). Supports `+`, `-`, `*`, `/`, `%`, parentheses, and `Math.floor()`.

**Used for:** Computational assessment checkpoints (orbital decay, shield calibration, life support, etc.)

**Example prompt:** *"Calculate Math.floor((71304 + 97311 + 44796) * 571 / 92) % 7722 and transmit the result followed by the pound key."*

The LLM extracts the expression, calls the tool, and the finalize step formats `{"type": "enter_digits", "digits": "4078#"}`.

### `knowledge_archive_word`

**File:** `neon_agent/tools/wiki_tools.py`

Fetches a Wikipedia article summary via the REST API (`/page/summary/{title}`), tokenizes the extract into words, and returns the Nth word (1-based index).

**Used for:** Knowledge archive query checkpoints

**Example prompt:** *"Speak the 15th word in the entry summary for 'Crab_Nebula'."*

The LLM calls `knowledge_archive_word(title="Crab_Nebula", word_position=15)` and transmits the returned word via `speak_text`.

### `crew_manifest_lookup`

**File:** `neon_agent/tools/crew_tools.py`

Returns the full crew resume/manifest from `CREW_MANIFEST_PATH`. The LLM reads the content and composes a grounded summary that respects length constraints (e.g. *between 64 and 256 characters*).

**Used for:** Crew manifest transmission checkpoints (education, work experience, skills, best project, why grant access, etc.)

**Example prompt:** *"Speak a summary of your crew member's work experience… between 64 and 256 total characters."*

### `recall_transmission`

**File:** `neon_agent/tools/memory_tools.py`

Looks up a specific word from a prior `speak_text` answer stored in the transmission history (see [Memory](#memory-how-the-agent-recalls-exact-words) above).

**Used for:** Transmission verification (always the last checkpoint)

**Example prompt:** *"Earlier you transmitted your crew member's best project. Speak the 10th word of that transmission."*

The LLM maps "best project" to the correct transmission number, calls `recall_transmission`, and sends the returned word.

### Tool flow in the graph

```
Checkpoint prompt
       ↓
   agent node  ──(needs data?)──►  tools node  ──►  finalize node
       │                                                    │
       └────────(no tools needed)───────────────────────────┘
                                                    │
                                          JsonOutputParser
                                                    │
                                          enter_digits / speak_text
```

Checkpoints that only need reasoning (frequency handshake, vessel authorization code) skip tools entirely: `agent → finalize`.

## Setup

```bash
python -m venv .venv
.venv\Scripts\activate   # Windows
pip install -r requirements.txt
cp .env.example .env     # then fill in your keys
```

### Environment variables


| Variable             | Description                              |
| -------------------- | ---------------------------------------- |
| `CEREBRAS_API_KEY`   | Cerebras API key                         |
| `CEREBRAS_MODEL`     | Model name (e.g. `gpt-oss-120b`)         |
| `NEON_WS_URL`        | WebSocket endpoint (default provided)    |
| `NEON_CODE`          | Your vessel authorization code from Neon |
| `CREW_MANIFEST_PATH` | Path to resume/crew manifest             |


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