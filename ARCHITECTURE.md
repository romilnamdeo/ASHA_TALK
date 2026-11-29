# ASHA Talk — Architecture Overview

**ASHA Talk** is a lightweight, voice-first maternal healthcare assistant designed for low-end Android phones and ordinary laptops. It runs using only the Python standard library on the backend and vanilla HTML/CSS/JS + PWA on the frontend—requiring **zero** external API keys or pip dependencies to operate.

## System Diagram

```mermaid
flowchart TD
    U["ASHA Worker (Chrome / Android PWA)"] -->|Web Speech API / Typed| FE["Frontend (index.html, app.js)"]
    FE -->|Online| API["Python HTTP Server (backend/server.py)"]
    FE -->|Offline Fallback| LP["Browser Parser (frontend/parser.js)"]
    LP -->|Queue Confirmed Visit| IDB["IndexedDB (frontend/idb.js)"]
    IDB -->|Auto-Sync on Reconnect| API

    API -->|Optional Key Set| LLM["Anthropic Extraction (backend/llm.py)"]
    LLM -->|Fallback on Error/No Key| VP["Deterministic Parser (backend/visit_parser.py)"]
    API --> VP
    API --> RISK["Deterministic Risk Engine (backend/risk.py + data/rules.json)"]
    API --> DB["SQLite Relational DB (backend/db.py)"]
    API --> REF["Referral Builder (backend/referral.py)"]
    REF -->|Optional Key Set| TG["Telegram Bot API"]
```

## Key Design Decisions
1. **Separation of Extraction and Medical Risk**: AI (optional) or regex/dictionary rules only extract structured fields (`name`, `pregnancy_month`, `bp_systolic`, `bp_diastolic`, `symptoms`). Medical risk (`red`, `yellow`, `green`, `incomplete`) is **always** evaluated deterministically by `backend/risk.py` using `data/rules.json`.
2. **Offline-First PWA**: A Service Worker (`sw.js`) caches the application shell. When offline, `parser.js` parses typed/captured text locally, `idb.js` stores confirmed visits with a unique `client_id` in IndexedDB, and `app.js` syncs idempotently when connectivity returns.
3. **Relational SQLite with Safe Migrations**: `db.py` manages 12 normalized tables and runs non-destructive `ALTER TABLE` migrations on startup.
