# Multilingual Support Matrix — ASHA Talk

ASHA Talk supports **6 Indian languages / speech modes** end-to-end across UI translation (`frontend/i18n.js`), deterministic NLU extraction (`backend/visit_parser.py` & `frontend/parser.js`), missing-field voice clarification (`backend/server.py`), spoken read-back, voice commands (`frontend/commands.js`), and daily spoken briefings (`/api/briefing`).

---

## Language Support Matrix

| Language | UI Code | Speech Recognition Locale | Full UI Translation | Parser (BP, Month, Symptoms, Negation) | Clarification Questions | Spoken Read-Back | Daily Briefing & Voice Commands |
|---|---|---|---|---|---|---|---|
| **Hindi** | `hi-IN` | `hi-IN` | ✅ | ✅ | ✅ | ✅ | ✅ |
| **Hinglish** | `hinglish` | `hi-IN` | ✅ | ✅ | ✅ | ✅ | ✅ |
| **Marathi** | `mr-IN` | `mr-IN` | ✅ | ✅ | ✅ | ✅ | ✅ |
| **Bengali** | `bn-IN` | `bn-IN` | ✅ | ✅ | ✅ | ✅ | ✅ |
| **Gujarati** | `gu-IN` | `gu-IN` | ✅ | ✅ | ✅ | ✅ | ✅ |
| **English** | `en-IN` | `en-IN` | ✅ | ✅ | ✅ | ✅ | ✅ |

---

## Script & Numeral Normalization
- **Devanagari (`०-९`)** for Hindi & Marathi
- **Bengali (`০-৯`)** for Bengali
- **Gujarati (`૦-૯`)** for Gujarati
- **Spoken number words** in all 6 languages (e.g., `सात` / `सहा` / `সাত` / `સાત` / `seven`)
- **Spoken BP separators**: `by`, `बाय`, `बटा`, `বাই`, `બાય`, `/`
- **Not-measured phrases**: `"not taken"`, `"nahi liya"`, `"मोजले नाही"`, `"মাপা হয়নি"`, `"માપ્યું નથી"`

---

## Important Note on Accuracy Reporting
- **Text-transcript NLU accuracy** is measured deterministically on our 50-sentence multilingual benchmark (`tests/benchmark_50.json`, 25 dev + 25 held-out).
- **Live microphone speech recognition (WER)** depends on the browser's Web Speech API (`SpeechRecognition` / `webkitSpeechRecognition`) and device microphone quality; ASHA Talk logs real `onstart`, `onaudiostart`, `onspeechstart`, `onresult`, `onerror`, and `onend` events in **Settings → Microphone & Speech Diagnostic**.
