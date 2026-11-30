# ASHA Talk — Multi-Turn Conversation & Field Completeness Workflow

## 1. Conversation State Machine
ASHA Talk shares a consistent state machine across online (`/api/process` + `frontend/app.js`) and offline (`AshaLocalParser` + `offlineProcess()`) workflows:

- `idle` → Ready for a new visit (Start Visit / Mic / Language selector / Typed fallback).
- `listening` → Active Web Speech API session (`SpeechRecognition`).
- `processing` → Parsing transcript or submitting clarification answer.
- `clarify` → Missing required field (`name` → `pregnancy_month` → `bp` → `symptoms`). Asks one localized question at a time and exposes targeted quick-action buttons (`Not Measured` for BP; `No Symptoms` and `Not Assessed` for symptoms).
- `confirm` → All required fields collected. Displays structured summary, risk banner, collapsible **Source Information** (`evidence`), and 3 primary actions (`Confirm and Save`, `Correct Information`, `Read Again`).
- `saving` → Persists visit with idempotent `client_id`.
- `referral` → Triggered when deterministic risk rules (`data/rules.json`) flag `red`. Maintains separate confirmation states for visit save vs. referral preparation vs. referral delivery.
- `paused` / `error_recovery` → Preserves unfinished `S.draft` and offers `Retry Microphone` or typed fallback without infinite retry loops.

## 2. Field Completeness Engine
| Field | Possible States | Rule |
| :--- | :--- | :--- |
| `name` | missing / provided | Required before completion; triggers duplicate picker if multiple patients share the name. |
| `pregnancy_month` | missing / `1..9` / invalid | Must be integer `1..9`. |
| `bp` | missing / measured (`sys/dia`) / `bp_not_taken` | Missing BP is never treated as normal. |
| `symptom_status` | `not_asked` / `reported` / `none_confirmed` / `unknown` | Empty `symptoms: []` with `not_asked` is never treated as confirmed absence; triggers mandatory symptom question. |

## 3. Temporal & Contextual Corrections
- Historical phrases (e.g., `"Pichli baar sir dard tha, aaj nahi hai"`) are recorded in `past_symptoms`, not `symptoms`, and `"aaj nahi"` sets `symptom_status = "none_confirmed"`.
- Negated symptoms during correction (e.g., `"Sir dard nahi hai"`) remove that symptom from `draft.symptoms` while preserving all other fields.
