# ASHA Talk — Product Benchmark & Gap Analysis

> **Scope & Epistemic Note:** This benchmark summarizes publicly available product documentation, published research descriptions, and public source repositories. It explicitly distinguishes between **officially documented capabilities**, **marketing claims**, **research findings**, **public source-code implementations**, **independently verified ASHA Talk behavior**, and **proposed/unimplemented features**. ASHA Talk is an independent hackathon demonstration prototype and is **not** affiliated with or endorsed by any referenced platform.

---

## 1. Community Healthcare Platforms

| Product | Reference URL | Target Users | Relevant Functionality (Documented) | Strengths | Limitations for ASHA Talk Scope | ASHA Talk Status | Needs Improvement? | Complexity | Rural India Suitability | Hackathon Demo Value |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **CommCare (Dimagi)** | https://commcare.dimagi.com/ | CHWs, NGOs, public health programs | Offline-first case management, longitudinal client tracking, multimedia job aids, IMCI/clinical decision support, DHIS2 integration | Mature offline-first sync, proven in low-connectivity rural deployments | Heavy form-driven UI rather than natural voice-first capture; commercial licensing at scale | Offline-first IndexedDB + longitudinal patient profiles implemented; voice-first NLU is original | Yes — improve offline sync status clarity & conflict visibility | Medium | High | High |
| **Community Health Toolkit (CHT)** | https://docs.communityhealthtoolkit.org/ | Frontline CHWs, supervisors (DPG) | Offline-first PWA/Android, task scheduling, automated alerts, bidirectional messaging, SMS fallback, DHIS2 sync | Action-oriented task lists, clean supervision & referral loops, open-source DPG | Requires CouchDB/PouchDB infrastructure; SMS gateway not feasible in key-free demo | Actionable dashboard, follow-ups, and referral lifecycle implemented | Yes — enrich referral lifecycle states & task reschedule/cancel reasons | Medium | Very High | High |
| **OpenSRP** | https://opensrp.io/ | Frontline RMNCH workers | Smart digital registers, household-to-individual tracking, work-planning, OpenHIE/FHIR interoperability | Purpose-built to replace paper RMNCH registers | Heavy Java/Android client & server stack; form-centric | Smart longitudinal register & duplicate check implemented | Yes — strengthen disambiguation & historical vs. current separation | Medium | High | Medium |
| **DHIS2 Tracker** | https://dhis2.org/tracker/ | National HMIS, district/facility staff | Case-based longitudinal tracking, Android offline capture, aggregate indicator reporting | Global standard for national health reporting | Primarily an aggregate/program database; complex setup; not voice-first | Aggregate stats & export JSON/CSV implemented | No (full DHIS2 sync is out of scope for lightweight prototype) | High | Medium (backend) | Low |
| **OpenMRS** | https://openmrs.org/ | Clinic/hospital clinicians | Full facility EMR, lab orders, complex clinical charting, FHIR | Deep clinical data model for PHCs/hospitals | Facility-centric EMR; too heavy for ASHA home visits | Patient timeline & history implemented without facility bloat | No — hospital EMR features intentionally excluded | High | Low (for ASHA field use) | Low |
| **MEDplat (Argusoft)** | https://www.medplat.org/ | State-scale FLWs (ASHAs, ANMs, MOs) | Low-code CPHC platform powering TeCHO+ / eKavach, high-risk pregnancy (HRP) flagging, supervisor dashboards | Proven mega-scale Indian state deployments, FHIR-compliant | Enterprise low-code platform; not lightweight for standalone demo | Deterministic HRP rules (`rules.json`) + follow-ups implemented | Yes — add optional lightweight simulated ANM/supervisor review view | Medium | Very High | High |

---

## 2. Indian Frontline Healthcare Initiatives

| Product | Reference / Documentation | Target Users | Relevant Functionality | Strengths | Limitations | ASHA Talk Status | Needs Improvement? | Complexity | Rural India Suitability | Hackathon Demo Value |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **mSakhi (IntraHealth)** | Public IntraHealth program docs | ASHAs in UP, Jharkhand, MP | Digital job aid & maternal EMR, ANC/IFA/TT visit schedulers, danger-sign identification, referral guidance | Built specifically for low-literacy ASHAs with audio-visual aids | Form/tap-driven navigation | Voice-first + 6-language TTS + danger-sign alerts implemented | Yes — improve structured visit summary & print/share referral | Low | Very High | High |
| **ImTeCHO / TeCHO+** | Published Gujarat mHealth studies & MEDplat docs | ASHAs, ANMs, PHC Medical Officers | Daily home-visit workplans, HRP risk stratification, PHC alerts, supportive supervision dashboards | Research-backed workplan & supervision loop | State-wide government infrastructure dependency | Workplan dashboard, overdue/today/urgent tasks implemented | Yes — clearer referral lifecycle & optional simulated supervisor view | Medium | Very High | High |
| **ASHA Sangini** | Public state FLW supervision program docs | ASHA Facilitators / Block Coordinators | Monitoring ASHA home-visit coverage, maternal registrations, incentive tracking | Bridges ASHA-to-supervisor accountability | Administrative/incentive focus; not a visit documentation tool | Export & audit logs implemented | Optional — lightweight simulated supervisor review only | Low | Medium | Low |
| **mMitra (ARMMAN)** | https://armman.org/ (public program docs) | Pregnant women & new mothers | Timed preventive maternal voice calls (even on feature phones) | Direct-to-beneficiary voice reach | Beneficiary education only, not ASHA visit documentation | Out of scope (ASHA-facing tool) | Unsuitable for current prototype | High | High | Low |

---

## 3. Professional AI Clinical Documentation Platforms

| Product | Reference URL | Target Users | Relevant Functionality | Strengths | Limitations for Rural ASHA Use | ASHA Talk Status | Needs Improvement? | Complexity | Rural India Suitability | Hackathon Demo Value |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Abridge** | https://www.abridge.com/product | Hospital/outpatient clinicians | Ambient clinical scribe with **Linked Evidence** (maps generated note items back to exact transcript spans & audio) | High auditability & clinician trust via source-linked verification | Enterprise Epic integration, cloud-only, English/US clinical focus, heavy audio storage | Raw transcript stored per visit | **Missing & essential (P1)** — add field-level source-linked evidence (`evidence` map + collapsible "How this was recorded" UI, without raw audio or fake confidence %) | Low–Medium | Very High (transparency) | Very High |
| **Heidi Health** | https://www.heidihealth.com/ | Clinicians & practices | Structured editable clinical summaries (SOAP/letters/referrals) from transcripts | Fast editable summary & referral letter generation | Cloud SaaS, English-centric, no offline mode | Basic readback + referral text implemented | **Partially implemented (P1)** — add structured editable visit summary before saving | Low | High | High |
| **Microsoft Dragon Copilot** | Microsoft Health public docs | Enterprise health systems | Ambient capture + structured discrete data mapping (orders, flowsheets) | Deep EHR discrete-field binding | Proprietary enterprise cloud & licensing | Discrete structured fields (`name`, `pregnancy_month`, `bp`, `symptoms`) implemented | Already implemented | N/A | Low (cost/cloud) | Low |
| **Suki AI** | https://www.suki.ai/ | Clinicians | Voice commands + structured note generation | Voice-first command execution | US EHR ecosystem, cloud-only | Voice commands (`commands.js`) + structured extraction implemented | Already implemented | N/A | Low | Medium |
| **Nabla** | https://www.nabla.com/ | Outpatient clinicians | Frictionless browser/mobile mic capture, privacy-first note generation, accuracy evals | Lightweight mic workflow + evaluation rigor | Cloud-dependent, no Indian regional offline parser | Lightweight web/PWA + 50/100-case eval benchmarks implemented | Yes — add multi-turn conversational dataset & online/offline parity contract tests | Medium | High | High |

---

## 4. Independent & Hackathon Reference Projects

| Repository | URL | Focus & Public Patterns | Strengths | Limitations | Lessons Adapted (Original Implementation) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **ASHA-Copilot** | https://github.com/ayushr27/ASHA-Copilot | Multilingual ASHA voice assistant concept | Focus on regional-language ASHA assistance | Early prototype scope | Keep regional language + deterministic safety rules separate from LLM |
| **SAHAYA** | https://github.com/Mithran-MV/SAHAYA | Rural community health assistant | Community triage framing | Limited offline/multi-turn state machine | Strengthen multi-turn state machine & offline parity |
| **rural-health-ai** | https://github.com/DhavalG-code/rural-health-ai | Deterministic rules + AI extraction for rural health | Avoids LLM clinical hallucination via deterministic rules | Lacks longitudinal follow-up & PWA sync | Preserve `rules.json` deterministic triage + add source-linked evidence |

---

## 5. Feature Classification for ASHA Talk

### Already Implemented and Working
- 6-language UI & TTS/STT support (`hi-IN`, `hinglish`, `en-IN`, `mr-IN`, `bn-IN`, `gu-IN`).
- Deterministic visit parser (`backend/visit_parser.py`) + offline browser parser (`frontend/parser.js`) + optional Claude extraction (`backend/llm.py`) with evidence verification.
- Sequential multi-turn clarification including mandatory `symptom_status` (`not_asked`, `reported`, `none_confirmed`, `unknown`).
- Deterministic risk rules (`data/rules.json`) & follow-up rules (`data/followup.json`), never delegating clinical thresholds to AI.
- Longitudinal patient profiles, duplicate-name warnings, IndexedDB offline queue, Service Worker shell caching (`asha-talk-shell-v11`), PBKDF2 auth, CSRF protection, audit logs, consent records, and public demo isolation (`ASHA_PUBLIC_DEMO=1`).
- Mobile responsiveness (280px–1280px) & Android Chrome `not-allowed` / `ERROR_RECOVERY` handling.

### Partially Implemented (Targeted for Upgrade)
- **Temporal vs. current symptom disambiguation (P0)**: `parse_symptoms_detailed` tracks `past` symptoms, but `"Pichli baar sir dard tha, aaj nahi hai"` and ambiguous temporal phrases need explicit handling so historical symptoms are never recorded as current and ambiguous cases trigger clarification.
- **Contextual symptom removal & identity correction (P0)**: Adding symptoms works, but `"Sir dard nahi hai"` during correction needs to remove an existing symptom cleanly from `S.draft.symptoms`, and `"Saat nahi, aath mahine"` / `"Nahi, naam Suman hai"` must update only the corrected field.
- **Source-linked extraction (P1)**: Raw text is stored per visit, but field-level evidence (`value`, `source_fragment`, `input_mode`, `clarified`, `confirmed`) is not yet surfaced in a collapsible "How this was recorded" panel on the confirmation screen.
- **Structured editable visit summary & confirmation safety (P1)**: Confirmation shows 4 rows; needs a structured summary preview and explicit separation of visit confirmation vs. referral preparation vs. referral delivery.
- **Follow-up & referral lifecycle tracking (P2)**: Needs reschedule/cancellation reason capture, explicit referral lifecycle labels (including simulated acknowledgement labeling), and browser-native printable referral summary.
- **Offline sync status clarity (P2)** & **Online/Offline parity contract tests (P0/P5)**.

### Missing and Essential (Implemented in This Cycle)
- Field-level `evidence` tracking + collapsible "Source Information / How this was recorded" panel (inspired by Abridge Linked Evidence, without raw audio or fabricated confidence percentages).
- Temporal-vs-current symptom guard + contextual symptom removal in corrections.
- Multi-turn conversational dev/held-out dataset + online/offline parser parity contract tests.

### Missing but Optional (P4 — Lightweight Only)
- Lightweight printable referral summary (`window.print()` CSS + button).
- Optional simulated ANM/Supervisor review modal/panel reusing existing auth/demo boundaries, clearly labeled as simulated.

### Unsuitable for the Current Prototype (Intentionally Excluded)
- Full hospital EMR / lab / inpatient modules (OpenMRS).
- National DHIS2 / ABDM / Aadhaar mandatory integration or fake government IDs.
- Heavyweight server-side Whisper/Vosk models on Free-tier hosting (kept modular/documented in `stt.py` & `docs/FUTURE_ROADMAP.md`).
- Automated clinical diagnosis, prescription generation, or direct-to-patient outbound SMS/voice-call campaigns (mMitra).
