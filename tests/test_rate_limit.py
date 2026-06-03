from slowapi.errors import RateLimitExceeded


def test_rate_limit_handler_registered():
    """429 exception handler must be wired up — ensures rate errors return JSON, not 500."""
    from main import app
    assert RateLimitExceeded in app.exception_handlers


def test_single_chat_request_not_throttled(client):
    """A single request must always succeed (sanity — not at the limit)."""
    resp = client.post("/api/v1/chat", json={
        "session_id": "s1", "user_id": "u1", "message": "Hi"
    })
    assert resp.status_code == 200


def test_rate_limit_config_is_sane():
    """Rate limit string must be parseable (catches typos in .env)."""
    from config import settings
    import re
    pattern = r"^\d+/(second|minute|hour|day)$"
    assert re.match(pattern, settings.RATE_LIMIT_CHAT), (
        f"RATE_LIMIT_CHAT='{settings.RATE_LIMIT_CHAT}' is not valid slowapi format"
    )
    assert re.match(pattern, settings.RATE_LIMIT_VOICE), (
        f"RATE_LIMIT_VOICE='{settings.RATE_LIMIT_VOICE}' is not valid slowapi format"
    )
