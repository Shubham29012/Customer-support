import json
import logging

import redis.asyncio as aioredis
from redis.exceptions import ConnectionError, RedisError

from config import settings

logger = logging.getLogger(__name__)


class RedisMemory:
    def __init__(self):
        self._client: aioredis.Redis | None = None

    def _is_configured(self) -> bool:
        return bool(settings.REDIS_HOST)

    async def _get_client(self) -> aioredis.Redis:
        if self._client is None:
            self._client = aioredis.from_url(settings.REDIS_URL, decode_responses=True)
        return self._client

    async def get_history(self, session_id: str) -> list[dict]:
        """Used by the GET /history endpoint — no timeout side-effects."""
        if not self._is_configured():
            return []
        try:
            client = await self._get_client()
            raw = await client.get(f"session:{session_id}")
            return json.loads(raw) if raw else []
        except (ConnectionError, RedisError, OSError) as e:
            logger.warning("Redis unavailable, returning empty history: %s", e)
            return []

    async def get_history_with_timeout_check(self, session_id: str) -> tuple[list[dict], bool]:
        """
        Used by the agent graph on each chat request.
        Returns (history, session_was_reset).
        If the last_active key has expired while the session key still exists,
        the session is considered timed out: history is cleared and ([], True) is returned.
        """
        if not self._is_configured():
            return [], False
        try:
            client = await self._get_client()
            session_key = f"session:{session_id}"
            active_key = f"last_active:{session_id}"

            session_exists = await client.exists(session_key)
            is_active = await client.exists(active_key)

            if session_exists and not is_active:
                # User was inactive longer than INACTIVITY_TIMEOUT — wipe context
                await client.delete(session_key)
                logger.info("Session %s timed out; history cleared.", session_id)
                return [], True

            raw = await client.get(session_key)
            return json.loads(raw) if raw else [], False
        except (ConnectionError, RedisError, OSError) as e:
            logger.warning("Redis unavailable, returning empty history: %s", e)
            return [], False

    async def append_messages(self, session_id: str, messages: list[dict]) -> None:
        if not self._is_configured():
            return
        try:
            client = await self._get_client()
            key = f"session:{session_id}"
            history = await self.get_history(session_id)
            history.extend(messages)
            if len(history) > settings.MAX_REDIS_MESSAGES:
                history = history[-settings.MAX_REDIS_MESSAGES:]
            await client.setex(key, settings.REDIS_SESSION_TTL, json.dumps(history))
            # Slide the inactivity window forward on every message
            await client.setex(f"last_active:{session_id}", settings.INACTIVITY_TIMEOUT, "1")
        except (ConnectionError, RedisError, OSError) as e:
            logger.warning("Redis unavailable, session not saved: %s", e)

    async def clear_session(self, session_id: str) -> None:
        if not self._is_configured():
            return
        try:
            client = await self._get_client()
            await client.delete(f"session:{session_id}", f"last_active:{session_id}")
        except (ConnectionError, RedisError, OSError) as e:
            logger.warning("Redis unavailable, could not clear session: %s", e)

    async def close(self) -> None:
        if self._client:
            await self._client.aclose()


redis_memory = RedisMemory()
