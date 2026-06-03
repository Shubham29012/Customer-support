"""
Long-term semantic memory backed by MongoDB Atlas Vector Search.

ONE-TIME SETUP — create the vector search index in Atlas UI:
  Database → Browse Collections → Search → Create Search Index
  Choose "JSON Editor", collection: conversation_history, paste:

  {
    "fields": [{
      "type": "vector",
      "path": "embedding",
      "numDimensions": 384,
      "similarity": "cosine"
    }]
  }

  Name it "vector_index". That's it — searches work automatically after this.
"""

import asyncio
from datetime import datetime, timezone

from fastembed import TextEmbedding
from motor.motor_asyncio import AsyncIOMotorClient

from config import settings

# Loaded once on first call (~130 MB ONNX model, cached to disk after first download)
_embedder: TextEmbedding | None = None


def _get_embedder() -> TextEmbedding:
    global _embedder
    if _embedder is None:
        _embedder = TextEmbedding("BAAI/bge-small-en-v1.5")
    return _embedder


async def _embed(text: str) -> list[float]:
    loop = asyncio.get_event_loop()
    embedder = _get_embedder()
    result = await loop.run_in_executor(None, lambda: list(embedder.embed([text])))
    return result[0].tolist()


class MongoMemory:
    def __init__(self):
        self._client: AsyncIOMotorClient | None = None

    def _collection(self):
        if self._client is None:
            self._client = AsyncIOMotorClient(settings.MONGO_URI)
        return self._client[settings.MONGO_DB_NAME]["conversation_history"]

    async def save_exchange(
        self,
        session_id: str,
        user_id: str,
        user_message: str,
        bot_response: str,
    ) -> None:
        embedding = await _embed(user_message)
        await self._collection().insert_one({
            "session_id": session_id,
            "user_id": user_id,
            "user_message": user_message,
            "bot_response": bot_response,
            "embedding": embedding,
            "timestamp": datetime.now(timezone.utc),
        })

    async def search_similar(
        self,
        query: str,
        user_id: str,
        limit: int | None = None,
    ) -> list[dict]:
        limit = limit or settings.SEMANTIC_SEARCH_LIMIT
        query_embedding = await _embed(query)
        pipeline = [
            {
                "$vectorSearch": {
                    "index": "vector_index",
                    "path": "embedding",
                    "queryVector": query_embedding,
                    "numCandidates": 50,
                    "limit": limit,
                    "filter": {"user_id": user_id},
                }
            },
            {
                "$project": {
                    "_id": 0,
                    "user_message": 1,
                    "bot_response": 1,
                    "score": {"$meta": "vectorSearchScore"},
                }
            },
        ]
        try:
            cursor = self._collection().aggregate(pipeline)
            return await cursor.to_list(length=limit)
        except Exception:
            # Graceful fallback if vector index not yet set up
            return []

    def warmup(self) -> None:
        """Call at startup to load the embedding model before the first request."""
        _get_embedder()

    def close(self) -> None:
        if self._client:
            self._client.close()


mongo_memory = MongoMemory()
