"""
Tests for the sliding context window — the core fix for hallucination past turn 5-6.

The rule: only the last MAX_CONTEXT_TURNS turns (default 6) are sent to the LLM
per request, regardless of how many are stored in Redis.
"""

from unittest.mock import AsyncMock

from config import settings


def _build_history(n_turns: int) -> list[dict]:
    history = []
    for i in range(n_turns):
        history.extend([
            {"role": "human", "content": f"Question {i}"},
            {"role": "ai",    "content": f"Answer {i}"},
        ])
    return history


def test_long_history_is_trimmed(client, mock_llm, mock_redis, monkeypatch):
    """15-turn history must be cut down to MAX_CONTEXT_TURNS before LLM call."""
    monkeypatch.setattr(mock_redis, "get_history",
                        AsyncMock(return_value=_build_history(15)))

    resp = client.post("/api/v1/chat", json={
        "session_id": "s1", "user_id": "u1", "message": "New question"
    })
    assert resp.status_code == 200

    messages_sent = mock_llm.ainvoke.call_args.args[0]
    # 1 system + (MAX_CONTEXT_TURNS * 2) history + 1 new user msg
    max_allowed = 1 + settings.MAX_CONTEXT_TURNS * 2 + 1
    assert len(messages_sent) <= max_allowed, (
        f"LLM received {len(messages_sent)} messages — expected ≤ {max_allowed}. "
        "Sliding window not applied correctly."
    )


def test_short_history_is_not_trimmed(client, mock_llm, mock_redis, monkeypatch):
    """3-turn history is within the window and must be passed in full."""
    history = _build_history(3)
    monkeypatch.setattr(mock_redis, "get_history", AsyncMock(return_value=history))

    resp = client.post("/api/v1/chat", json={
        "session_id": "s1", "user_id": "u1", "message": "One more question"
    })
    assert resp.status_code == 200

    messages_sent = mock_llm.ainvoke.call_args.args[0]
    # 1 system + 6 history messages + 1 new user = 8
    assert len(messages_sent) == 1 + len(history) + 1


def test_empty_history_works(client, mock_llm):
    """First ever message in a session (no history) must not crash."""
    resp = client.post("/api/v1/chat", json={
        "session_id": "brand-new", "user_id": "u1", "message": "Hello"
    })
    assert resp.status_code == 200
    messages_sent = mock_llm.ainvoke.call_args.args[0]
    # 1 system + 1 new user = 2
    assert len(messages_sent) == 2


def test_exactly_at_window_limit(client, mock_llm, mock_redis, monkeypatch):
    """History exactly at MAX_CONTEXT_TURNS must not be trimmed."""
    history = _build_history(settings.MAX_CONTEXT_TURNS)
    monkeypatch.setattr(mock_redis, "get_history", AsyncMock(return_value=history))

    client.post("/api/v1/chat", json={
        "session_id": "s1", "user_id": "u1", "message": "Edge case"
    })
    messages_sent = mock_llm.ainvoke.call_args.args[0]
    # Should not be trimmed
    assert len(messages_sent) == 1 + len(history) + 1


def test_semantic_context_in_system_prompt(client, mock_llm, mock_mongo, monkeypatch):
    """Past similar interactions must appear in the system prompt content."""
    past = [{"user_message": "How to reset?", "bot_response": "Click Settings > Reset."}]
    monkeypatch.setattr(mock_mongo, "search_similar", AsyncMock(return_value=past))

    client.post("/api/v1/chat", json={
        "session_id": "s1", "user_id": "u1", "message": "Help with reset"
    })

    system_msg = mock_llm.ainvoke.call_args.args[0][0]
    assert "How to reset?" in system_msg.content
    assert "Click Settings > Reset." in system_msg.content


def test_no_semantic_context_gives_base_prompt(client, mock_llm):
    """When there are no past interactions the system prompt must still be valid."""
    client.post("/api/v1/chat", json={
        "session_id": "s1", "user_id": "u1", "message": "Hi"
    })
    system_msg = mock_llm.ainvoke.call_args.args[0][0]
    assert "customer support" in system_msg.content.lower()
    assert "never fabricate" in system_msg.content.lower()
