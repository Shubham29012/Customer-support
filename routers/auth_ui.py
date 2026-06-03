"""
GET /auth-ui   — serves the Firebase Auth HTML page (all providers)
POST /api/v1/auth/verify — verifies a Firebase ID token server-side
"""

from typing import Annotated

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from config import settings

router = APIRouter(tags=["auth"])

# ── HTML template (placeholders use __UPPER__ style to avoid f-string conflicts) ─
_AUTH_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Sign In — Customer Support AI</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet">

  <script src="https://www.gstatic.com/firebasejs/10.12.2/firebase-app-compat.js"></script>
  <script src="https://www.gstatic.com/firebasejs/10.12.2/firebase-auth-compat.js"></script>
  <script src="https://www.gstatic.com/firebasejs/ui/6.1.0/firebase-ui-auth.js"></script>
  <link rel="stylesheet" href="https://www.gstatic.com/firebasejs/ui/6.1.0/firebase-ui-auth.css">

  <style>
    *, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }

    body {
      font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
      background: radial-gradient(ellipse at 20% 50%, #0f0f2e 0%, #060610 60%, #000008 100%);
      color: #e0e0e0;
      min-height: 100vh;
      display: flex;
      align-items: center;
      justify-content: center;
      padding: 20px;
    }

    /* Subtle grid pattern */
    body::before {
      content: "";
      position: fixed; inset: 0; pointer-events: none;
      background-image:
        linear-gradient(rgba(102,126,234,0.04) 1px, transparent 1px),
        linear-gradient(90deg, rgba(102,126,234,0.04) 1px, transparent 1px);
      background-size: 40px 40px;
    }

    /* Glow orb */
    body::after {
      content: "";
      position: fixed; top: -200px; left: 50%; transform: translateX(-50%);
      width: 600px; height: 600px; border-radius: 50%; pointer-events: none;
      background: radial-gradient(circle, rgba(102,126,234,0.08) 0%, transparent 70%);
    }

    .card {
      background: rgba(16,16,34,0.95);
      border: 1px solid rgba(102,126,234,0.15);
      border-radius: 22px;
      padding: 48px 44px 36px;
      width: 100%; max-width: 440px;
      box-shadow:
        0 0 0 1px rgba(255,255,255,0.04) inset,
        0 40px 100px rgba(0,0,0,0.7),
        0 0 80px rgba(102,126,234,0.06);
      position: relative; z-index: 1;
      animation: card-in 0.4s ease both;
    }
    @keyframes card-in { from{opacity:0;transform:translateY(16px)} to{opacity:1;transform:none} }

    .logo {
      font-size: 44px; text-align: center; margin-bottom: 14px; display: block;
      filter: drop-shadow(0 6px 20px rgba(102,126,234,0.5));
      animation: float 3s ease-in-out infinite;
    }
    @keyframes float { 0%,100%{transform:translateY(0)} 50%{transform:translateY(-5px)} }

    h1 {
      font-size: 22px; font-weight: 700; text-align: center;
      background: linear-gradient(135deg, #ffffff 0%, #c0c0e0 100%);
      -webkit-background-clip: text; -webkit-text-fill-color: transparent;
      margin-bottom: 6px;
    }
    .subtitle { color: #666; font-size: 14px; text-align: center; margin-bottom: 24px; }

    .badge {
      background: linear-gradient(135deg, rgba(102,126,234,0.12), rgba(167,139,250,0.08));
      border: 1px solid rgba(102,126,234,0.25);
      border-radius: 12px; padding: 13px 18px;
      font-size: 13px; color: #9ba8f0; text-align: center;
      margin-bottom: 28px; line-height: 1.6;
    }
    .badge strong { color: #b0bbff; }

    /* ── FirebaseUI dark overrides ── */
    .firebaseui-container { background: transparent !important; max-width: 100% !important; }
    .mdl-card { box-shadow: none !important; background: transparent !important; min-height: auto !important; }
    .mdl-card__supporting-text, .mdl-card__actions { padding: 0 !important; }
    .firebaseui-card-header { display: none !important; }
    .firebaseui-card-content { padding: 0 !important; }
    .firebaseui-card-footer { padding: 0 !important; }

    .firebaseui-idp-button {
      background: rgba(30,30,55,0.8) !important;
      border: 1px solid rgba(102,126,234,0.2) !important;
      border-radius: 12px !important;
      margin-bottom: 10px !important;
      transition: all 0.18s ease;
      max-width: 100% !important;
      backdrop-filter: blur(4px);
    }
    .firebaseui-idp-button:hover {
      background: rgba(40,40,70,0.9) !important;
      border-color: rgba(102,126,234,0.55) !important;
      transform: translateY(-2px);
      box-shadow: 0 6px 20px rgba(102,126,234,0.15) !important;
    }
    .firebaseui-idp-text-long, .firebaseui-idp-text-short { color: #d0d0ee !important; font-weight: 500 !important; }

    .mdl-textfield__input {
      color: #e0e0e0 !important; border-bottom: 1px solid #2a2a4a !important;
      background: transparent !important;
    }
    .mdl-textfield__label { color: #666 !important; }
    .mdl-textfield--floating-label.is-focused .mdl-textfield__label,
    .mdl-textfield--floating-label.is-dirty .mdl-textfield__label { color: #667eea !important; }
    .mdl-textfield__input:focus { border-bottom-color: #667eea !important; }

    .mdl-button--raised.mdl-button--colored,
    .firebaseui-form-actions .mdl-button--raised {
      background: linear-gradient(135deg, #667eea 0%, #764ba2 100%) !important;
      color: #fff !important; border-radius: 10px !important;
      box-shadow: 0 4px 14px rgba(102,126,234,0.4) !important;
      font-weight: 600 !important; letter-spacing: 0.3px !important; border: none !important;
    }
    .mdl-button--raised.mdl-button--colored:hover {
      box-shadow: 0 6px 20px rgba(102,126,234,0.55) !important;
      transform: translateY(-1px);
    }
    .mdl-button--primary { color: #667eea !important; }
    .mdl-progress__bar, .mdl-progress__indeterminate .mdl-progress__bar { background: #667eea !important; }
    .firebaseui-link { color: #667eea !important; }
    .firebaseui-error { color: #f87171 !important; }
    .firebaseui-text { color: #888 !important; }
    .firebaseui-subtitle, .firebaseui-title { color: #f0f0f0 !important; }
    .firebaseui-or-separator::before,
    .firebaseui-or-separator::after { background: #2a2a4a !important; }
    .firebaseui-or-separator .or { color: #555 !important; font-size: 12px; }

    #error-msg {
      display: none;
      background: rgba(248,113,113,0.08); border: 1px solid rgba(248,113,113,0.25);
      border-radius: 10px; padding: 11px 16px; color: #f87171;
      font-size: 13px; margin-bottom: 16px;
    }

    .footer { color: #333; font-size: 11px; text-align: center; margin-top: 22px; line-height: 1.6; }
    .footer a { color: #555; text-decoration: underline; }
  </style>
</head>
<body>
  <div class="card">
    <span class="logo">🎧</span>
    <h1>Customer Support AI</h1>
    <p class="subtitle">Sign in to continue your conversation</p>

    <div class="badge">
      You've used your <strong>2 free messages</strong>.<br>
      Create a free account to unlock unlimited access.
    </div>

    <div id="error-msg"></div>
    <div id="firebaseui-auth-container"></div>

    <p class="footer">
      By signing in you accept our Terms of Service.<br>
      We never sell or share your data.
    </p>
  </div>

  <script>
    (function () {
      var config = {
        apiKey:            "__API_KEY__",
        authDomain:        "__AUTH_DOMAIN__",
        projectId:         "__PROJECT_ID__",
        storageBucket:     "__STORAGE_BUCKET__",
        messagingSenderId: "__MESSAGING_SENDER_ID__",
        appId:             "__APP_ID__"
      };

      firebase.initializeApp(config);

      var REDIRECT_URL = decodeURIComponent("__REDIRECT_URL__");

      var ui = new firebaseui.auth.AuthUI(firebase.auth());

      var uiConfig = {
        signInFlow: "popup",
        signInOptions: [
          {
            provider: firebase.auth.GoogleAuthProvider.PROVIDER_ID,
            customParameters: { prompt: "select_account" }
          },
          firebase.auth.GithubAuthProvider.PROVIDER_ID,
          {
            provider: "apple.com",
            providerName: "Apple",
            buttonColor: "#1a1a2e",
            iconUrl: "https://appleid.cdn-apple.com/appleid/button/logo"
          },
          {
            provider: firebase.auth.EmailAuthProvider.PROVIDER_ID,
            requireDisplayName: true,
            signInMethod: firebase.auth.EmailAuthProvider.EMAIL_PASSWORD_SIGN_IN_METHOD
          }
        ],
        tosUrl:           "#",
        privacyPolicyUrl: "#",
        callbacks: {
          signInSuccessWithAuthResult: function (authResult) {
            authResult.user.getIdToken().then(function (token) {
              var u = authResult.user;
              var params = new URLSearchParams({
                firebase_token: token,
                fb_uid:         u.uid,
                fb_email:       u.email   || "",
                fb_name:        u.displayName || u.email || "User",
                fb_photo:       u.photoURL || ""
              });
              window.location.href = REDIRECT_URL + "?" + params.toString();
            });
            return false;
          },
          signInFailure: function (error) {
            var el = document.getElementById("error-msg");
            el.style.display = "block";
            el.textContent = "Sign-in failed: " + (error.message || error.code);
          }
        }
      };

      ui.start("#firebaseui-auth-container", uiConfig);
    })();
  </script>
</body>
</html>
"""


def _render(redirect_url: str) -> str:
    replacements = {
        "__API_KEY__":            settings.FIREBASE_WEB_API_KEY,
        "__AUTH_DOMAIN__":        settings.FIREBASE_AUTH_DOMAIN,
        "__PROJECT_ID__":         settings.FIREBASE_PROJECT_ID,
        "__STORAGE_BUCKET__":     settings.FIREBASE_STORAGE_BUCKET,
        "__MESSAGING_SENDER_ID__": settings.FIREBASE_MESSAGING_SENDER_ID,
        "__APP_ID__":             settings.FIREBASE_APP_ID,
        "__REDIRECT_URL__":       redirect_url,
    }
    html = _AUTH_HTML
    for k, v in replacements.items():
        html = html.replace(k, v)
    return html


@router.get("/auth-ui", response_class=HTMLResponse, include_in_schema=False)
async def auth_ui(redirect: Annotated[str, Query()] = "http://localhost:8501"):
    if not settings.FIREBASE_CONFIGURED:
        return HTMLResponse(
            content="<h2 style='font-family:sans-serif;color:#f87171;padding:40px'>"
                    "Firebase is not configured. Add FIREBASE_* vars to .env</h2>",
            status_code=503,
        )
    return HTMLResponse(content=_render(redirect))


# ── Token verification (optional — backend can validate tokens server-side) ───

class _VerifyBody(BaseModel):
    token: str


@router.post(
    "/api/v1/auth/verify",
    responses={
        503: {"description": "Firebase service account not configured"},
        401: {"description": "Invalid or expired Firebase ID token"},
    },
)
async def verify_token(body: _VerifyBody):
    if not settings.FIREBASE_SERVICE_ACCOUNT_JSON:
        raise HTTPException(status_code=503, detail="Firebase service account not configured")
    try:
        import firebase_admin
        from firebase_admin import auth as fb_auth
        decoded = fb_auth.verify_id_token(body.token)
        return {
            "uid":   decoded["uid"],
            "email": decoded.get("email", ""),
            "name":  decoded.get("name", decoded.get("email", "")),
        }
    except Exception as exc:
        raise HTTPException(status_code=401, detail=f"Invalid token: {exc}")
