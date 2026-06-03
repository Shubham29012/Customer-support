from fastapi import APIRouter, Request

from agent.graph import agent_graph
from config import settings
from memory.session_memory import session_memory
from models.schemas import ChatRequest, ChatResponse, HistoryItem, SessionHistory
from rate_limit import limiter

router = APIRouter()


@router.post("/chat", response_model=ChatResponse)
@limiter.limit(settings.RATE_LIMIT_CHAT)
async def chat(request: Request, req: ChatRequest):
    result = await agent_graph.ainvoke({
        "session_id":       req.session_id,
        "user_id":          req.user_id,
        "message":          req.message,
        "history":          [],
        "semantic_context": [],
        "response":         "",
        "session_reset":    False,
    })
    return ChatResponse(
        session_id=req.session_id,
        response=result["response"],
        session_reset=result.get("session_reset", False),
    )


@router.get("/history/{session_id}", response_model=SessionHistory)
async def get_history(session_id: str):
    messages = await session_memory.get_history(session_id)
    return SessionHistory(
        session_id=session_id,
        messages=[HistoryItem(**m) for m in messages],
    )


@router.delete("/session/{session_id}")
async def clear_session(session_id: str):
    await session_memory.clear_session(session_id)
    return {"status": "cleared", "session_id": session_id}
