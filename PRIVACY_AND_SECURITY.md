# Privacy, Consent & Security Architecture — ASHA Talk

> **Prototype Disclaimer:** ASHA Talk is a demonstration prototype using synthetic/fictional patient records. It is **not** a certified medical device or production Electronic Health Record (EHR). Before any real-world deployment with real patient data, legal, clinical, and cybersecurity audits (including ABDM/DISHA/DPDP compliance) are required.

---

## 1. Zero-Credential Demo Mode vs. Enforced Auth Mode
- **Default (`ASHA_AUTH_REQUIRED=0`):** Zero-credential Demo Mode is active so hackathon evaluators and testers can open `http://localhost:8000` immediately without creating accounts.
- **Optional Enforced Mode (`ASHA_AUTH_REQUIRED=1`):**
  - Activates role-based access control (`asha`, `anm`, `admin`) across protected endpoints.
  - Unauthenticated requests to protected APIs return `401 Unauthorized`.
  - Cross-role violations (e.g. an `asha` worker attempting admin-only reset/audit actions) return `403 Forbidden`.

## 2. Password Hashing, Session Cookies, CSRF & Rate Limiting
- **Password Hashing (`backend/auth.py`):** Per-user random 16-byte salt with `hashlib.pbkdf2_hmac("sha256", password, salt, 120000)` and constant-time comparison via `hmac.compare_digest`.
- **Sessions:** Stored in SQLite `sessions` table (`ttl_hours=12`), hashed with SHA-256, and delivered via `HttpOnly; SameSite=Lax` cookie (`asha_session`) — raw session tokens are never returned in JSON bodies.
- **CSRF Protection:** State-changing requests (`POST` / `PUT` / `DELETE`) in authenticated mode validate `X-CSRF-Token` against the session token (`403` on missing/invalid token).
- **Login Throttling:** Repeated failed login attempts (5+ within 60 seconds per IP/username) are throttled with `429 Too Many Requests`.
- **Public Demo Isolation (`ASHA_PUBLIC_DEMO=1`):** Forces referral delivery into preview-only mode (no external Telegram messages), disables real patient data exposure, and auto-seeds synthetic demo data on ephemeral hosting.

## 3. Patient Verbal Consent Workflow (`backend/consent.py`)
- Before saving a visit in the UI, the ASHA worker confirms verbal patient consent (`#consent-check`).
- Consent records are persisted in `patient_consents` via `POST /api/consent` (recording `patient_id`, `language`, `scope`, `granted_by`, and timestamp).
- Consent history is inspectable via `GET /api/consent/<patient_id>` and can be withdrawn at any time via `POST /api/consent/<consent_id>/withdraw`.

## 4. Audit Logging (`backend/audit.py`)
- Sensitive operations (visit creation, referral confirmation/acknowledgement, consent grant/withdrawal, auth events, demo reset) are recorded in `audit_logs` with timestamp, actor, role, action, target, and metadata.
- Viewable via `GET /api/audit` (admin-only when `ASHA_AUTH_REQUIRED=1`).

## 5. Data Minimization & Local-First Storage
- No external analytics trackers or third-party advertising scripts.
- Primary patient & visit data is stored locally in SQLite (`data/asha.db` / Docker volume `asha_data`) and browser IndexedDB (`AshaIDB`) for offline resilience.
- Optional Anthropic AI integration (`ANTHROPIC_API_KEY`) is disabled by default; when enabled, `llm.verify_evidence()` strips any ungrounded numeric values not present in the worker's transcript.
