# ASHA Talk — Submission Checklist

- [x] Renamed consistently to **ASHA Talk** with tagline and clinical disclaimer banner.
- [x] Works without `.env` or any API keys (`python backend/server.py` -> `http://localhost:8000`).
- [x] Relational SQLite schema with persistence (`backend/db.py`) and safe migrations.
- [x] Multilingual parser (`hi-IN`, `mr-IN`, `en-IN`), spoken number conversion, `severe_headache`, and `"BP not taken"`.
- [x] Deterministic risk engine (`red`, `yellow`, `green`, `incomplete`) separate from AI.
- [x] PWA (`manifest.json`, `sw.js`, `icon.svg`), IndexedDB offline queue (`idb.js`), and browser fallback parser (`parser.js`).
- [x] All 16 backend unit/API tests and 11 `frontend_flow.js` assertions passing.
- [x] `start-docker.bat`, `stop-docker.bat`, `start.bat`, `Dockerfile`, `docker-compose.yml`, `.env.example`, and all documentation created.
- [x] Docker build and deployment verified: Docker Compose up/down, volume persistence, container restarts & recreation tests passing (307/307 total automated checks PASS).
- [ ] Manual microphone & speech-synthesis check in Google Chrome (requires physical microphone hardware and human speech).
