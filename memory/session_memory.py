import asyncio
import logging
import time

from config import settings

logger = logging.getLogger(__name__)


class SessionMemory:
    """
    Zero-cost in-process session store — replaces Redis.
    Sessions are held in RAM; no external service required.
    Data is lost on process restart, which is acceptable for short-lived
    customer-support sessions (inactivity timeout is 5 minutes anyway).
    """

    def __init__(self):
        self._sessions: dict[str, list[dict]] = {}
        self._last_active: dict[str, float] = {}
        self._lock = asyncio.Lock()

    async def get_history(self, session_id: str) -> list[dict]:
        """Plain history fetch — used by GET /history, no timeout side-effects."""
        async with self._lock:
            return list(self._sessions.get(session_id, []))

    async def get_history_with_timeout_check(self, session_id: str) -> tuple[list[dict], bool]:
        """
        Used by the agent graph on every chat request.
        Returns (history, session_was_reset).
        If the session exists but has been idle longer than INACTIVITY_TIMEOUT,
        the history is cleared and ([], True) is returned so the LLM starts fresh.
        """
        async with self._lock:
            now = time.monotonic()
            last = self._last_active.get(session_id)
            session_exists = session_id in self._sessions

            if session_exists and last is not None:
                if now - last > settings.INACTIVITY_TIMEOUT:
                    del self._sessions[session_id]
                    del self._last_active[session_id]
                    logger.info("Session %s timed out after inactivity; history cleared.", session_id)
                    return [], True

            return list(self._sessions.get(session_id, [])), False

    async def append_messages(self, session_id: str, messages: list[dict]) -> None:
        async with self._lock:
            history = list(self._sessions.get(session_id, []))
            history.extend(messages)
            if len(history) > settings.MAX_SESSION_MESSAGES:
                history = history[-settings.MAX_SESSION_MESSAGES:]
            self._sessions[session_id] = history
            self._last_active[session_id] = time.monotonic()

    async def clear_session(self, session_id: str) -> None:
        async with self._lock:
            self._sessions.pop(session_id, None)
            self._last_active.pop(session_id, None)

    async def close(self) -> None:
        pass


session_memory = SessionMemory()
