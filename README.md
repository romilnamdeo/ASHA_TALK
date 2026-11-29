# ASHA Talk — AI-Powered Voice-First Maternal Healthcare Assistant

**Tagline:** *Talk after the visit, the register fills itself, and help is called.*

> **Disclaimer:** Demonstration prototype. Uses fictional patient data. Not approved for clinical use. Never diagnoses; only flags configured warning signs for referral.

## Problem Statement
ASHA (Accredited Social Health Activist) workers in rural India conduct home pregnancy visits in challenging conditions (low-end Android phones, unstable internet, long hours) and often document registers manually at night. Future pilot targets (not yet achieved results) aim for 50% lower documentation time and 90% same-day recording accuracy.

## Proposed Solution
ASHA Talk lets the ASHA worker speak naturally in Hindi, Hinglish, Marathi, Bengali, Gujarati, or English after a visit. The app extracts structured fields (including negated, past, and unknown symptoms), asks one clarification question at a time, reads the record aloud for explicit confirmation, evaluates transparent deterministic warning rules, manages follow-ups, and prepares referral alerts with optional GPS map links.

## Key Features
- **Continuous Two-Way Voice Conversation**: State machine (`IDLE` → `LISTENING` → `PROCESSING` → `CLARIFYING` → `CONFIRMING` → `COMPLETED` / `PAUSED`), spoken commands (`yes`, `no`, `repeat`, `pause`, `continue`, `cancel`), and global voice navigation (`frontend/commands.js`).
- **6-Language Support**: Web Speech API & full UI + parser + clarification + read-back in **Hindi (`hi-IN`)**, **Hinglish (`hi-IN`)**, **Marathi (`mr-IN`)**, **Bengali (`bn-IN`)**, **Gujarati (`gu-IN`)**, and **English (`en-IN`)**. See [`LANGUAGE_SUPPORT.md`](LANGUAGE_SUPPORT.md).
- **Daily Spoken Briefing & Patient BP Trends**: Live DB summary spoken aloud on Dashboard (`GET /api/briefing`) and interactive inline SVG BP history chart (`frontend/charts.js`) on Patient Profile.
- **Intelligent Clarification & Self-Correction**: Handles missing fields, `"BP not taken"`, partial BP corrections, two-name disambiguation, and spoken corrections (`"BP 150 by 100... nahi 130 by 90 tha"`).
- **Deterministic Risk Engine**: Evaluates `data/rules.json` into `RED`, `YELLOW`, `GREEN`, or `INCOMPLETE` (never uses an LLM for medical decisions).
- **Privacy, Consent, Optional Auth & Analytics**: Verbal patient consent recording, audit logs, optional PBKDF2/HMAC/CSRF RBAC (`ASHA_AUTH_REQUIRED=1`), 50-sentence NLU benchmark (`GET /api/analytics/benchmark`), and CSV/JSON export. See [`PRIVACY_AND_SECURITY.md`](PRIVACY_AND_SECURITY.md), [`IMPACT_EVALUATION.md`](IMPACT_EVALUATION.md), and [`OFFLINE_SPEECH_SETUP.md`](OFFLINE_SPEECH_SETUP.md).
- **Installable Offline-First PWA**: Service Worker (`sw.js` `asha-talk-shell-v5`), IndexedDB queue (`idb.js`), browser-side fallback parser (`parser.js`), and idempotent sync.

## Technology Stack
- **Backend**: Python 3.10+ standard library (`http.server`, `sqlite3`, `json`, `urllib`). Zero `pip install` dependencies.
- **Frontend**: HTML5, CSS3, modular Vanilla JS, Web Speech API, Speech Synthesis API, IndexedDB, Service Worker.
- **Optional Integrations**: Anthropic API (`ANTHROPIC_API_KEY`) for AI extraction; Telegram Bot API (`TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`) for test referral delivery.

## Startup Instructions
### Option 1: Docker One-Click Launcher (Recommended on Windows)
Double-click [`start-docker.bat`](start-docker.bat) (or run it in terminal). It automatically:
- Checks Docker & starts Docker Desktop if needed
- Safely handles port `8000` conflicts
- Builds and starts the container (`docker compose up --build -d`) while preserving `asha_data`
- Waits for `/healthz` and opens **http://localhost:8000** in your browser

To stop safely without deleting database records, double-click [`stop-docker.bat`](stop-docker.bat) (`docker compose down`, never `-v`).

Or run manually:
```bash
docker compose up --build -d
```

### Option 2: Windows Python Quick Start
Double-click [`start.bat`](start.bat) to start the local Python server without Docker.

### Option 3: Python Directly
```bash
python backend/server.py
```
Open **http://localhost:8000** in Google Chrome.

### Option 4: Free Public Cloud Hosting (Render)
Deploy directly from GitHub using [`render.yaml`](render.yaml) on Render's **Free** Docker Web Service (`ASHA_DB_PATH=/tmp/asha.db`, `ASHA_AUTO_SEED=1`, `ASHA_PUBLIC_DEMO=1`). See [`RENDER_DEPLOYMENT.md`](RENDER_DEPLOYMENT.md) for step-by-step instructions and free-tier ephemeral storage notes.

## Testing & Verification Status
All **399 automated checks** pass across backend, frontend, 6-language UI, Chrome CDP, security/auth/RBAC, 100-sentence challenge benchmark, and Docker:
```bash
python tests/test_all.py                    # 16 passed
python tests/comprehensive_audit.py         # 155 passed (against Docker)
node tests/frontend_flow.js 8000            # 11 passed (against Docker)
node tests/browser_automation_audit.js      # 57 passed (against Docker)
node tests/ui_features_audit.js             # 20 passed (against Docker)
node tests/multilingual_voice_audit.js      # 49 passed (against Docker)
python tests/docker_verification_audit.py   # 45 passed (Docker lifecycle & volume)
python tests/nextgen_features_audit.py      # 46 passed (NLU, bn/gu, Briefing, 100-case challenge, Auth/CSRF/RBAC)
```
See [TEST_REPORT.md](TEST_REPORT.md) for the full breakdown of **Verified**, **Partially Verified**, and **Unverified** features (including physical microphone testing checklist).

## Documentation
- [ARCHITECTURE.md](ARCHITECTURE.md)
- [API_DOCUMENTATION.md](API_DOCUMENTATION.md)
- [TEST_REPORT.md](TEST_REPORT.md)
- [PROGRESS.md](PROGRESS.md)
- [RENDER_DEPLOYMENT.md](RENDER_DEPLOYMENT.md)
- [PRIVACY_AND_SECURITY.md](PRIVACY_AND_SECURITY.md)
- [IMPACT_EVALUATION.md](IMPACT_EVALUATION.md)
- [LANGUAGE_SUPPORT.md](LANGUAGE_SUPPORT.md)
- [OFFLINE_SPEECH_SETUP.md](OFFLINE_SPEECH_SETUP.md)
- [MOBILE_COMPATIBILITY.md](MOBILE_COMPATIBILITY.md)
- [DEMO_VIDEO_SCRIPT.md](docs/DEMO_VIDEO_SCRIPT.md)
- [SUBMISSION_CHECKLIST.md](docs/SUBMISSION_CHECKLIST.md)
