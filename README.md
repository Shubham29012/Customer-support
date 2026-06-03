# Customer Support AI

A production-ready customer support chatbot with **semantic long-term memory**, **rate limiting**, **voice I/O**, **WebSocket support**, and a **Streamlit testing UI**. Deployed on Render (zero infra cost — no Redis required).

---

## Architecture

```mermaid
flowchart TD
    Client["Client\nStreamlit UI  /  REST API  /  WebSocket"]

    Client -->|"POST /api/v1/chat"| RL["Rate Limiter\nslowapi · 10 req/min per IP"]
    Client -->|"WS /api/v1/ws/{session_id}"| WS["WebSocket Handler\ninactivity timeout · ping/pong"]
    RL --> Retrieve
    WS --> Retrieve

    subgraph LG ["LangGraph — 3-node DAG"]
        direction LR
        Retrieve["retrieve_node\nparallel fetch"] --> Respond["respond_node\nsliding window · last 6 turns"] --> Memorize["memorize_node\nparallel write"]
    end

    Retrieve <-->|"session history\nin-process · zero cost"| Mem["In-Memory Store\nPython dict · asyncio.Lock\n5 min inactivity timeout"]
    Retrieve <-->|"vector search\ncosine · top-3"| Mongo["MongoDB Atlas\nfastembed 384-dim embeddings"]
    Respond  <-->|"llama-3.1-8b-instant"| Groq["Groq API"]
    Memorize -->|"append"| Mem
    Memorize -->|"embed + insert"| Mongo

    Client -->|"POST /api/v1/voice/chat\nmultipart audio"| STT["Groq Whisper\nSTT · free tier"]
    STT --> RL
    Respond -->|"response text"| TTS["Google gTTS\nTTS · no key needed"]
    TTS -->|"MP3 base64"| Client
```

### Memory architecture

```mermaid
flowchart LR
    subgraph Short["Short-term  (per session)"]
        Mem2["In-Memory Store\nPython dict · asyncio.Lock\nmax 16 msgs stored\n6-turn sliding window to LLM\n5 min inactivity reset"]
    end

    subgraph Long["Long-term  (per user)"]
        Mongo2["MongoDB Atlas\nVector Search\nfastembed BAAI/bge-small-en-v1.5\ntop-3 similar past exchanges"]
    end

    Req(["New message"]) --> Short & Long
    Short & Long --> LLM(["LLM prompt"])
```

### WebSocket inactivity timeout

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server

    C->>S: WS connect /api/v1/ws/{session_id}?user_id=xxx
    loop Active conversation
        C->>S: {"type":"message","message":"..."}
        S->>C: {"type":"message","response":"...","session_reset":false}
        Note over C,S: inactivity timer resets on every message
        C->>S: {"type":"ping"}
        S->>C: {"type":"pong"}
    end
    Note over S: no message for 5 min → timeout
    S->>C: {"type":"session_timeout","message":"..."}
    S->>S: close(1000) + clear session history
    Note over C: next connect starts a fresh session
```

---

## Features

| Feature | Detail |
|---|---|
| **LangGraph orchestration** | 3-node DAG: retrieve → respond → memorize |
| **Two-layer memory** | In-memory store (session, 5 min inactivity) + MongoDB vector search (long-term) |
| **Zero-cost session store** | Pure Python dict — no Redis, no external service, no monthly bill |
| **WebSocket support** | `/api/v1/ws/{session_id}` — real-time chat with ping/pong keep-alive |
| **Inactivity timeout** | Session context auto-reset after 5 min idle (REST + WebSocket) |
| **Sliding context window** | Only last 6 turns sent to LLM — prevents hallucination |
| **Anti-hallucination prompt** | Explicit instruction to refuse fabrication |
| **Rate limiting** | 10 req/min (chat), 5 req/min (voice), per IP via slowapi |
| **Voice pipeline** | Groq Whisper STT + Google gTTS — both free tier |
| **Streamlit UI** | Full chat + voice testing UI, health check, session controls |
| **Docker** | Single-command local dev with `docker compose up` |
| **Render deploy** | `render.yaml` included, zero infra cost |

---

## Tech Stack

| Layer | Technology |
|---|---|
| API framework | FastAPI + Uvicorn |
| LLM orchestration | LangGraph 0.2+ |
| LLM | Groq — llama-3.1-8b-instant |
| Session memory | In-process Python dict (zero cost, no external service) |
| Long-term memory | MongoDB Atlas Vector Search |
| Embeddings | fastembed — BAAI/bge-small-en-v1.5 (local, 384-dim) |
| Speech-to-text | Groq Whisper large-v3-turbo |
| Text-to-speech | Google gTTS |
| Rate limiting | slowapi |
| Testing UI | Streamlit |
| Tests | pytest + httpx |
| Deploy | Render (free tier) |

---

## Quick Start

### Option 1 — Local (venv)

```bash
# 1. Clone and create virtual env
python -m venv venv
.\venv\Scripts\Activate.ps1        # Windows PowerShell
# source venv/bin/activate          # Mac / Linux

# 2. Install backend dependencies
pip install -r requirements.txt

# 3. Configure environment
copy .env.example .env             # Windows
# cp .env.example .env             # Mac / Linux
# Edit .env — fill in GROQ_API_KEY and MONGO_URI (no Redis needed!)

# 4. Start the API
uvicorn main:app --reload
# → http://localhost:8000/docs  (Swagger UI)
# → http://localhost:8000/health
# → ws://localhost:8000/api/v1/ws/{session_id}?user_id={user_id}

# 5. (Optional) Start the Streamlit UI in a second terminal
pip install -r requirements-ui.txt
streamlit run streamlit_app.py
# → http://localhost:8501
```

### Option 2 — Docker (recommended for demos)

```bash
# No Redis container needed — sessions are in-process
docker compose up --build
# → http://localhost:8000
```

### Option 3 — Render (production)

1. Push repo to GitHub
2. Create **New Web Service** on [render.com](https://render.com), link the repo
3. Render auto-detects `render.yaml` — fill in `GROQ_API_KEY` and `MONGO_URI` in the dashboard
4. Deploy

---

## API Reference

### REST

#### `POST /api/v1/chat`

```json
// Request
{ "session_id": "abc123", "user_id": "user42", "message": "How do I reset my password?" }

// Response
{ "session_id": "abc123", "response": "To reset your password, go to …", "session_reset": false }
```

`session_reset: true` means the previous session was idle for too long and context was cleared.

#### `GET /api/v1/history/{session_id}`

Returns the current session's message list.

#### `DELETE /api/v1/session/{session_id}`

Clears session history.

#### `POST /api/v1/voice/transcribe`

Accepts an audio file (`multipart/form-data`, field `audio`). Returns `{ "text": "…" }`.

#### `POST /api/v1/voice/speak`

Accepts `text` form field. Returns `{ "audio_base64": "…", "audio_mime_type": "audio/mpeg" }`.

#### `POST /api/v1/voice/chat`

Full pipeline: audio file in → transcript + response text + MP3 base64 out.

```json
{
  "session_id": "abc123",
  "transcript": "How do I reset my password?",
  "response":   "To reset your password, go to …",
  "audio_base64": "<base64-mp3>",
  "audio_mime_type": "audio/mpeg"
}
```

### WebSocket

#### `WS /api/v1/ws/{session_id}?user_id={user_id}`

Connect and send JSON frames:

```jsonc
// Send a message
{ "type": "message", "message": "Hello!" }

// Keep-alive ping (send every ~60s to prevent timeout)
{ "type": "ping" }
```

Receive JSON frames:

```jsonc
// AI response
{ "type": "message", "session_id": "abc123", "response": "Hello! How can I help?", "session_reset": false }

// Keep-alive pong
{ "type": "pong" }

// Inactivity timeout — connection closes after this
{ "type": "session_timeout", "message": "Session closed due to inactivity. Send a new message to start fresh." }
```

---

## Running Tests

```bash
pip install -r requirements-dev.txt
pytest -v
```

```
tests/test_health.py       — health endpoint
tests/test_chat.py         — chat endpoints + memory writes
tests/test_context.py      — sliding window, anti-hallucination prompt
tests/test_rate_limit.py   — 429 handler registration + config validation
```

All tests run with mocked LLM, session store, and MongoDB — **no API keys or running services needed**.

---

## Project Structure

```
Customer-Support/
├── agent/
│   └── graph.py              # LangGraph 3-node DAG + Groq LLM
├── memory/
│   ├── session_memory.py     # Session history — in-process, zero cost
│   └── mongo_memory.py       # Semantic vector search (long-term)
├── models/
│   └── schemas.py            # Pydantic request / response models
├── routers/
│   ├── chat.py               # /chat, /history, /session endpoints
│   ├── voice.py              # /voice/transcribe, /speak, /chat endpoints
│   └── ws.py                 # WebSocket /ws/{session_id}
├── tests/
│   ├── conftest.py           # Fixtures — mocked LLM / session / MongoDB
│   ├── test_health.py
│   ├── test_chat.py
│   ├── test_context.py       # Sliding window tests
│   └── test_rate_limit.py
├── config.py                 # Pydantic-settings — all env vars
├── main.py                   # FastAPI app + rate limiter + lifespan
├── rate_limit.py             # Shared slowapi Limiter instance
├── streamlit_app.py          # Testing UI
├── Dockerfile
├── docker-compose.yml
├── render.yaml
├── requirements.txt
├── requirements-ui.txt
└── requirements-dev.txt
```

---

## Environment Variables

| Variable | Required | Default | Purpose |
|---|---|---|---|
| `GROQ_API_KEY` | ✅ | — | Chat LLM + Whisper STT |
| `MONGO_URI` | ✅ | — | MongoDB Atlas connection string |
| `MONGO_DB_NAME` | | `customer_support` | Database name |
| `INACTIVITY_TIMEOUT` | | `300` | Seconds of idle before session resets |
| `MAX_SESSION_MESSAGES` | | `16` | Max messages stored per session |
| `MAX_CONTEXT_TURNS` | | `6` | Turns sent to LLM per request |
| `SEMANTIC_SEARCH_LIMIT` | | `3` | Past exchanges injected into prompt |
| `RATE_LIMIT_CHAT` | | `10/minute` | Per-IP limit on /chat |
| `RATE_LIMIT_VOICE` | | `5/minute` | Per-IP limit on /voice/* |
