# ASHA Talk — Automated Test Report

**Environment:** Windows (Python 3.14 + Node.js v24.19.0 + Headless Chrome CDP + Docker Desktop Engine 29.9.3), `AI key set: False`, `ASHA_PUBLIC_DEMO` tested.

## Latest Suite Results (Post-Final-Edit, Against Docker Container)
| Suite | Result | Notes |
| :--- | :--- | :--- |
| `tests/docker_verification_audit.py` | **46 passed, 0 failed** | Container build, `/healthz`, volume persistence across restart & `down`/`up`, voice-to-referral |
| `tests/auth_notifications_audit.py` | **26 passed, 0 failed** | Login, remember_me, password change, demo isolation (2 sessions), cross-account auth (patients/tasks/referrals/notifications), ANM review, SQLite dedup |
| `tests/test_all.py` | **16/16 passed** | Core API, risk rules, idempotent sync, duplicate detection, follow-ups |
| `tests/conversational_parity_audit.py` | **164 passed, 0 failed** | Dev & held-out multi-turn datasets, 6-language spoken BP/symptom normalization (dev + held-out + edge separators/digits), clause-boundary symptom negation parity, evidence, online/offline parity |
| `tests/nextgen_features_audit.py` | **86 passed, 0 failed** | Multilingual 6-lang NLU, auth/CSRF, referral lifecycle, sequential symptom workflow |
| `tests/comprehensive_audit.py` | **155 passed, 0 failed** | Full API, PWA assets, security, HTML structure, offline parser |
| `tests/frontend_flow.js` | **16/16 passed (`FRONTEND FLOW OK`)** | Real server + fake DOM multi-turn online & offline clarification |
| `tests/browser_automation_audit.js` | **58 passed, 0 failed** | Chrome CDP SW `asha-talk-shell-v21`, IndexedDB scope isolation, offline sync, 375px layout |
| `tests/ui_features_audit.js` | **46 passed, 0 failed** | Login view, Explore Demo, notif drawer, account menu, computed-CSS visibility, mocked 6-lang `SpeechRecognition`, end-to-end ANM referral report (`referral_done`) |
| `tests/multilingual_voice_audit.js` | **50 passed, 0 failed** | All 6 languages, Marathi mid-visit switch, symptom buttons, 320–768px |
| `tests/mobile_compatibility_audit.js` | **44 passed, 0 failed** | 280px–1280px matrix, Android `not-allowed` recovery, touch targets, 3G |

## Explicit Testing Limitations
- Physical smartphone microphone speech recognition, real hardware GPS, and actual Android OS lock-screen notifications were **not** tested in this automated environment (see `docs/PHYSICAL_DEVICE_TESTING.md`).
- Render Free-tier SQLite storage is ephemeral across service restarts/redeploys, unlike local Docker named volume `asha_data` which persists across container restarts and `docker compose down`/`up`.
