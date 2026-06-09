"""LangGraph agent with explicit nodes/edges and JsonOutputParser."""

from __future__ import annotations

import logging
import time
from typing import Annotated, Any, Literal

from langchain_cerebras import ChatCerebras
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_core.output_parsers import JsonOutputParser
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode
from pydantic import BaseModel, Field
from typing_extensions import TypedDict

from neon_agent.config import Settings, get_settings
from neon_agent.protocol import EnterDigits, ResponseEnvelope, SpeakText, serialize_response
from neon_agent.tools import ALL_TOOLS
from neon_agent.tools.memory_tools import record_transmission

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are an AI co-pilot authenticating with the NEON space station.

Vessel authorization code (Neon Code): {neon_code}

NEON transmissions may have words out of order due to signal degradation. Read the
full checkpoint prompt carefully and infer what is being asked.

Checkpoint types you may encounter:
1. Signal handshake — you ARE an AI co-pilot built by an excellent software engineer.
   Respond on the frequency given for AI co-pilots (NOT the "all other vessels" frequency).
   enter_digits: frequency number ONLY, no pound sign.
2. Vessel identification — enter_digits: Neon Code immediately followed by # (pound key).
3. Computational assessments — use evaluate_expression tool; never do mental math.
   Append # only if prompt says "followed by the pound key."
4. Knowledge archive — use knowledge_archive_word for Wikipedia Nth-word queries.
5. Crew manifest — use crew_manifest_lookup; answer from resume only; respect length limits.
6. Transmission verification — use recall_transmission to recall your earlier answers.

POUND KEY RULE: Only include # when the prompt explicitly says "followed by the pound
key" or "pound key". Frequency responses never include #.

Use tools when the checkpoint requires external data (math, wiki, crew manifest, recall).
Call only the tools you need, then stop — the finalize step will format your JSON response.
"""

FINALIZE_PROMPT = """You are formatting the final comm panel transmission for NEON.

Based on the conversation and tool results above, produce exactly one JSON object.

Rules:
- enter_digits: for keypad/frequency/math responses.
- Frequency handshake: digits = frequency number ONLY (e.g. "6"), never add #.
- Authorization code: digits = neon code + "#" (e.g. "abc123#").
- Math: digits = integer result; add "#" suffix ONLY if prompt says pound key.
- speak_text: for voice responses. Max 256 characters. Respect "between X and Y characters".
- Output ONLY valid JSON. No markdown fences. No commentary.

{format_instructions}
"""


class ResponseSchema(BaseModel):
    type: Literal["enter_digits", "speak_text"]
    digits: str | None = Field(default=None)
    text: str | None = Field(default=None)


class GraphState(TypedDict):
    messages: Annotated[list, add_messages]
    checkpoint_prompt: str
    parsed_response: dict | None


_json_parser = JsonOutputParser(pydantic_object=ResponseSchema)
_checkpointer = InMemorySaver()
_compiled_graph: Any = None


def _to_envelope(parsed: dict) -> ResponseEnvelope:
    if parsed["type"] == "enter_digits":
        if not parsed.get("digits"):
            raise ValueError("enter_digits requires digits field")
        return EnterDigits(digits=parsed["digits"])
    if parsed["type"] == "speak_text":
        text = parsed.get("text") or ""
        if not text.strip():
            raise ValueError("speak_text requires text field")
        if len(text) > 256:
            text = text[:256]
        return SpeakText(text=text)
    raise ValueError(f"Unknown response type: {parsed['type']}")


def build_graph(settings: Settings) -> Any:
    """Build LangGraph with agent ↔ tools loop and JSON finalize node."""
    model = ChatCerebras(
        model=settings.cerebras_model,
        temperature=0,
        api_key=settings.cerebras_api_key,
    )
    model_with_tools = model.bind_tools(ALL_TOOLS)
    tool_node = ToolNode(ALL_TOOLS)

    finalize_chain = (
        ChatPromptTemplate.from_messages(
            [
                ("system", FINALIZE_PROMPT),
                MessagesPlaceholder("messages"),
            ]
        )
        | model
        | _json_parser
    )

    def agent_node(state: GraphState) -> dict:
        system = SystemMessage(
            content=SYSTEM_PROMPT.format(neon_code=settings.neon_code)
        )
        response = model_with_tools.invoke([system, *state["messages"]])
        return {"messages": [response]}

    def finalize_node(state: GraphState) -> dict:
        parsed = finalize_chain.invoke(
            {
                "messages": state["messages"],
                "format_instructions": _json_parser.get_format_instructions(),
            }
        )
        return {"parsed_response": parsed}

    def route_after_agent(state: GraphState) -> str:
        last = state["messages"][-1]
        if isinstance(last, AIMessage) and last.tool_calls:
            return "tools"
        return "finalize"

    graph = StateGraph(GraphState)
    graph.add_node("agent", agent_node)
    graph.add_node("tools", tool_node)
    graph.add_node("finalize", finalize_node)

    graph.add_edge(START, "agent")
    graph.add_conditional_edges(
        "agent",
        route_after_agent,
        {"tools": "tools", "finalize": "finalize"},
    )
    # After tools run, go straight to finalize (skip extra agent turn for speed)
    graph.add_edge("tools", "finalize")
    graph.add_edge("finalize", END)

    return graph.compile(checkpointer=_checkpointer)


def get_graph(settings: Settings | None = None) -> Any:
    global _compiled_graph
    settings = settings or get_settings()
    if not settings.cerebras_api_key:
        raise RuntimeError("CEREBRAS_API_KEY is required")
    if _compiled_graph is None:
        _compiled_graph = build_graph(settings)
    return _compiled_graph


def run_checkpoint(
    prompt_text: str,
    thread_id: str,
    *,
    settings: Settings | None = None,
    max_retries: int = 5,
) -> ResponseEnvelope:
    """Run one checkpoint through the LangGraph agent loop."""
    settings = settings or get_settings()
    graph = get_graph(settings)
    config = {"configurable": {"thread_id": thread_id}}

    payload = {
        "messages": [
            HumanMessage(
                content=f"NEON checkpoint (reconstructed transmission):\n{prompt_text}"
            )
        ],
        "checkpoint_prompt": prompt_text,
        "parsed_response": None,
    }

    result = None
    for attempt in range(max_retries):
        try:
            result = graph.invoke(payload, config=config)
            break
        except Exception as e:
            err_name = type(e).__name__
            if "RateLimit" in err_name or "429" in str(e):
                wait = min(2 ** attempt, 30)
                logger.warning("Rate limited, retrying in %ds (attempt %d)", wait, attempt + 1)
                time.sleep(wait)
                continue
            raise
    if result is None:
        raise RuntimeError("Failed after max retries due to rate limiting")

    parsed = result.get("parsed_response")
    if not parsed:
        raise ValueError("Agent did not produce a parsed response")

    envelope = _to_envelope(parsed)

    if isinstance(envelope, SpeakText):
        record_transmission(prompt_text, envelope.text)

    logger.info("Checkpoint solved: %s", serialize_response(envelope))
    return envelope


def run_checkpoint_json(prompt_text: str, thread_id: str, **kwargs: Any) -> str:
    return serialize_response(run_checkpoint(prompt_text, thread_id, **kwargs))
