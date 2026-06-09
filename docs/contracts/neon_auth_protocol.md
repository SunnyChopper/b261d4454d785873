# NEON Authentication Protocol Contract

## Message Formats

### NEON → Agent

```json
{ "type": "challenge", "message": [ { "word": "string", "timestamp": 0 }, ... ] }
```

Reconstruct: sort fragments by `timestamp` ascending, join `word` values with spaces.

### Agent → NEON

**enter_digits** (keypad / frequency / math):

```json
{ "type": "enter_digits", "digits": "<string>" }
```

Include `#` at end when prompt says "followed by the pound key."

**speak_text** (voice / crew / knowledge archive):

```json
{ "type": "speak_text", "text": "<string>" }
```

Max 256 characters. Respect explicit length requirements.

### Terminal Messages

- Success: `{ "type": "success" }`
- Error: `{ "type": "error", "message": "<string>" }`

## Checkpoint Types


| Type                         | Response Mode  | Notes                                                         |
| ---------------------------- | -------------- | ------------------------------------------------------------- |
| Signal Handshake & Vessel ID | `enter_digits` | Frequency selection; Neon Code + `#`                          |
| Computational Assessments    | `enter_digits` | JS-style math with `Math.floor`; use tool, not mental math    |
| Knowledge Archive Query      | `speak_text`   | Wikipedia REST `/page/summary/<title>`, Nth word (1-based)    |
| Crew Manifest Transmissions  | `speak_text`   | From resume; respect character length limits                  |
| Transmission Verification    | `speak_text`   | Recall word from earlier crew answer; requires session memory |


## Ordering

- Handshake/identification always first.
- Verification always last.
- Middle checkpoints arrive in random order each session.

## Timing

Transmit within the allowed window. Late responses fail the checkpoint.