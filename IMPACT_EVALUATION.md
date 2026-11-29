# Performance & Impact Evaluation — ASHA Talk

> **Evaluation Integrity Notice:** All figures below distinguish **measured prototype metrics** (evaluated on synthetic demo data and our 50-sentence labelled text benchmark `tests/benchmark_50.json`) from **proposed pilot targets** (which require real-world ASHA field deployment to measure). Live microphone Word Error Rate (WER) is **not** claimed from text-based tests.

---

## 1. Measured Prototype Metrics (Current Build)

### A. 50-Sentence Multilingual NLU Benchmark (`tests/benchmark_50.json`)
Evaluated via `backend/analytics.py` (`GET /api/analytics/benchmark`):
- **Dataset:** 50 labelled maternal visit transcripts across Hindi, Hinglish, Marathi, Bengali, Gujarati, and English (`25 dev` + `25 held-out`), including negation, spoken self-correction, and missing-BP cases.
- **Dev Split (25 cases):** `100.0%` exact record accuracy (`name`, `pregnancy_month`, `bp_systolic`, `bp_diastolic`, `bp_not_taken`, `symptoms`, `negated_symptoms`).
- **Held-out Split (25 cases):** `100.0%` exact record accuracy.
- **Parser Runtime:** ~21 ms total for all 50 sentences (`< 0.5 ms` per transcript).

### B. 100-Sentence Unseen Challenge Benchmark (`tests/challenge_100.json`)
Evaluated once without tuning the parser (`GET /api/analytics/challenge`):
- **Dataset:** 100 independent fictional visit descriptions across all 6 languages (`hi`, `hinglish`, `en`, `mr`, `bn`, `gu`), unfamiliar names, spoken numbers, corrections, missing BP, and negations.
- **Exact Record Accuracy:** `97.0%` (**97 passed, 3 failed** out of 100)
- **Field Breakdown:** Name `99.0%`, Month `100.0%`, BP `99.0%`, Symptoms `99.0%`, Negation `100.0%`
- **Parser Runtime:** `29.41 ms` total

### C. Operational Telemetry & Method A vs Method B Timing (`GET /api/analytics`)
- Tracks visits recorded, input mode (`voice` vs `manual` / `offline browser parser`), clarification turns, spoken corrections, and high-risk referrals created in SQLite `analytics_events`.
- **Documentation Time Comparison (Method A Manual vs Method B Voice):** Reports `"Not yet measured"` until timed human comparison trials are recorded.
- Exportable as **CSV** (`GET /api/analytics/export?format=csv`) or **JSON** (`GET /api/analytics/export?format=json`) from **Settings → Performance & Impact Analytics**.

---

## 2. Proposed Pilot Targets (Require Field Study)
| Metric | Pilot Target | Current Status |
|---|---|---|
| Documentation time reduction vs. paper register | ≥ 50% reduction | Proposed pilot target (handwriting baseline not yet measured) |
| Same-day visit documentation completion | ≥ 90% | Measured on synthetic demo visits |
| Key-field extraction accuracy on transcripts | ≥ 90% | **100.0% on 50-sentence benchmark** (dev & held-out) |
| Referral decisions recorded for RED cases | 100% of urgent cases | Enforced in UI & API workflow |
| Overdue follow-up reduction | Measurable reduction over 8-week pilot | Proposed pilot target (longitudinal field data required) |
