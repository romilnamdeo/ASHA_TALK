# ASHA Talk — API Documentation

Base URL: `http://localhost:8000` (all JSON responses use UTF-8, `MAX_BODY_BYTES = 1 MB`).

## GET Endpoints
- `GET /healthz` — Health check (`{"ok": true, "app": "ASHA Talk"}`).
- `GET /api/config` — Returns AI key status, Telegram status, STT info, rule version, and app version.
- `GET /api/rules` — Returns configured deterministic risk rules, rationale, version, and review status.
- `GET /api/dashboard?today=YYYY-MM-DD` — Returns KPI stats (`total_patients`, `total_visits`, `urgent_count`, `today_count`, `overdue_count`, `pending_referrals`, `completed_count`, `risk_distribution`), categorized follow-ups, referrals, alerts, and recent activity.
- `GET /api/patients?q=<query>&village=<village>` — Lists/searches registered patients.
- `GET /api/patients/<id>` — Returns full patient profile, visit history, tasks, and referrals.
- `GET /api/export` — Exports all synthetic records as JSON.

## POST Endpoints
- `POST /api/process` — Extracts structured fields from `{ "text", "language", "draft", "answering" }`. Returns `{ "record", "source", "notes", "complete", "next_question", "duplicate_patients", "risk", "readback_hi", "readback_en" }`.
- `POST /api/classify` — Classifies confirmation speech `{ "text" }` into `"yes" | "no" | "correction" | "unknown"`.
- `POST /api/visits` — Saves a confirmed visit `{ "client_id", "record", "raw_text", "language", "source", "asha_name", "village" }`. Idempotent on `client_id`.
- `POST /api/patients` — Registers a patient `{ "name", "village", "age", "phone", "pregnancy_month" }`.
- `POST /api/referrals` — Creates referral preview (and sends via Telegram only if configured) `{ "visit_id", "lat", "lng", "landmark", "village", "asha_name", "asha_phone" }`.
- `POST /api/referrals/decline` — Records a declined referral decision `{ "visit_id", "reason", "asha_name" }`.
- `POST /api/referrals/<id>/ack` — Marks referral `acknowledged`.
- `POST /api/referrals/<id>/complete` — Marks referral `completed`.
- `POST /api/tasks/<id>/done` — Marks follow-up task `done`.
- `POST /api/tasks/<id>/reschedule` — Reschedules follow-up `{ "due_date": "YYYY-MM-DD" }`.
- `POST /api/demo/seed` — Seeds 7 synthetic demo visits across 6 fictional patients.
- `POST /api/demo/reset` — Clears all records from the database.
