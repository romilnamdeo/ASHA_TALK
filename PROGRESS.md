# ASHA Talk — Development Progress

## Latest Baseline
- **Branch:** `main`
- **Service Worker:** `asha-talk-shell-v16`
- **Live URL:** `https://asha-talk.onrender.com`

## Completed Milestones
1. **Product Benchmarking (`docs/PRODUCT_BENCHMARK.md`)**: Benchmarked CommCare, CHT, OpenSRP, DHIS2 Tracker, OpenMRS, MEDplat, mSakhi, ImTeCHO/TeCHO+, ASHA Sangini, mMitra, Abridge, Heidi Health, Dragon Copilot, Suki AI, Nabla, and open-source ASHA prototypes.
2. **P0 — Multi-Turn Symptom & Temporal Conversation Engine**:
   - Mandatory sequential `symptom_status` (`not_asked`, `reported`, `none_confirmed`, `unknown`) across backend and offline browser parser.
   - Temporal vs. current symptom disambiguation (`"Pichli baar sir dard tha, aaj nahi hai"`).
   - Contextual symptom removal (`"Sir dard nahi hai"`) and identity/month corrections.
   - Online vs. offline parity verified by `tests/conversational_parity_audit.py`.
3. **P1/P2 — Source-Linked Extraction, Structured Summary & Printable Referral**:
   - Field-level `evidence` tracking (`value`, `source_fragment`, `input_mode`, `clarified`, `confirmed`) without fabricated confidence scores.
   - Collapsible **Source Information (How this was recorded)** and structured visit summary on confirmation screen.
   - Browser-native printable referral summary (`#ref-print` + `@media print`).
4. **Datasets & Automated Verification**:
   - Separate `data/conversational_dev.json` and `data/conversational_heldout.json`.
   - All 9 native/browser/parity suites passing after final edits.
