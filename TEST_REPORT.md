# ASHA Talk — Automated Test Report

**Environment:** Windows (Python 3.14 + Node.js v24.19.0 + Headless Chrome CDP), `AI key set: False`, `ASHA_PUBLIC_DEMO` tested.

## Latest Suite Results (Post-Final-Edit)
| Suite | Result | Notes |
| :--- | :--- | :--- |
| `tests/conversational_parity_audit.py` | **87 passed, 0 failed** | Dev & held-out multi-turn datasets, source-linked evidence, online/offline parity |
| `tests/test_all.py` | **16/16 passed** | Core API, risk rules, idempotent sync, duplicate detection, follow-ups |
| `tests/nextgen_features_audit.py` | **86 passed, 0 failed** | Multilingual 6-lang NLU, auth/CSRF, referral lifecycle, sequential symptom workflow |
| `tests/comprehensive_audit.py` | **155 passed, 0 failed** | Full API, PWA assets, security, HTML structure, offline parser |
| `tests/frontend_flow.js` | **16/16 passed (`FRONTEND FLOW OK`)** | Real server + fake DOM multi-turn online & offline clarification |
| `tests/browser_automation_audit.js` | **57 passed, 0 failed** | Chrome CDP SW `asha-talk-shell-v12`, IndexedDB, offline sync, 375px layout |
| `tests/ui_features_audit.js` | **20 passed, 0 failed** | Desktop 1280px, tablet 800px, edit validation, launcher scripts |
| `tests/multilingual_voice_audit.js` | **50 passed, 0 failed** | All 6 languages, Marathi mid-visit switch, symptom buttons, 320–768px |
| `tests/mobile_compatibility_audit.js` | **44 passed, 0 failed** | 280px–1280px matrix, Android `not-allowed` recovery, touch targets, 3G |
| `tests/test_restart_persistence.py` | **Passed** | SQLite persistence verified across server restarts |
| `tests/docker_verification_audit.py` | **Not run (Blocked)** | Docker Desktop Linux engine pipe (`//./pipe/dockerDesktopLinuxEngine`) unavailable |

## Explicit Testing Limitations
- Physical smartphone microphone speech recognition, real hardware GPS, and real ASHA worker field usability were **not** tested in this automated environment (see `docs/PHYSICAL_DEVICE_TESTING.md`).
