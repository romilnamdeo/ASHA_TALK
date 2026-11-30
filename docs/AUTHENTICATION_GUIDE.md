# ASHA Talk — Authentication & Account Management Guide

## 1. Architecture Overview
- **Password Storage:** Standard-library PBKDF2-HMAC-SHA256 (`120,000` iterations) with per-user random 16-byte salts (`backend/auth.py`).
- **Sessions & Cookies:** Random 32-byte URL-safe tokens hashed with HMAC-SHA256 in SQLite `sessions`. Set via `HttpOnly; SameSite=Lax` cookies (`; Secure` added automatically when `X-Forwarded-Proto: https` is present).
- **Keep Me Signed In:** Optional `remember_me` extends server-side session TTL from 12 hours to 7 days with a clear shared-phone warning on the login page. Credentials are never stored in `localStorage`.
- **CSRF & Rate Limiting:** Authenticated mutating requests validate `X-CSRF-Token` against the session. Failed logins are throttled per `(ip, username)` (5 failures/60s -> `429`) and return generic `"invalid credentials"` errors without enumerating accounts.
- **Change Password:** `POST /api/auth/change-password` verifies the current password, updates the hash, and revokes other active sessions.
- **Account Recovery:** No external email/SMS provider is required; password resets and account activation are administrator-assisted (`Need help signing in?` guidance on login page).

## 2. Explore Demo Mode
- On the login page, **Explore Demo** (`POST /api/auth/demo`) issues a restricted `asha_demo` HttpOnly cookie so hackathon judges can test the full voice-to-referral workflow without registration, OTP, Aadhaar, or API keys.
- When `ASHA_AUTH_REQUIRED=1`, `/api/auth/demo` is blocked (`403`) and all protected APIs require an authenticated session.
