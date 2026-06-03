from pydantic import BaseModel


class ChatRequest(BaseModel):
    session_id: str
    user_id: str
    message: str


class ChatResponse(BaseModel):
    session_id: str
    response: str
    session_reset: bool = False


class HistoryItem(BaseModel):
    role: str
    content: str


class SessionHistory(BaseModel):
    session_id: str
    messages: list[HistoryItem]
