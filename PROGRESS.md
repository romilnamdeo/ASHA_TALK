# ASHA Talk — Development Progress

> **Prototype disclaimer:** Demonstration only. Fictional patient data. Not for clinical use.

**Status: COMPLETE, POLISHED & VERIFIED — Hackathon Ready 🏆**  
**Last updated:** 2026-11-29  

### Phase 6 — UI/UX Polish & Product Refinements (2026-11-29)
- [x] Upgraded healthcare design system (`frontend/style.css`): warm off-white surface (`#f8faf9`), subtle card elevation, accessible deep teal (`#0f766e`), tablet (`640px+`) & mobile (`375px`) responsive grids.
- [x] Redesigned Voice Visit screen (`frontend/index.html`, `frontend/app.js`): added `#mic-perm-pill` permission status, `#state-pill` explicit workflow state indicator, Repeat Question (`#btn-repeat-q`), Speak Again (`#btn-speak-again`), and manual symptom checkboxes (`#edit-symptoms`) with range validation.
- [x] Improved Dashboard & Patients: 4 quick-action buttons, enriched `recent_visits` SQL query in `backend/db.py`, risk & follow-up filters (`#p-filter-risk`, `#p-filter-fu`), and chronological Patient Timeline in `viewPatient()`.
- [x] Improved Follow-ups, Referrals & Settings: added follow-up search/priority filter + View Patient jump button, referral status filter + honest delivery labels, synced Settings language & TTS playback speed controls, and honest Language Availability Matrix (not claiming Bengali/Gujarati work when not in parser).
### Phase 15 — Ultra-Narrow 280px Overflow Audit & Fix (2026-11-30)
- [x] Fixed `280px` horizontal & bounding-box overflows in `frontend/style.css` (`.bnav-btn` `flex: 1 1 0; min-width: 0;`, `.voice-state-wrap` `flex-wrap: wrap`, `.pill` `white-space: normal; word-break: break-word; max-width: 100%;`, `.frow` `flex-wrap: wrap` + `overflow-wrap: anywhere` on `.frow b`, `@media (max-width: 340px)` padding & button wrapping).
- [x] Bumped Service Worker cache to `asha-talk-shell-v10` in `frontend/sw.js`.
- [x] Verified **471 / 471 PASS** across all 10 automated suites (`mobile_compatibility_audit.js`: 44/44 with `bad=0` across all 13 viewports `280x653`–`1280x800` + landscape `667x375` and 6 languages).

### Phase 14 — Mobile Compatibility, Responsiveness, Lifecycle & Android Readiness (2026-11-30)
- [x] **Mobile Layout & Touch Targets (`frontend/style.css`, `frontend/manifest.json`, `frontend/index.html`):** Added `100dvh` height, `env(safe-area-inset-bottom)` bottom-nav spacing, `48px` mobile touch targets, `touch-action: manipulation`, landscape phone media query (`max-height: 500px`), `prefers-reduced-motion`, `inputmode="numeric"`/`tel`, `aria-live="polite"`, `scope: "/"` in `manifest.json`, and PWA install card (`#pwa-install-card`) with `beforeinstallprompt`.
- [x] **Mobile Lifecycle, Back-Button & Timeouts (`frontend/app.js`):** Added `visibilitychange` / `pagehide` safe mic pause + draft preservation, `popstate` back-button handling for open profile/edit/help panels, `focusin` `scrollIntoView` for virtual keyboards, 15s `AbortController` API timeout, and Service Worker update notice (`#sw-update-msg`).
- [x] **Fixed `parse_answer()` Co-Mentioned Symptoms (`backend/visit_parser.py`):** Answering a BP clarification with `"150 by 100 aur pairon mein sujan hai"` now extracts both BP `150/100` and `swelling`.
- [x] **Service Worker Cache:** Bumped `CACHE_NAME` to `asha-talk-shell-v8` in `frontend/sw.js`.
- [x] **Created `tests/mobile_compatibility_audit.js` & `MOBILE_COMPATIBILITY.md`:** Verified **464 / 464** automated checks passing (`mobile_compatibility_audit.js`: 37/37, `docker_verification_audit.py`: 45/45, `test_all.py`: 16/16, `nextgen_features_audit.py`: 69/69, `comprehensive_audit.py`: 155/155, `frontend_flow.js`: 11/11, `browser_automation_audit.js`: 57/57, `ui_features_audit.js`: 20/20, `multilingual_voice_audit.js`: 49/49, `test_restart_persistence.py`: 5/5).

### Phase 13 — Final P0–P5 Reliability, GPS, Address, Worker Profile & Public Demo Safeguards (2026-11-29)
- [x] **Fixed Spoken Confirmation (`"Haan"`, `"Haan ji"`, `"Ji haan"`, `"Confirm"`, `"हाँ।"`) & Referral Creation:** Replaced raw substring matching in `backend/visit_parser.py` & `frontend/parser.js` with word/phrase-boundary `classify_confirmation()`, added local fallback in `frontend/app.js` `handle()` for `confirm` and `referral` modes, and prevented duplicate referral creation per `visit_id`.
- [x] **Complete GPS Retrieval & Public Demo Privacy (`frontend/app.js`, `backend/referral.py`, `backend/server.py`):** Added `validLatLng()`, `"Getting Location..."` / `"GPS Location Captured Successfully"`, `Open ASHA's Captured Location`, `Retry GPS`, `Remove Location`, and `ASHA_PUBLIC_DEMO=1` guard stripping real visitor GPS from shared DB & forcing Telegram preview-only.
- [x] **Patient Address & ASHA Worker Profile (`backend/db.py`, `backend/server.py`, `frontend/index.html`):** Added safe `ALTER TABLE` migrations for `patients` (`block`, `district`, `state`, `landmark`, `house_no`, `address_notes`), `referrals` (`accuracy_m`, `location_captured_at`, `location_source`, `patient_address`, `asha_worker_id`, `confirmed`), and `workers` (`user_id`), plus `POST /api/patients/<id>/update`, `GET/POST /api/worker/profile`, and `POST /api/referrals/<id>/confirm`.
- [x] **AI, Telegram & Sync Status Polish:** Replaced red warning badges for missing optional keys with `Built-in Parser Active` and `Telegram Preview Mode`, and updated sync button to `Pending Sync: N`.
- [x] **Service Worker Cache:** Bumped `CACHE_NAME` to `asha-talk-shell-v7` in `frontend/sw.js`.
- [x] **Verified 382 / 382 automated checks passing** against live server (`test_all.py`: 16/16, `nextgen_features_audit.py`: 69/69, `comprehensive_audit.py`: 155/155, `frontend_flow.js`: 11/11, `browser_automation_audit.js`: 57/57, `ui_features_audit.js`: 20/20, `multilingual_voice_audit.js`: 49/49, `test_restart_persistence.py`: 5/5). *(Note: Docker Desktop's WSL engine was stopped in this session, so `docker_verification_audit.py` and the fresh-clone Docker test require starting Docker Desktop.)*

### Phase 9–12 — Next-Gen Voice-First Upgrade (2026-11-29)
- [x] **Continuous Voice Conversation State Machine (`frontend/app.js`):** Added `CONV_STATES` (`IDLE`, `LISTENING`, `PROCESSING`, `CLARIFYING`, `CONFIRMING`, `REFERRAL_PROMPT`, `COMPLETED`, `PAUSED`, `ERROR_RECOVERY`), `#btn-pause` / `#btn-cancel-visit`, 30s gentle idle reminder, and spoken pause/resume/cancel/repeat commands.
- [x] **Advanced NLU & Evidence Guard (`backend/visit_parser.py`, `frontend/parser.js`, `backend/llm.py`):** Added `parse_symptoms_detailed()` (present, negated, unknown, past), `parse_partial_bp()`, `parse_candidate_names()`, and `llm.verify_evidence()` to strip ungrounded BP numbers.
- [x] **Global Voice Commands (`frontend/commands.js`):** Deterministic command engine across all 6 languages + `#cmd-help` panel.
- [x] **6-Language End-to-End Support:** Added full Bengali (`bn-IN`) and Gujarati (`gu-IN`) dictionaries (`frontend/i18n.js`), parser rules, clarification questions, and read-back. See [`LANGUAGE_SUPPORT.md`](LANGUAGE_SUPPORT.md).
- [x] **Daily Spoken Briefing (`GET /api/briefing`) & BP History SVG Chart (`frontend/charts.js`):** Live DB counts spoken aloud on Dashboard + interactive inline SVG BP trend chart on Patient Profile + `"Read Previous BP"` button.
- [x] **Analytics, 50-Sentence Benchmark & Export (`backend/analytics.py`, `tests/benchmark_50.json`):** Measured operational telemetry, 50-sentence dev/held-out NLU benchmark (100% dev / 100% held-out), and CSV/JSON export. See [`IMPACT_EVALUATION.md`](IMPACT_EVALUATION.md).
- [x] **Privacy, Consent, Optional Auth & Modular Offline STT (`backend/auth.py`, `backend/consent.py`, `backend/audit.py`, `backend/speech_provider.py`):** Verbal consent workflow, audit logs, optional PBKDF2+HMAC+CSRF RBAC (`ASHA_AUTH_REQUIRED=1`), and modular STT status/fallback (`501`). See [`PRIVACY_AND_SECURITY.md`](PRIVACY_AND_SECURITY.md) & [`OFFLINE_SPEECH_SETUP.md`](OFFLINE_SPEECH_SETUP.md).
- [x] Bumped Service Worker cache to `asha-talk-shell-v6` (includes `/commands.js`, `/charts.js`).
- [x] **100-Sentence Unseen Challenge Benchmark & Render Cloud Deployment:** Created `tests/challenge_100.json` (`97.0%` exact record / `97/100`), hardened auth/CSRF/RBAC/429 login throttle/public demo isolation (`ASHA_PUBLIC_DEMO=1`, `ASHA_AUTO_SEED=1`), and added `render.yaml`, `.env.example`, and `RENDER_DEPLOYMENT.md`.
- [x] Verified **399 / 399** automated checks passing (`nextgen_features_audit.py`: 46/46, `multilingual_voice_audit.js`: 49/49, `ui_features_audit.js`: 20/20, `browser_automation_audit.js`: 57/57, `docker_verification_audit.py`: 45/45, `comprehensive_audit.py`: 155/155, `frontend_flow.js`: 11/11, `test_all.py`: 16/16).

### Phase 8 — Complete Multilingual UI (en/hi/hinglish/mr) & Simplified Voice Visit (2026-11-29)
- [x] Created Git checkpoint (`ea448f3`).
- [x] Built centralized offline-ready translation dictionary (`frontend/i18n.js`) for English, Hindi, Hinglish (speech locale `hi-IN`), and Marathi (`mr-IN`), translating all nav, KPIs, buttons, forms, errors, alerts, disclaimers, and symptoms dynamically without reload while preserving unsaved visits and persisting preference.
- [x] Added Marathi & Hinglish clarification questions and read-back in `backend/server.py`, and fixed English `"Anita is..."` stopword in `visit_parser.py` & `parser.js`.
- [x] Simplified Voice Visit screen (`frontend/index.html`, `frontend/app.js`, `frontend/style.css`): clean Ready state, Listening/Processing/Clarification (with `Not Measured` for BP & audio-echo prevention `S.speaking`), Confirmation with 3 primary actions, Saved state with `Start Next Visit`.
- [x] Bumped Service Worker cache to `asha-talk-shell-v3` (caches `/i18n.js`, removes old caches).
- [x] Verified **346 / 346** automated checks passing (`multilingual_voice_audit.js`: 39/39 PASS, `ui_features_audit.js`: 20/20 PASS, `browser_automation_audit.js`: 55/55 PASS, `docker_verification_audit.py`: 45/45 PASS, `comprehensive_audit.py`: 155/155 PASS, `frontend_flow.js`: 11/11 PASS, `test_all.py`: 16/16 PASS, `test_restart_persistence.py`: 5/5 PASS).
**Environment:** Windows 11, Docker Desktop 4.100.1, Docker Compose v5.7.1, Python 3.14.10, Node.js v24.19.0, Google Chrome 158 (Headless CDP)

---

## Completed Tasks

### Phase 1 — Architecture & Backend
- [x] Renamed project: **ASHA Talk – AI-Powered Voice-First Maternal Healthcare Assistant**
- [x] `backend/server.py` — full REST API with 7 GET + 13 POST endpoints, 1 MB body limit, path traversal block, `client_id` idempotency, environment variable pass-through
- [x] `backend/db.py` — 12-table relational SQLite schema (`/data/asha.db` in Docker, `backend/asha.db` in native) with non-destructive migrations, patient search/profile, duplicate prevention, `export_all()`
- [x] `backend/visit_parser.py` — spoken number conversion (Hindi/Hinglish/Marathi/English), `severe_headache` vs `headache` distinction, Marathi vocabulary, `is_bp_not_taken()`
- [x] `backend/risk.py` — 4-state engine (red/yellow/green/incomplete), never downgrades red/yellow for missing fields, `RULE_VERSION`, `DISCLAIMER`
- [x] `backend/llm.py` — prompt-injection-hardened AI schema, full output validation, Anthropic API key optional
- [x] `backend/referral.py` — `send_with_status()` returning `(str, bool)`, `send()` returning `str`, referral decline recording
- [x] `data/rules.json` — 10 rules including R8 (severe_headache → RED), R10 (pallor/breathlessness → yellow), version/review_status fields
- [x] `data/followup.json` — added `"incomplete": 3` days

### Phase 2 — Frontend & PWA
- [x] `frontend/index.html` — 7-section single-page app (Voice Visit, Dashboard, Patients, Risk Alerts, Follow-ups, Referrals, Settings), desktop sidebar (`#sidebar`), mobile bottom-nav (`#bottom-nav`), clinical disclaimer bar, edit form, demo chips, discard/readback buttons, duplicate patient picker
- [x] `frontend/style.css` — teal healthcare theme (`--primary: #0f766e`), mobile-first responsive, desktop sidebar at 768px+, KPI grid, risk distribution bars, all UI states
- [x] `frontend/app.js` — full 7-section controller, voice in/out, IndexedDB offline queue, local fallback parser, duplicate patient picker, edit form, task reschedule/done, referral ack/complete/decline, patient profile, export, programmatic sync and net render hooks
- [x] `frontend/idb.js` — IndexedDB wrapper (`AshaIDB`) with stores `pending_visits` and `meta` + localStorage fallback
- [x] `frontend/parser.js` — browser-side offline parser mirroring backend, including Marathi `महिन्यांची` month extraction
- [x] `frontend/sw.js` — Service Worker caching all 7 shell URLs with cache fallback for offline operation
- [x] `frontend/manifest.json` — PWA manifest (name, display: standalone, theme_color: #0f766e, icons, start_url: /)
- [x] `frontend/icon.svg` — custom teal microphone + medical cross SVG icon

### Phase 3 — End-to-End Automated Audits
- [x] `tests/test_all.py` — 16 unit tests covering all backend modules
- [x] `tests/sentences.json` — 24 multilingual test cases (Hindi, Hinglish, Marathi, English)
- [x] `tests/frontend_flow.js` — 11 integration tests verifying UI transitions, clarify flow, readback, referral preview
- [x] `tests/comprehensive_audit.py` — 155-assertion automated audit covering all endpoints, multilingual extraction, clarification, self-correction, duplicate dedup, CRUD, security
- [x] `tests/browser_automation_audit.js` — 54 real Google Chrome CDP tests covering:
  - **H5**: Service Worker registration, activation, scope, cache storage verification
  - **H6**: PWA manifest validation and installability criteria
  - **H7**: IndexedDB persistence, read/write, drafts, persistence across reloads
  - **H8**: Offline network emulation, offline caching, offline record creation, online reconnection and sync
  - **H9**: 375px mobile viewport responsiveness, no horizontal overflow, touch targets >= 48px, screenshot capture
  - **H10**: Windows startup script (`start.bat`) and database persistence across restarts
- [x] `tests/docker_verification_audit.py` — 45 automated Docker deployment tests:
  - Container build and startup with zero pip dependencies
  - Frontend asset delivery through Docker
  - Backend API execution and database operations
  - SQLite volume persistence across container restart (`docker compose restart app`)
  - SQLite volume persistence across container destruction & recreation (`docker compose down` -> `up -d`)
  - Environment variable overrides (`PORT`, `LLM_MODEL`, API keys)
  - Complete voice-to-referral workflow inside Docker
  - Container log inspection (0 errors, 0 tracebacks)

### Phase 4 — Windows & Docker Deployment
- [x] `docker-compose.yml` & `Dockerfile` — tested and verified with Docker Desktop 4.100.1
- [x] `start.bat` — Windows startup script with Python verification, automated browser launch (`start http://localhost:8000`), and server launch

### Phase 5 — Documentation
- [x] `README.md` — Docker startup instructions, architecture, feature overview, testing instructions
- [x] `ARCHITECTURE.md` — component architecture diagram, data flow, offline queue architecture, Docker volume mapping
- [x] `API_DOCUMENTATION.md` — 20 REST API endpoints with request/response schemas
- [x] `TEST_REPORT.md` — 286/286 automated pass rate across Docker & native environments
- [x] `docs/DEMO_VIDEO_SCRIPT.md` — 5-minute hackathon demo video script
- [x] `docs/SUBMISSION_CHECKLIST.md` — pre-submission checklist

---

## Final Automated Test Results

| Test Suite | Environment | Pass / Total |
|---|---|---|
| `python -m unittest discover -s tests -v` | Python unittest | **16 / 16** ✅ |
| `node tests/frontend_flow.js 8000` | Fake DOM integration test | **11 / 11** ✅ |
| `python tests/comprehensive_audit.py` | Live Docker Container | **155 / 155** ✅ |
| `node tests/browser_automation_audit.js` | Headless Chrome CDP + Docker | **54 / 54** ✅ |
| `python tests/test_restart_persistence.py` | Direct SQLite & API check | **5 / 5** ✅ |
| `python tests/docker_verification_audit.py` | Docker Compose Lifecycle & Volume | **45 / 45** ✅ |
| **GRAND TOTAL** | | **286 / 286 (100%)** ✅ |

---

## Remaining User Tests (Physical Hardware Only)

See `TEST_REPORT.md` Section 4 for the concise manual checklist:
- **H1**: Microphone permission dialog in real browser
- **H2**: Speak Hindi voice input into microphone
- **H3**: Speak Marathi voice input into microphone
- **H4**: Listen to speech synthesis readback through audio speakers
