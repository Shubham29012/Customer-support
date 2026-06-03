import json
from contextlib import asynccontextmanager

from fastapi import FastAPI
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from config import settings
from memory.mongo_memory import mongo_memory
from memory.session_memory import session_memory
from rate_limit import limiter
from routers.auth_ui import router as auth_router
from routers.chat import router as chat_router
from routers.voice import router as voice_router
from routers.ws import router as ws_router


def _init_firebase():
    path = settings.FIREBASE_SERVICE_ACCOUNT_PATH
    json_str = settings.FIREBASE_SERVICE_ACCOUNT_JSON
    if not (path or json_str):
        return
    try:
        import firebase_admin
        from firebase_admin import credentials
        if not firebase_admin._apps:
            cred = (
                credentials.Certificate(path)
                if path
                else credentials.Certificate(json.loads(json_str))
            )
            firebase_admin.initialize_app(cred)
            print(f"[firebase-admin] initialized (project: {settings.FIREBASE_PROJECT_ID})")
    except Exception as exc:
        print(f"[firebase-admin] init failed (token verification unavailable): {exc}")


@asynccontextmanager
async def lifespan(app: FastAPI):
    key = settings.GROQ_API_KEY
    print(f"[startup] GROQ_API_KEY = {key[:8]}...{key[-4:]}  (len={len(key)})")
    print(f"[startup] session store = in-memory  (inactivity timeout: {settings.INACTIVITY_TIMEOUT}s)")
    _init_firebase()
    mongo_memory.warmup()
    yield
    await session_memory.close()
    mongo_memory.close()


app = FastAPI(title="Customer Support AI", version="3.0.0", lifespan=lifespan)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

_API_PREFIX = "/api/v1"

app.include_router(auth_router)
app.include_router(chat_router, prefix=_API_PREFIX)
app.include_router(voice_router, prefix=_API_PREFIX)
app.include_router(ws_router,   prefix=_API_PREFIX)


@app.get("/health")
async def health():
    return {"status": "ok", "firebase": settings.FIREBASE_CONFIGURED}
