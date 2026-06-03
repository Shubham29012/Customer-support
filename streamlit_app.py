"""
Streamlit UI for Customer Support AI
Run: streamlit run streamlit_app.py
Requires: pip install -r requirements-ui.txt
"""

import base64
import uuid

import requests
import streamlit as st

# ── Page config ───────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Customer Support AI",
    page_icon="🎧",
    layout="centered",
    initial_sidebar_state="expanded",
)

# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.title("⚙️ Settings")

    backend_url = st.text_input(
        "Backend URL",
        value="http://localhost:8000",
        help="URL of the running FastAPI backend",
    )

    # Live health check
    try:
        health = requests.get(f"{backend_url}/health", timeout=2)
        if health.status_code == 200:
            st.success("✅ Backend online")
        else:
            st.warning("⚠️ Backend returned an error")
    except Exception:
        st.error("❌ Backend offline — start the server first")

    st.divider()

    user_id = st.text_input("User ID", value="demo_user")

    if "session_id" not in st.session_state:
        st.session_state.session_id = str(uuid.uuid4())[:8]

    st.text_input("Session ID", value=st.session_state.session_id, disabled=True)

    col1, col2 = st.columns(2)
    with col1:
        if st.button("New Session", use_container_width=True):
            st.session_state.session_id = str(uuid.uuid4())[:8]
            st.session_state.messages = []
            st.rerun()
    with col2:
        if st.button("Clear Chat", use_container_width=True):
            try:
                requests.delete(
                    f"{backend_url}/api/v1/session/{st.session_state.session_id}",
                    timeout=5,
                )
            except Exception:
                pass
            st.session_state.messages = []
            st.rerun()

    st.divider()
    st.caption("Context window: last **6 turns** sent to LLM per request")
    st.caption("Rate limit: **10 req/min** (chat) · **5 req/min** (voice)")

# ── State init ────────────────────────────────────────────────────────────────
if "messages" not in st.session_state:
    st.session_state.messages = []

# ── Header ────────────────────────────────────────────────────────────────────
st.title("🎧 Customer Support AI")
st.caption(f"Session `{st.session_state.session_id}` · User `{user_id}`")

tab_chat, tab_voice = st.tabs(["💬 Text Chat", "🎙️ Voice Chat"])

# ─────────────────────────────────────────────────────────────────────────────
# TAB 1 — TEXT CHAT
# ─────────────────────────────────────────────────────────────────────────────
with tab_chat:
    # Replay conversation history
    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.write(msg["content"])

    if prompt := st.chat_input("Type your message…"):
        # Render user bubble immediately
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.write(prompt)

        # Call backend and render assistant bubble
        with st.chat_message("assistant"):
            with st.spinner("Thinking…"):
                try:
                    resp = requests.post(
                        f"{backend_url}/api/v1/chat",
                        json={
                            "session_id": st.session_state.session_id,
                            "user_id": user_id,
                            "message": prompt,
                        },
                        timeout=30,
                    )
                    if resp.status_code == 200:
                        reply = resp.json()["response"]
                        st.write(reply)
                        st.session_state.messages.append(
                            {"role": "assistant", "content": reply}
                        )
                    elif resp.status_code == 429:
                        st.error("⏳ Rate limit reached — please wait a moment.")
                    else:
                        st.error(f"Backend error {resp.status_code}: {resp.text[:300]}")

                except requests.exceptions.ConnectionError:
                    st.error("Cannot reach backend. Is the server running?")
                except requests.exceptions.Timeout:
                    st.error("Request timed out (30 s).")

# ─────────────────────────────────────────────────────────────────────────────
# TAB 2 — VOICE CHAT
# ─────────────────────────────────────────────────────────────────────────────
with tab_voice:
    st.write("Record a message, then press **Send**.")
    st.caption("Transcription: Groq Whisper · TTS: Google gTTS")

    audio_input = st.audio_input("🎙️ Record your message")

    if audio_input is not None:
        st.audio(audio_input, format="audio/wav")  # playback before sending

        if st.button("Send Voice Message", type="primary"):
            with st.spinner("Transcribing & generating response…"):
                try:
                    resp = requests.post(
                        f"{backend_url}/api/v1/voice/chat",
                        files={
                            "audio": ("audio.wav", audio_input.getvalue(), "audio/wav")
                        },
                        data={
                            "session_id": st.session_state.session_id,
                            "user_id": user_id,
                        },
                        timeout=60,
                    )
                    if resp.status_code == 200:
                        data = resp.json()

                        st.info(f"**You said:** {data['transcript']}")
                        st.success(f"**Response:** {data['response']}")

                        # Decode and auto-play TTS audio
                        audio_bytes = base64.b64decode(data["audio_base64"])
                        st.audio(audio_bytes, format="audio/mpeg", autoplay=True)

                        # Sync to chat history so Tab 1 reflects voice turns
                        st.session_state.messages.append(
                            {"role": "user", "content": f"🎙️ {data['transcript']}"}
                        )
                        st.session_state.messages.append(
                            {"role": "assistant", "content": data["response"]}
                        )

                    elif resp.status_code == 503:
                        st.warning(
                            "Voice is not enabled on the backend. "
                            "Add `GROQ_API_KEY` to your `.env` to activate it."
                        )
                    elif resp.status_code == 429:
                        st.error("⏳ Rate limit reached — please wait a moment.")
                    else:
                        st.error(f"Error {resp.status_code}: {resp.text[:300]}")

                except requests.exceptions.ConnectionError:
                    st.error("Cannot reach backend. Is the server running?")
                except requests.exceptions.Timeout:
                    st.error("Request timed out (60 s). Voice processing can be slow on cold start.")
