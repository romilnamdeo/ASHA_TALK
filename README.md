# ASHA Talk — AI-Powered Voice-First Maternal Healthcare Assistant

**Tagline:** *Talk after the visit, the register fills itself, and help is called.*

> **Disclaimer:** Demonstration prototype. Uses fictional patient data. Not approved for clinical use. Never diagnoses; only flags configured warning signs for referral.

## Problem Statement
ASHA (Accredited Social Health Activist) workers in rural India conduct home pregnancy visits in challenging conditions (low-end Android phones, unstable internet, long hours) and often document registers manually at night. Future pilot targets (not yet achieved results) aim for 50% lower documentation time and 90% same-day recording accuracy.

## Proposed Solution
ASHA Talk lets the ASHA worker speak naturally in Hindi, Hinglish, Marathi, or English after a visit. The app extracts structured fields, asks one clarification question at a time, reads the record aloud for explicit confirmation, evaluates transparent deterministic warning rules, manages follow-ups, and prepares referral alerts with optional GPS map links.

## Key Features
- **Multilingual Voice Visit**: Web Speech API (`hi-IN`, `mr-IN`, `en-IN`) + manual text input + demo chips.
- **Intelligent Clarification & Self-Correction**: Handles missing fields, `"BP not taken"`, and spoken corrections (`"BP 150 by 100... nahi 130 by 90 tha"`).
- **Deterministic Risk Engine**: Evaluates `data/rules.json` into `RED`, `YELLOW`, `GREEN`, or `INCOMPLETE` (never uses an LLM for medical decisions).
- **Patient Management**: Unique patient IDs (`P-XXXXXX`), duplicate-name disambiguation, BP & symptom history.
- **Follow-up & Referral Management**: Automatic follow-up scheduling, task completion/rescheduling, referral preview, GPS Google Maps link, and declined-referral logging.
- **Installable Offline-First PWA**: Service Worker (`sw.js`), IndexedDB queue (`idb.js`), browser-side fallback parser (`parser.js`), and idempotent sync.

## Technology Stack
- **Backend**: Python 3.10+ standard library (`http.server`, `sqlite3`, `json`, `urllib`). Zero `pip install` dependencies.
- **Frontend**: HTML5, CSS3, modular Vanilla JS, Web Speech API, Speech Synthesis API, IndexedDB, Service Worker.
- **Optional Integrations**: Anthropic API (`ANTHROPIC_API_KEY`) for AI extraction; Telegram Bot API (`TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`) for test referral delivery.

## Startup Instructions
### Option 1: Docker (Recommended)
```bash
docker compose up --build
```
Then open **http://localhost:8000** in Google Chrome. Data is automatically persisted to the `asha_data` volume at `/data/asha.db`.

### Option 2: Windows Quick Start
Double-click `start.bat` or run:
```bat
start.bat
```
Automatically launches the server and opens your browser.

### Option 3: Python Directly
```bash
python backend/server.py
```
Open **http://localhost:8000** in Google Chrome.

## Testing & Verification Status
All 281 automated test assertions pass across native and Docker environments:
```bash
# 1. Native Python unit tests (16 passed)
python -m unittest discover -s tests -v

# 2. Comprehensive HTTP API & parser audit (155 passed)
python tests/comprehensive_audit.py

# 3. Headless Chrome CDP browser & PWA audit (54 passed)
node tests/browser_automation_audit.js

# 4. Frontend state machine flow test (11 passed)
node tests/frontend_flow.js 8000

# 5. Docker volume persistence & lifecycle verification (45 passed)
python tests/docker_verification_audit.py
```
See [TEST_REPORT.md](TEST_REPORT.md) for the full breakdown of **Verified**, **Partially Verified**, and **Unverified** features (including manual Chrome microphone/PWA/IndexedDB checks and Docker build).

## Documentation
- [ARCHITECTURE.md](ARCHITECTURE.md)
- [API_DOCUMENTATION.md](API_DOCUMENTATION.md)
- [TEST_REPORT.md](TEST_REPORT.md)
- [PROGRESS.md](PROGRESS.md)
- [DEMO_VIDEO_SCRIPT.md](docs/DEMO_VIDEO_SCRIPT.md)
- [SUBMISSION_CHECKLIST.md](docs/SUBMISSION_CHECKLIST.md)
