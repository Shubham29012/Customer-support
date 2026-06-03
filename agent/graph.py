import asyncio
from typing import TypedDict

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_groq import ChatGroq
from langgraph.graph import END, START, StateGraph

from config import settings
from memory.mongo_memory import mongo_memory
from memory.session_memory import session_memory

# Singleton — created once at startup, reused for every request
_llm = ChatGroq(
    model="llama-3.1-8b-instant",
    groq_api_key=settings.GROQ_API_KEY,
    temperature=0.1,
)


class AgentState(TypedDict):
    session_id: str
    user_id: str
    message: str
    history: list[dict]           # from in-memory store (current session turns)
    semantic_context: list[dict]  # from MongoDB (past similar exchanges)
    response: str
    session_reset: bool           # True when session was cleared due to inactivity


# ── Node 1: load context from both memory layers in parallel ──────────────────

async def retrieve_node(state: AgentState) -> dict:
    (history, session_reset), semantic_context = await asyncio.gather(
        session_memory.get_history_with_timeout_check(state["session_id"]),
        mongo_memory.search_similar(state["message"], state["user_id"]),
    )
    return {"history": history, "semantic_context": semantic_context, "session_reset": session_reset}


# ── Node 2: build prompt and call LLM ────────────────────────────────────────

async def respond_node(state: AgentState) -> dict:
    messages = [SystemMessage(content=_build_system_prompt(state["semantic_context"]))]

    # Sliding window: only last MAX_CONTEXT_TURNS turns sent to the LLM.
    # Prevents hallucination that grows with unbounded context length.
    history = state["history"]
    window = settings.MAX_CONTEXT_TURNS * 2  # 2 messages per turn (human + ai)
    if len(history) > window:
        history = history[-window:]

    for turn in history:
        if turn["role"] == "human":
            messages.append(HumanMessage(content=turn["content"]))
        else:
            messages.append(AIMessage(content=turn["content"]))

    messages.append(HumanMessage(content=state["message"]))

    ai_msg = await _llm.ainvoke(messages)
    return {"response": ai_msg.content}


def _build_system_prompt(semantic_context: list[dict]) -> str:
    base = (
        "You are a helpful, empathetic customer support agent. "
        "Be concise and solution-focused. "
        "IMPORTANT: Only use information that is explicitly provided in this conversation "
        "or the past interactions listed below. "
        "If you are unsure or lack information, say so clearly — never fabricate facts, "
        "order details, account information, or policies."
    )
    if not semantic_context:
        return base

    past = "\n\nRelevant past interactions with this user:\n"
    for ctx in semantic_context:
        past += f"  User: {ctx['user_message']}\n  You: {ctx['bot_response']}\n\n"
    return base + past


# ── Node 3: save to in-memory store (session) + MongoDB (long-term) in parallel

async def memorize_node(state: AgentState) -> dict:
    await asyncio.gather(
        session_memory.append_messages(state["session_id"], [
            {"role": "human", "content": state["message"]},
            {"role": "ai",    "content": state["response"]},
        ]),
        mongo_memory.save_exchange(
            session_id=state["session_id"],
            user_id=state["user_id"],
            user_message=state["message"],
            bot_response=state["response"],
        ),
    )
    return {}


# ── Compile graph ─────────────────────────────────────────────────────────────

def _build_graph():
    g = StateGraph(AgentState)
    g.add_node("retrieve", retrieve_node)
    g.add_node("respond",  respond_node)
    g.add_node("memorize", memorize_node)
    g.add_edge(START,      "retrieve")
    g.add_edge("retrieve", "respond")
    g.add_edge("respond",  "memorize")
    g.add_edge("memorize", END)
    return g.compile()


agent_graph = _build_graph()
