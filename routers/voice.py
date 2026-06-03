import asyncio
import base64
import io

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile

from agent.graph import agent_graph
from config import settings
from rate_limit import limiter

router = APIRouter(prefix="/voice", tags=["voice"])


# ── STT via Groq Whisper ──────────────────────────────────────────────────────

async def _transcribe(audio_bytes: bytes, filename: str) -> str:
    if not settings.VOICE_ENABLED:
        raise HTTPException(
            status_code=503,
            detail="Voice not enabled — add GROQ_API_KEY to activate transcription",
        )
    from groq import AsyncGroq
    client = AsyncGroq(api_key=settings.GROQ_API_KEY)
    result = await client.audio.transcriptions.create(
        file=(filename, audio_bytes),
        model="whisper-large-v3-turbo",
        response_format="text",
    )
    # SDK may return a plain string or an object depending on response_format
    return result if isinstance(result, str) else result.text


# ── TTS via gTTS (Google, free, no key needed) ────────────────────────────────

def _tts_sync(text: str) -> bytes:
    from gtts import gTTS
    buf = io.BytesIO()
    gTTS(text=text, lang="en", slow=False).write_to_fp(buf)
    buf.seek(0)
    return buf.read()


async def _text_to_speech(text: str) -> bytes:
    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(None, _tts_sync, text)


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.post("/transcribe", summary="Audio → text (Whisper)")
@limiter.limit(settings.RATE_LIMIT_VOICE)
async def transcribe(request: Request, audio: UploadFile = File(...)):
    """Accepts any audio file Whisper supports (mp3, wav, m4a, webm, etc.)."""
    audio_bytes = await audio.read()
    text = await _transcribe(audio_bytes, audio.filename or "audio.wav")
    return {"text": text}


@router.post("/speak", summary="Text → MP3 audio (gTTS)")
@limiter.limit(settings.RATE_LIMIT_VOICE)
async def speak(request: Request, text: str = Form(...)):
    """Returns base64-encoded MP3 audio for the given text."""
    audio_bytes = await _text_to_speech(text)
    return {
        "audio_base64": base64.b64encode(audio_bytes).decode(),
        "audio_mime_type": "audio/mpeg",
    }


@router.post("/chat", summary="Full voice pipeline: audio in → audio out")
@limiter.limit(settings.RATE_LIMIT_VOICE)
async def voice_chat(
    request: Request,
    session_id: str = Form(...),
    user_id: str = Form(...),
    audio: UploadFile = File(...),
):
    """
    1. Transcribes the uploaded audio (Whisper).
    2. Runs the text through the support agent.
    3. Converts the response to speech (gTTS).
    Returns transcript, response text, and base64 MP3 audio.
    """
    audio_bytes = await audio.read()
    user_text = await _transcribe(audio_bytes, audio.filename or "audio.wav")

    result = await agent_graph.ainvoke({
        "session_id":       session_id,
        "user_id":          user_id,
        "message":          user_text,
        "history":          [],
        "semantic_context": [],
        "response":         "",
    })

    response_text = result["response"]
    audio_response = await _text_to_speech(response_text)

    return {
        "session_id":    session_id,
        "transcript":    user_text,
        "response":      response_text,
        "audio_base64":  base64.b64encode(audio_response).decode(),
        "audio_mime_type": "audio/mpeg",
    }
