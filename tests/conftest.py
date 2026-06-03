import os

# Must be set BEFORE any app module is imported — pydantic-settings reads env at import time.
os.environ.setdefault("GROQ_API_KEY", "test-groq-key")
os.environ.setdefault("MONGO_URI",    "mongodb://localhost:27017")

import pytest
from fastapi.testclient import TestClient
from unittest.mock import AsyncMock, MagicMock


@pytest.fixture
def mock_llm(monkeypatch):
    """Replace the module-level _llm so no real Groq API calls are made."""
    import agent.graph as graph_module
    mock = MagicMock()
    mock.ainvoke = AsyncMock(return_value=MagicMock(content="Mock LLM response"))
    monkeypatch.setattr(graph_module, "_llm", mock)
    return mock


@pytest.fixture
def mock_session(monkeypatch):
    """Patch SessionMemory methods — no real session store needed."""
    from memory.session_memory import session_memory
    monkeypatch.setattr(session_memory, "get_history",                    AsyncMock(return_value=[]))
    monkeypatch.setattr(session_memory, "get_history_with_timeout_check", AsyncMock(return_value=([], False)))
    monkeypatch.setattr(session_memory, "append_messages",                AsyncMock(return_value=None))
    monkeypatch.setattr(session_memory, "clear_session",                  AsyncMock(return_value=None))
    monkeypatch.setattr(session_memory, "close",                          AsyncMock(return_value=None))
    return session_memory


@pytest.fixture
def mock_mongo(monkeypatch):
    """Patch MongoMemory methods — no real MongoDB connection needed."""
    from memory.mongo_memory import mongo_memory
    monkeypatch.setattr(mongo_memory, "search_similar", AsyncMock(return_value=[]))
    monkeypatch.setattr(mongo_memory, "save_exchange",  AsyncMock(return_value=None))
    monkeypatch.setattr(mongo_memory, "warmup",         MagicMock(return_value=None))
    monkeypatch.setattr(mongo_memory, "close",          MagicMock(return_value=None))
    return mongo_memory


@pytest.fixture
def client(mock_llm, mock_session, mock_mongo):
    """Full TestClient with all external services mocked."""
    from main import app
    with TestClient(app) as c:
        yield c
