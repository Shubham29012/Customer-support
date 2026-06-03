import asyncio
import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from agent.graph import agent_graph
from config import settings

router = APIRouter()
logger = logging.getLogger(__name__)


@router.websocket("/ws/{session_id}")
async def websocket_chat(ws: WebSocket, session_id: str, user_id: str = ""):
    """
    WebSocket chat endpoint.

    Message types the client can send:
      {"type": "ping"}                                    → server replies {"type": "pong"}
      {"type": "message", "message": "...", "user_id": "..."}  → server replies with AI response

    Message types the server sends:
      {"type": "pong"}
      {"type": "message", "session_id": "...", "response": "...", "session_reset": bool}
      {"type": "session_timeout", "message": "..."}     → connection closed after this

    The connection is automatically closed (code 1000) if no message is received
    for INACTIVITY_TIMEOUT seconds (default 300 s / 5 min).
    The client should send {"type": "ping"} every ~60 s to keep the session alive.
    """
    await ws.accept()
    logger.info("WebSocket connected: session=%s user=%s", session_id, user_id)

    try:
        while True:
            try:
                data = await asyncio.wait_for(
                    ws.receive_json(),
                    timeout=float(settings.INACTIVITY_TIMEOUT),
                )
            except asyncio.TimeoutError:
                await ws.send_json({
                    "type": "session_timeout",
                    "message": "Session closed due to inactivity. Send a new message to start fresh.",
                })
                await ws.close(code=1000)
                logger.info("WebSocket timed out: session=%s", session_id)
                return

            msg_type = data.get("type", "message")

            if msg_type == "ping":
                await ws.send_json({"type": "pong"})
                continue

            message = (data.get("message") or "").strip()
            if not message:
                continue

            effective_user_id = user_id or data.get("user_id", "")

            result = await agent_graph.ainvoke({
                "session_id":       session_id,
                "user_id":          effective_user_id,
                "message":          message,
                "history":          [],
                "semantic_context": [],
                "response":         "",
                "session_reset":    False,
            })

            await ws.send_json({
                "type":          "message",
                "session_id":    session_id,
                "response":      result["response"],
                "session_reset": result.get("session_reset", False),
            })

    except WebSocketDisconnect:
        logger.info("WebSocket disconnected: session=%s", session_id)
    except Exception:
        logger.exception("WebSocket error: session=%s", session_id)
