"""
Customer Support AI — Frontend
Run: streamlit run app.py  (from inside the frontend/ folder)
"""

import base64
import os
import urllib.parse
import uuid
from datetime import datetime

import requests
import streamlit as st

# ── Page config ───────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Support Chat",
    page_icon="🎧",
    layout="wide",
    initial_sidebar_state="expanded",
)

STREAMLIT_APP_URL = os.getenv("STREAMLIT_APP_URL", "http://localhost:8501")
GUEST_LIMIT = 2

# ── CSS ───────────────────────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

/* ── Reset & Global ── */
#MainMenu, footer, header { visibility: hidden; }
.block-container { padding-top: 1.2rem; padding-bottom: 0; max-width: 100% !important; }
html, body, [class*="css"] { font-family: 'Inter', -apple-system, sans-serif; }

/* ── Sidebar ── */
[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #0d0d1a 0%, #111128 100%) !important;
    border-right: 1px solid #1e1e3a !important;
}
[data-testid="stSidebar"] .block-container { padding-top: 1rem; }

/* ── Chat bubbles ── */
[data-testid="stChatMessage-user"] {
    background: linear-gradient(135deg, rgba(102,126,234,0.15) 0%, rgba(102,126,234,0.08) 100%);
    border-left: 3px solid #667eea;
    border-radius: 0 14px 14px 0;
    padding: 10px 14px;
    margin: 8px 0;
}
[data-testid="stChatMessage-assistant"] {
    background: rgba(255,255,255,0.03);
    border-left: 3px solid #a78bfa;
    border-radius: 0 14px 14px 0;
    padding: 10px 14px;
    margin: 8px 0;
}

/* ── Timestamp ── */
.msg-ts { font-size: 11px; color: #444; margin-top: 4px; font-style: italic; }

/* ── Status dot ── */
.dot { width: 8px; height: 8px; border-radius: 50%; display: inline-block; margin-right: 7px; vertical-align: middle; }
.dot-on  { background: #22c55e; box-shadow: 0 0 8px #22c55e99; animation: pulse-dot 2s infinite; }
.dot-off { background: #ef4444; }
@keyframes pulse-dot { 0%,100%{opacity:1} 50%{opacity:0.5} }

/* ── Stat cards ── */
.stat-card {
    background: linear-gradient(135deg, #13132b 0%, #1a1a35 100%);
    border: 1px solid #252545;
    border-radius: 12px; padding: 14px 10px; text-align: center;
}
.stat-num { font-size: 28px; font-weight: 700;
    background: linear-gradient(135deg, #667eea, #a78bfa);
    -webkit-background-clip: text; -webkit-text-fill-color: transparent; }
.stat-lbl { font-size: 11px; color: #666; margin-top: 3px; text-transform: uppercase; letter-spacing: 0.5px; }

/* ── Avatar chip ── */
.avatar-chip {
    display: flex; align-items: center; gap: 12px;
    background: linear-gradient(135deg, #13132b, #1a1a35);
    border: 1px solid #2a2a4a;
    border-radius: 14px; padding: 12px 14px; margin-bottom: 8px;
}
.avatar-circle {
    width: 38px; height: 38px; border-radius: 50%;
    background: linear-gradient(135deg, #667eea 0%, #a78bfa 100%);
    display: flex; align-items: center; justify-content: center;
    font-weight: 700; font-size: 15px; color: white; flex-shrink: 0;
    box-shadow: 0 4px 12px rgba(102,126,234,0.4);
}
.avatar-img { width: 38px; height: 38px; border-radius: 50%; object-fit: cover; flex-shrink: 0; }
.avatar-info { min-width: 0; }
.avatar-name { font-size: 14px; font-weight: 600; color: #f0f0f0;
    white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.avatar-email { font-size: 11px; color: #555;
    white-space: nowrap; overflow: hidden; text-overflow: ellipsis; margin-top: 2px; }

/* ── Guest info bar ── */
.guest-info {
    background: linear-gradient(135deg, rgba(251,191,36,0.08), rgba(251,191,36,0.04));
    border: 1px solid rgba(251,191,36,0.2);
    border-radius: 10px; padding: 10px 14px; margin-bottom: 10px;
}
.guest-label { font-size: 12px; color: #fbbf24; font-weight: 500; margin-bottom: 6px; }
.guest-track { height: 4px; background: #252540; border-radius: 2px; overflow: hidden; }
.guest-fill  { height: 4px; border-radius: 2px;
    background: linear-gradient(90deg, #fbbf24, #f59e0b); transition: width 0.4s ease; }

/* ── Free counter (in chat) ── */
.free-bar {
    background: rgba(255,255,255,0.03); border: 1px solid #1e1e3a;
    border-radius: 8px; padding: 8px 14px; font-size: 12px; color: #555;
    display: flex; justify-content: space-between; align-items: center; margin-bottom: 6px;
}
.free-bar-track { height: 3px; background: #1e1e3a; border-radius: 2px; }
.free-bar-fill  { height: 3px; background: linear-gradient(90deg, #667eea, #a78bfa);
    border-radius: 2px; transition: width 0.4s; }

/* ── AUTH GATE ── */
.auth-gate-wrap {
    display: flex; justify-content: center; padding: 20px 0 10px;
}
.auth-gate {
    background: linear-gradient(160deg, #13132e 0%, #0f0f22 100%);
    border: 1px solid #2a2a50;
    border-radius: 22px; padding: 44px 40px 36px;
    text-align: center; width: 100%; max-width: 500px;
    box-shadow: 0 0 0 1px rgba(102,126,234,0.08), 0 30px 80px rgba(0,0,0,0.5);
    position: relative; overflow: hidden;
}
.auth-gate::before {
    content: "";
    position: absolute; top: -60px; left: 50%; transform: translateX(-50%);
    width: 200px; height: 200px; border-radius: 50%;
    background: radial-gradient(circle, rgba(102,126,234,0.12) 0%, transparent 70%);
    pointer-events: none;
}
.auth-lock {
    font-size: 44px; margin-bottom: 16px; display: block;
    filter: drop-shadow(0 4px 16px rgba(102,126,234,0.4));
    animation: float-lock 3s ease-in-out infinite;
}
@keyframes float-lock { 0%,100%{transform:translateY(0)} 50%{transform:translateY(-6px)} }
.auth-title { font-size: 22px; font-weight: 700; color: #f0f0f0; margin-bottom: 8px; }
.auth-sub { color: #666; font-size: 14px; line-height: 1.7; margin-bottom: 28px; }

/* Provider row */
.provider-row { display: flex; gap: 10px; justify-content: center; margin-bottom: 28px; flex-wrap: wrap; }
.prov-btn {
    display: flex; align-items: center; gap: 8px;
    padding: 10px 18px; border-radius: 10px; font-size: 13px; font-weight: 500;
    border: 1px solid #2e2e50; background: #1a1a35; color: #d0d0e0;
    cursor: default; transition: border-color 0.2s;
    white-space: nowrap;
}
.prov-btn svg { width: 18px; height: 18px; flex-shrink: 0; }
.prov-btn.google  { border-color: #3a3a5c; }
.prov-btn.github  { border-color: #3a3a5c; }
.prov-btn.apple   { border-color: #3a3a5c; }
.prov-btn.email   { border-color: #3a3a5c; }

.auth-divider { font-size: 12px; color: #444; margin-bottom: 16px; }

/* ── Tabs ── */
.stTabs [data-baseweb="tab-list"] { border-bottom: 1px solid #1e1e3a !important; gap: 4px; }
.stTabs [data-baseweb="tab"] {
    font-size: 14px; font-weight: 500; padding: 10px 22px;
    color: #666; border-radius: 8px 8px 0 0;
}
.stTabs [aria-selected="true"] { color: #667eea !important; border-bottom-color: #667eea !important; }

/* ── Empty state ── */
.empty-state { text-align: center; padding: 70px 0; }
.empty-icon { font-size: 52px; display: block; margin-bottom: 14px;
    filter: drop-shadow(0 4px 16px rgba(102,126,234,0.25)); }
.empty-text { color: #3a3a5a; font-size: 15px; }

/* ── Main header ── */
.app-header h3 {
    background: linear-gradient(135deg, #ffffff 0%, #a0a0c0 100%);
    -webkit-background-clip: text; -webkit-text-fill-color: transparent;
    font-size: 26px; font-weight: 700; margin-bottom: 2px;
}
.app-header p { color: #3a3a5a; font-size: 13px; margin: 0; }

/* ── Sidebar button overrides ── */
[data-testid="stSidebar"] .stButton > button {
    background: #13132b !important; border: 1px solid #252545 !important;
    color: #c0c0d8 !important; border-radius: 10px !important;
    font-size: 13px !important; transition: all 0.18s !important;
}
[data-testid="stSidebar"] .stButton > button:hover {
    background: #1e1e3c !important; border-color: #667eea !important;
    color: #fff !important;
}

/* ── Sign-in link button ── */
[data-testid="stSidebar"] [data-testid="stLinkButton"] a {
    background: linear-gradient(135deg, #667eea 0%, #764ba2 100%) !important;
    color: white !important; border: none !important;
    border-radius: 10px !important; font-weight: 600 !important;
    font-size: 13px !important; padding: 10px 16px !important;
    box-shadow: 0 4px 14px rgba(102,126,234,0.35) !important;
    transition: opacity 0.2s !important;
}
[data-testid="stSidebar"] [data-testid="stLinkButton"] a:hover { opacity: 0.88 !important; }

/* ── Primary link button (auth gate) ── */
.stLinkButton a {
    background: linear-gradient(135deg, #667eea 0%, #764ba2 100%) !important;
    color: white !important; border: none !important; border-radius: 12px !important;
    font-size: 15px !important; font-weight: 600 !important; padding: 14px 24px !important;
    box-shadow: 0 6px 20px rgba(102,126,234,0.4) !important;
    letter-spacing: 0.3px !important; transition: all 0.2s !important;
}
.stLinkButton a:hover {
    box-shadow: 0 8px 28px rgba(102,126,234,0.55) !important;
    transform: translateY(-1px);
}

/* Session pill buttons in past sessions */
[data-testid="stSidebar"] [data-testid="stVerticalBlock"] > div > .stButton > button {
    text-align: left !important; white-space: nowrap !important;
    overflow: hidden !important; text-overflow: ellipsis !important;
}

/* Code block for session ID */
[data-testid="stSidebar"] code {
    background: #0d0d1a !important; border: 1px solid #1e1e3a !important;
    color: #667eea !important; border-radius: 6px !important;
    font-size: 13px !important;
}

/* divider */
[data-testid="stSidebar"] hr { border-color: #1a1a30 !important; margin: 10px 0 !important; }
</style>
""", unsafe_allow_html=True)


# ── Session state init ─────────────────────────────────────────────────────────
def _init():
    defaults = {
        "backend_url":     "http://localhost:8000",
        "user_id":         "guest",
        "session_id":      str(uuid.uuid4())[:8],
        "messages":        [],
        "past_sessions":   [],
        "total_messages":  0,
        "firebase_token":  None,
        "firebase_user":   None,
        "guest_msg_count": 0,
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v

_init()
ss = st.session_state


# ── Handle Firebase redirect ──────────────────────────────────────────────────
params = st.query_params
if "firebase_token" in params and not ss.firebase_token:
    ss.firebase_token = params["firebase_token"]
    ss.firebase_user = {
        "uid":   params.get("fb_uid", str(uuid.uuid4())),
        "email": params.get("fb_email", ""),
        "name":  params.get("fb_name", "User"),
        "photo": params.get("fb_photo", ""),
    }
    ss.user_id = ss.firebase_user["uid"]
    st.query_params.clear()
    st.toast(f"Welcome, {ss.firebase_user['name'].split()[0]}!", icon="👋")
    st.rerun()


is_auth  = bool(ss.firebase_token)
at_limit = not is_auth and ss.guest_msg_count >= GUEST_LIMIT


# ── API client ────────────────────────────────────────────────────────────────
def call(method: str, path: str, **kwargs):
    try:
        return requests.request(
            method, f"{ss.backend_url}{path}",
            timeout=kwargs.pop("timeout", 30), **kwargs,
        )
    except requests.exceptions.ConnectionError:
        st.error("❌ Cannot reach backend — is the server running?")
    except requests.exceptions.Timeout:
        st.error("⏳ Request timed out. Please try again.")
    return None


# ── Helpers ───────────────────────────────────────────────────────────────────
def now() -> str:
    return datetime.now().strftime("%H:%M")

def add_msg(role: str, content: str):
    ss.messages.append({"role": role, "content": content, "ts": now()})
    ss.total_messages += 1
    if not is_auth:
        ss.guest_msg_count += 1

def archive_session():
    if ss.messages:
        ss.past_sessions.insert(0, {
            "session_id": ss.session_id,
            "preview":    ss.messages[0]["content"][:45] + "…",
            "count":      len(ss.messages),
        })
        ss.past_sessions = ss.past_sessions[:10]

def backend_ok() -> bool:
    try:
        return requests.get(f"{ss.backend_url}/health", timeout=2).status_code == 200
    except Exception:
        return False

def _initials(name: str) -> str:
    parts = name.strip().split()
    return (parts[0][0] + parts[-1][0]).upper() if len(parts) >= 2 else name[:2].upper() or "U"

def _auth_url() -> str:
    return f"{ss.backend_url}/auth-ui?redirect={urllib.parse.quote(STREAMLIT_APP_URL, safe='')}"


# ── SIDEBAR ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown(
        "<div style='padding:6px 0 14px'>"
        "<span style='font-size:22px;font-weight:700;color:#f0f0f0;letter-spacing:-0.5px'>🎧 Support Chat</span>"
        "</div>",
        unsafe_allow_html=True,
    )

    # Backend URL + live status
    ss.backend_url = st.text_input(
        "Backend URL", value=ss.backend_url,
        label_visibility="collapsed", placeholder="http://localhost:8000",
    )
    online = backend_ok()
    st.markdown(
        f'<div style="margin-bottom:10px;font-size:13px;color:#888">'
        f'<span class="dot {"dot-on" if online else "dot-off"}"></span>'
        f'<span style="color:{"#22c55e" if online else "#ef4444"}">'
        f'{"Backend online" if online else "Backend offline"}</span>'
        f'</div>',
        unsafe_allow_html=True,
    )

    st.divider()

    # ── User ─────────────────────────────────────────────────────────────────
    if is_auth:
        u = ss.firebase_user
        if u.get("photo"):
            av = f'<img class="avatar-img" src="{u["photo"]}" alt="avatar">'
        else:
            av = f'<div class="avatar-circle">{_initials(u["name"])}</div>'
        st.markdown(
            f'<div class="avatar-chip">{av}'
            f'<div class="avatar-info">'
            f'<div class="avatar-name">{u["name"]}</div>'
            f'<div class="avatar-email">{u["email"]}</div>'
            f'</div></div>',
            unsafe_allow_html=True,
        )
        if st.button("Sign out", use_container_width=True):
            ss.firebase_token = None
            ss.firebase_user  = None
            ss.user_id        = "guest"
            ss.guest_msg_count = 0
            st.toast("Signed out.", icon="👋")
            st.rerun()
    else:
        used = ss.guest_msg_count
        pct  = int((used / GUEST_LIMIT) * 100)
        st.markdown(
            f'<div class="guest-info">'
            f'<div class="guest-label">Guest · {used}/{GUEST_LIMIT} free messages used</div>'
            f'<div class="guest-track"><div class="guest-fill" style="width:{pct}%"></div></div>'
            f'</div>',
            unsafe_allow_html=True,
        )
        st.link_button("🔑  Sign in / Sign up", url=_auth_url(), use_container_width=True)

    st.divider()

    # Session controls
    st.markdown("<div style='font-size:12px;color:#555;text-transform:uppercase;letter-spacing:0.8px;margin-bottom:6px'>Active session</div>", unsafe_allow_html=True)
    st.code(ss.session_id, language=None)

    c1, c2 = st.columns(2)
    with c1:
        if st.button("＋ New", use_container_width=True, help="Start a fresh conversation"):
            archive_session()
            ss.session_id = str(uuid.uuid4())[:8]
            ss.messages   = []
            st.toast("New session started", icon="✅")
            st.rerun()
    with c2:
        if st.button("🗑 Clear", use_container_width=True, help="Wipe session from backend"):
            call("DELETE", f"/api/v1/session/{ss.session_id}")
            ss.messages = []
            st.toast("Session cleared", icon="🗑")
            st.rerun()

    # Stats
    st.divider()
    s1, s2 = st.columns(2)
    with s1:
        st.markdown(
            f'<div class="stat-card">'
            f'<div class="stat-num">{len(ss.messages)}</div>'
            f'<div class="stat-lbl">messages</div></div>',
            unsafe_allow_html=True,
        )
    with s2:
        st.markdown(
            f'<div class="stat-card">'
            f'<div class="stat-num">{len(ss.past_sessions)}</div>'
            f'<div class="stat-lbl">sessions</div></div>',
            unsafe_allow_html=True,
        )

    # Past sessions
    if ss.past_sessions:
        st.divider()
        st.markdown("<div style='font-size:12px;color:#555;text-transform:uppercase;letter-spacing:0.8px;margin-bottom:6px'>Past sessions</div>", unsafe_allow_html=True)
        for sess in ss.past_sessions:
            label = f"📄 {sess['preview']}  ({sess['count']})"
            if st.button(label, key=f"load_{sess['session_id']}", use_container_width=True):
                resp = call("GET", f"/api/v1/history/{sess['session_id']}")
                if resp and resp.status_code == 200:
                    archive_session()
                    ss.session_id = sess["session_id"]
                    ss.messages   = [
                        {"role": m["role"], "content": m["content"], "ts": ""}
                        for m in resp.json()["messages"]
                    ]
                    st.toast(f"Loaded session {sess['session_id']}", icon="📄")
                    st.rerun()

    # Export
    if ss.messages:
        st.divider()
        transcript = "\n".join(
            f"[{m.get('ts','')}] {m['role'].upper()}: {m['content']}"
            for m in ss.messages
        )
        st.download_button(
            "⬇ Export conversation", data=transcript,
            file_name=f"chat_{ss.session_id}.txt", mime="text/plain",
            use_container_width=True,
        )


# ── MAIN ─────────────────────────────────────────────────────────────────────
user_label = ss.firebase_user["name"] if is_auth and ss.firebase_user else "guest"
user_color = "#22c55e" if is_auth else "#555"
st.markdown(
    f'<div class="app-header">'
    f'<h3>Customer Support AI</h3>'
    f'<p>Session <code style="background:#1a1a2e;border:1px solid #2a2a4a;padding:2px 8px;'
    f'border-radius:5px;color:#667eea;font-size:12px">{ss.session_id}</code>'
    f' &nbsp;·&nbsp; <span style="color:{user_color};font-weight:500">{user_label}</span>'
    f'</p></div>',
    unsafe_allow_html=True,
)

tab_chat, tab_voice, tab_history = st.tabs(["💬  Chat", "🎙️  Voice", "📋  History"])


# ── TAB: CHAT ─────────────────────────────────────────────────────────────────
_GOOGLE_SVG = '<svg viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg"><path d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z" fill="#4285F4"/><path d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z" fill="#34A853"/><path d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l3.66-2.84z" fill="#FBBC05"/><path d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z" fill="#EA4335"/></svg>'
_GITHUB_SVG = '<svg viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg" fill="#e0e0e0"><path d="M12 0C5.37 0 0 5.37 0 12c0 5.31 3.435 9.795 8.205 11.385.6.105.825-.255.825-.57 0-.285-.015-1.23-.015-2.235-3.015.555-3.795-.735-4.035-1.41-.135-.345-.72-1.41-1.23-1.695-.42-.225-1.02-.78-.015-.795.945-.015 1.62.87 1.845 1.23 1.08 1.815 2.805 1.305 3.495.99.105-.78.42-1.305.765-1.605-2.67-.3-5.46-1.335-5.46-5.925 0-1.305.465-2.385 1.23-3.225-.12-.3-.54-1.53.12-3.18 0 0 1.005-.315 3.3 1.23.96-.27 1.98-.405 3-.405s2.04.135 3 .405c2.295-1.56 3.3-1.23 3.3-1.23.66 1.65.24 2.88.12 3.18.765.84 1.23 1.905 1.23 3.225 0 4.605-2.805 5.625-5.475 5.925.435.375.81 1.095.81 2.22 0 1.605-.015 2.895-.015 3.3 0 .315.225.69.825.57A12.02 12.02 0 0024 12c0-6.63-5.37-12-12-12z"/></svg>'
_APPLE_SVG  = '<svg viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg" fill="#e0e0e0"><path d="M18.71 19.5c-.83 1.24-1.71 2.45-3.05 2.47-1.34.03-1.77-.79-3.29-.79-1.53 0-2 .77-3.27.82-1.31.05-2.3-1.32-3.14-2.53C4.25 17 2.94 12.45 4.7 9.39c.87-1.52 2.43-2.48 4.12-2.51 1.28-.02 2.5.87 3.29.87.78 0 2.26-1.07 3.8-.91.65.03 2.47.26 3.64 1.98-.09.06-2.17 1.28-2.15 3.81.03 3.02 2.65 4.03 2.68 4.04-.03.07-.42 1.44-1.38 2.83M13 3.5c.73-.83 1.94-1.46 2.94-1.5.13 1.17-.34 2.35-1.04 3.19-.69.85-1.83 1.51-2.95 1.42-.15-1.15.41-2.35 1.05-3.11z"/></svg>'
_EMAIL_SVG  = '<svg viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg" fill="none" stroke="#a78bfa" stroke-width="2"><rect x="2" y="4" width="20" height="16" rx="2"/><path d="m2 7 10 7 10-7"/></svg>'

with tab_chat:
    if at_limit:
        st.markdown(
            '<div class="auth-gate-wrap"><div class="auth-gate">'
            '<span class="auth-lock">🔒</span>'
            '<div class="auth-title">Free limit reached</div>'
            '<div class="auth-sub">You\'ve used your 2 free messages.<br>'
            'Sign in — it\'s free — to continue with unlimited access.</div>'
            '<div class="provider-row">'
            f'<div class="prov-btn google">{_GOOGLE_SVG} Google</div>'
            f'<div class="prov-btn github">{_GITHUB_SVG} GitHub</div>'
            f'<div class="prov-btn apple">{_APPLE_SVG} Apple</div>'
            f'<div class="prov-btn email">{_EMAIL_SVG} Email</div>'
            '</div>'
            '<div class="auth-divider">Click the button below to choose a provider</div>'
            '</div></div>',
            unsafe_allow_html=True,
        )
        st.link_button(
            "🔑  Sign in to continue →",
            url=_auth_url(), use_container_width=True, type="primary",
        )
        st.stop()

    # Empty state
    if not ss.messages:
        st.markdown(
            '<div class="empty-state">'
            '<span class="empty-icon">💬</span>'
            '<div class="empty-text">Send a message to get started</div>'
            '</div>',
            unsafe_allow_html=True,
        )

    # Render conversation
    for msg in ss.messages:
        role = "user" if msg["role"] in ("user", "human") else "assistant"
        with st.chat_message(role):
            st.write(msg["content"])
            if msg.get("ts"):
                st.markdown(f'<div class="msg-ts">{msg["ts"]}</div>', unsafe_allow_html=True)

    # Guest progress counter
    if not is_auth:
        remaining = max(0, GUEST_LIMIT - ss.guest_msg_count)
        pct = min(100, int((ss.guest_msg_count / GUEST_LIMIT) * 100))
        st.markdown(
            f'<div class="free-bar">'
            f'<span>{remaining} free message{"s" if remaining != 1 else ""} remaining</span>'
            f'<span style="color:#667eea;font-weight:600">{ss.guest_msg_count}/{GUEST_LIMIT}</span>'
            f'</div>'
            f'<div class="free-bar-track"><div class="free-bar-fill" style="width:{pct}%"></div></div>',
            unsafe_allow_html=True,
        )

    if prompt := st.chat_input("Type your message…"):
        add_msg("user", prompt)
        with st.chat_message("user"):
            st.write(prompt)
            st.markdown(f'<div class="msg-ts">{now()}</div>', unsafe_allow_html=True)

        with st.chat_message("assistant"):
            spinner_txt = "Thinking… (first message may take ~30 s while the AI loads)" if ss.total_messages <= 2 else "Thinking…"
            with st.spinner(spinner_txt):
                resp = call("POST", "/api/v1/chat", json={
                    "session_id": ss.session_id,
                    "user_id":    ss.user_id,
                    "message":    prompt,
                }, timeout=120)

            if resp is None:
                pass
            elif resp.status_code == 200:
                reply = resp.json()["response"]
                st.write(reply)
                st.markdown(f'<div class="msg-ts">{now()}</div>', unsafe_allow_html=True)
                add_msg("assistant", reply)
            elif resp.status_code == 429:
                st.warning("⏳ Rate limit reached — please wait a moment.")
            else:
                st.error(f"Backend error {resp.status_code}: {resp.text[:200]}")

        if not is_auth and ss.guest_msg_count >= GUEST_LIMIT:
            st.rerun()


# ── TAB: VOICE ────────────────────────────────────────────────────────────────
with tab_voice:
    st.markdown(
        "<h4 style='margin-bottom:4px'>🎙️ Voice Chat</h4>"
        "<p style='color:#555;font-size:13px;margin-top:0'>"
        "STT: Groq Whisper large-v3-turbo &nbsp;·&nbsp; TTS: Google gTTS &nbsp;·&nbsp; Limit: 5 req/min"
        "</p>",
        unsafe_allow_html=True,
    )

    if at_limit:
        st.info("Sign in to use voice chat.")
        st.link_button("🔑  Sign in →", url=_auth_url(), type="primary")
    else:
        st.divider()
        with st.expander("🔊 Text → Speech"):
            tts_text = st.text_area("Text to speak", height=80, placeholder="Type something to hear it…")
            if st.button("▶ Speak", disabled=not tts_text):
                with st.spinner("Generating audio…"):
                    r = call("POST", "/api/v1/voice/speak", data={"text": tts_text}, timeout=20)
                if r and r.status_code == 200:
                    st.audio(base64.b64decode(r.json()["audio_base64"]), format="audio/mpeg", autoplay=True)
                elif r and r.status_code == 429:
                    st.warning("⏳ Rate limited — wait a moment.")

        st.markdown("#### Record a message")
        audio_in = st.audio_input("🎤", label_visibility="collapsed")

        if audio_in:
            st.audio(audio_in, format="audio/wav")
            if st.button("Send Voice Message", type="primary", use_container_width=True):
                with st.spinner("Transcribing & generating response…"):
                    resp = call(
                        "POST", "/api/v1/voice/chat",
                        files={"audio": ("recording.wav", audio_in.getvalue(), "audio/wav")},
                        data={"session_id": ss.session_id, "user_id": ss.user_id},
                        timeout=60,
                    )
                if resp is None:
                    pass
                elif resp.status_code == 200:
                    data = resp.json()
                    col_you, col_ai = st.columns(2)
                    with col_you:
                        st.info(f"**You said:**\n\n{data['transcript']}")
                    with col_ai:
                        st.success(f"**Response:**\n\n{data['response']}")
                    st.audio(base64.b64decode(data["audio_base64"]), format="audio/mpeg", autoplay=True)
                    add_msg("user",      f"🎙️ {data['transcript']}")
                    add_msg("assistant", data["response"])
                    st.toast("Voice message sent!", icon="🎙️")
                elif resp.status_code == 503:
                    st.warning("Voice not configured — add `GROQ_API_KEY` to backend `.env`.")
                elif resp.status_code == 429:
                    st.warning("⏳ Rate limited — wait a moment.")
                else:
                    st.error(f"Error {resp.status_code}: {resp.text[:200]}")


# ── TAB: HISTORY ──────────────────────────────────────────────────────────────
with tab_history:
    st.markdown(
        "<h4 style='margin-bottom:4px'>📋 Session History</h4>"
        "<p style='color:#555;font-size:13px;margin-top:0'>Fetch any session's full message log from the backend.</p>",
        unsafe_allow_html=True,
    )

    col_id, col_btn = st.columns([4, 1])
    with col_id:
        lookup_id = st.text_input(
            "Session ID", value=ss.session_id, label_visibility="collapsed",
            placeholder="Enter session ID…",
        )
    with col_btn:
        st.write("")
        load = st.button("Load", use_container_width=True, type="primary")

    if load:
        with st.spinner("Fetching…"):
            resp = call("GET", f"/api/v1/history/{lookup_id}")
        if resp and resp.status_code == 200:
            msgs = resp.json()["messages"]
            if msgs:
                st.success(f"Found **{len(msgs)} messages** for session `{lookup_id}`")
                st.divider()
                for m in msgs:
                    role = "user" if m["role"] in ("user", "human") else "assistant"
                    with st.chat_message(role):
                        st.write(m["content"])
            else:
                st.info(f"No messages found for session `{lookup_id}`.")
        elif resp:
            st.error(f"Error {resp.status_code}: {resp.text[:200]}")

    if ss.messages:
        st.divider()
        st.markdown(f"**Current session** `{ss.session_id}` — {len(ss.messages)} messages")
        with st.expander("View raw JSON"):
            st.json([{"role": m["role"], "content": m["content"]} for m in ss.messages])
