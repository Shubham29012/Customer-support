from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", env_file_encoding="utf-8")

    # Groq — chat completions + Whisper STT
    GROQ_API_KEY: str

    MONGO_URI: str
    MONGO_DB_NAME: str = "customer_support"

    # Session — in-memory store (no external service required)
    INACTIVITY_TIMEOUT: int = 300     # seconds before an idle session is reset (5 min)
    MAX_SESSION_MESSAGES: int = 16    # messages kept per session (8 turns)
    MAX_CONTEXT_TURNS: int = 6        # turns sent to the LLM per request
    SEMANTIC_SEARCH_LIMIT: int = 3

    # Rate limits — slowapi format: "N/period" (second/minute/hour/day)
    RATE_LIMIT_CHAT: str = "10/minute"
    RATE_LIMIT_VOICE: str = "5/minute"

    # Firebase — web app config (from Project Settings → Your apps → Web)
    FIREBASE_WEB_API_KEY: str = ""
    FIREBASE_AUTH_DOMAIN: str = ""
    FIREBASE_PROJECT_ID: str = ""
    FIREBASE_STORAGE_BUCKET: str = ""
    FIREBASE_MESSAGING_SENDER_ID: str = ""
    FIREBASE_APP_ID: str = ""
    # Service account — EITHER a file path OR a JSON string (file path takes priority)
    FIREBASE_SERVICE_ACCOUNT_PATH: str = ""
    FIREBASE_SERVICE_ACCOUNT_JSON: str = ""

    @property
    def VOICE_ENABLED(self) -> bool:
        return True

    @property
    def FIREBASE_CONFIGURED(self) -> bool:
        return bool(self.FIREBASE_WEB_API_KEY and self.FIREBASE_PROJECT_ID)


settings = Settings()
