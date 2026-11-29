# Offline & Modular Speech Recognition Setup — ASHA Talk

ASHA Talk uses a **modular speech provider architecture** (`backend/speech_provider.py`) so the default Docker image stays lightweight and zero-dependency while allowing optional local offline Speech-to-Text (STT).

---

## 1. Supported Speech Providers
Check live provider status anytime at `GET /api/stt/status` or in **Settings → Speech Recognition Providers**:

| Provider ID | Mode | Requirements | Default Status |
|---|---|---|---|
| `browser_web_speech` | Browser Web Speech API (`SpeechRecognition` / `webkitSpeechRecognition`) | Google Chrome / Edge + internet connection | **Primary (Ready)** |
| `local_offline_stt` | Optional local Whisper / Vosk engine via `POST /api/stt` | Local `faster-whisper` or `vosk` + downloaded language model | Optional (`501` fallback if not installed) |
| `manual_text` | Typed text / Demo chips / Quick buttons | None (100% offline) | **Always Available** |

---

## 2. How `POST /api/stt` Works
- Accepts raw WAV audio (`audio/wav`) with optional `X-Language` header (`hi-IN`, `mr-IN`, `bn-IN`, `gu-IN`, `en-IN`).
- If `ASHA_OFFLINE_STT_ENGINE` (`whisper` or `vosk`) is configured and the corresponding model is installed, `backend/speech_provider.py` transcribes locally and returns:
  ```json
  { "ok": true, "transcript": "...", "provider": "local_offline_stt", "latency_ms": 142 }
  ```
- If no local model is installed, it returns HTTP `501` with a clear fallback message instructing the frontend to use Web Speech API or manual text entry.

---

## 3. Enabling Optional Local Offline STT (Advanced)
1. Install `faster-whisper` or `vosk` in your Python environment (not bundled in the default slim Docker image to keep image size small).
2. Download the desired Indian language model (e.g. Vosk `vosk-model-small-hi-0.22` or Whisper `small`).
3. Set environment variables:
   ```bash
   ASHA_OFFLINE_STT_ENGINE=vosk
   ASHA_VOSK_MODEL_PATH=/models/vosk-model-small-hi-0.22
   ```
4. Restart the server and verify `GET /api/stt/status` shows `offline_stt_ready: true`.
