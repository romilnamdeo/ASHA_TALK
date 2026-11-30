# Voice Recognition Architecture & Speech Provider Evaluation

## 1. Current Production Architecture (Web Speech API + Deterministic Multilingual Normalization)

ASHA Talk uses the browser's native `window.SpeechRecognition` / `window.webkitSpeechRecognition` (`en-IN`, `hi-IN`, `mr-IN`, `bn-IN`, `gu-IN`, plus `hi-IN` default with selectable `en-IN` for Hinglish) paired with:

- **Session-guarded recognition lifecycle (`frontend/app.js`)**: `recSessionId` stale-event fencing, immediate single-submission lock on `isFinal`, non-destructive `no-speech`/`aborted` recovery during active `clarify`/`confirm` flows, language-change aborting, and TTS-microphone overlap prevention.
- **Transcript review & diagnostics (`frontend/index.html`, `frontend/app.js`)**: Inline `Edit` and `Repeat` controls in `#transcript-box`, plus collapsible **Voice Diagnostics** (`#voice-diag-details`) showing active locale, permission state, live interim/final/normalized transcripts, parser output, and a non-destructive `Test Speech Recognition` probe.
- **6-Language Deterministic Normalization & Extraction (`backend/visit_parser.py`, `frontend/parser.js`)**: Regional numeral transliteration (Devanagari/Bengali/Gujarati digits), spoken BP phrases (`"150 बटा 100"`, `"डेढ़ सौ बाय सौ"`, `"दीडशे बाय शंभर"`, `"দেড়শ বাই একশো"`, `"દોઢસો બાય સો"`), pregnancy months, symptom keywords, and negation/unknown handling.

## 2. Alternative Speech Provider Comparison

| Provider / Engine | 6-Language Accuracy (Rural Indian Accents) | Latency | Memory / Hosting (Render Free 512 MB) | Cost & Privacy |
| :--- | :--- | :--- | :--- | :--- |
| **Web Speech API (Chrome Android)** | High for Hindi/English; moderate for Marathi/Bengali/Gujarati & code-switched Hinglish | ~300–700 ms (streaming) | 0 MB server RAM; runs client-side | Free; audio processed by Google speech service |
| **OpenAI Whisper / `faster-whisper`** | Good for `hi`/`en`; noticeably weaker on `mr`, `bn`, `gu` & Hinglish without fine-tuning | 1.5–4 s (CPU) | `small`/`medium` models exceed 512 MB RAM (needs 2–4 GB) | Free self-hosted; full audio privacy |
| **AI4Bharat IndicConformer** | Strongest open-source accuracy across `hi`, `mr`, `bn`, `gu` | ~500–1200 ms (GPU/ONNX) | 1.5–3 GB RAM; incompatible with Render Free 512 MB | Open-source; full audio privacy |
| **Bhashini (ULCA / Government of India)** | Very strong across all 22 scheduled Indian languages including `hi`, `mr`, `bn`, `gu` | ~400–900 ms (cloud API) | 0 MB server RAM (REST/WebSocket proxy) | Free/subsidized with approved API credentials |
| **Sarvam AI (Saarika / Bulbul)** | Purpose-built for Indian languages & Hinglish code-switching | ~300–600 ms (streaming API) | 0 MB server RAM (cloud API) | Paid per-minute; requires API key |

## 3. Recommendation

- **Default zero-key deployment (Render Free / Docker):** Keep Web Speech API with strict session lifecycle guards, Hinglish `hi-IN`/`en-IN` locale toggle, regional BP/symptom normalization, and the `Edit` transcript fallback.
- **Production upgrade path:** Integrate **Bhashini** (for public-sector ASHA deployments) or **Sarvam AI** as an optional server-side ASR adapter behind an environment flag (`ASR_PROVIDER`), keeping Web Speech API and typed/edited input as instant fallbacks.
