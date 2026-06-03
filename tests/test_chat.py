from unittest.mock import AsyncMock


def test_chat_returns_response(client):
    resp = client.post("/api/v1/chat", json={
        "session_id": "sess1",
        "user_id":    "user1",
        "message":    "Hello",
    })
    assert resp.status_code == 200
    data = resp.json()
    assert data["session_id"] == "sess1"
    assert data["response"] == "Mock LLM response"


def test_chat_missing_session_id_returns_422(client):
    resp = client.post("/api/v1/chat", json={
        "user_id": "user1",
        "message": "Hello",
    })
    assert resp.status_code == 422


def test_chat_missing_user_id_returns_422(client):
    resp = client.post("/api/v1/chat", json={
        "session_id": "sess1",
        "message":    "Hello",
    })
    assert resp.status_code == 422


def test_chat_missing_message_returns_422(client):
    resp = client.post("/api/v1/chat", json={
        "session_id": "sess1",
        "user_id":    "user1",
    })
    assert resp.status_code == 422


def test_get_history_empty_session(client):
    resp = client.get("/api/v1/history/unknown-session")
    assert resp.status_code == 200
    data = resp.json()
    assert data["session_id"] == "unknown-session"
    assert data["messages"] == []


def test_get_history_with_messages(client, mock_session, monkeypatch):
    monkeypatch.setattr(mock_session, "get_history", AsyncMock(return_value=[
        {"role": "human", "content": "Hi"},
        {"role": "ai",    "content": "Hello! How can I help?"},
    ]))
    resp = client.get("/api/v1/history/sess1")
    assert resp.status_code == 200
    msgs = resp.json()["messages"]
    assert len(msgs) == 2
    assert msgs[0]["role"] == "human"
    assert msgs[1]["role"] == "ai"


def test_clear_session(client, mock_session):
    resp = client.delete("/api/v1/session/sess1")
    assert resp.status_code == 200
    assert resp.json() == {"status": "cleared", "session_id": "sess1"}
    mock_session.clear_session.assert_awaited_once_with("sess1")


def test_chat_saves_to_memory(client, mock_session, mock_mongo):
    client.post("/api/v1/chat", json={
        "session_id": "sess1",
        "user_id":    "user1",
        "message":    "Remember this",
    })
    mock_session.append_messages.assert_awaited_once()
    mock_mongo.save_exchange.assert_awaited_once()
