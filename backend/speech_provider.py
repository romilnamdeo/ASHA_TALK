"""Modular speech recognition provider interface for ASHA Talk.
Supports:
  1. Browser Web Speech API (online browser mode)
  2. Optional local offline STT server or installed library (Whisper.cpp / Faster-Whisper / Vosk)
  3. Manual text input fallback
Never silently downloads large models or retains raw audio files."""
import json
import os
import shutil
import tempfile
import time
import urllib.request


def _check_local_url():
    url = os.environ.get("LOCAL_STT_URL", "").strip()
    if not url:
        return None
    return url


def _check_python_pkg(name):
    try:
        __import__(name)
        return True
    except Exception:
        return False


def status():
    local_url = _check_local_url()
    has_faster_whisper = _check_python_pkg("faster_whisper")
    has_vosk = _check_python_pkg("vosk")
    has_whisper_cli = bool(shutil.which("whisper") or shutil.which("whisper-cli"))

    offline_ready = bool(local_url or has_faster_whisper or has_vosk or has_whisper_cli)
    active_local = (
        "local_http (" + local_url + ")" if local_url
        else ("faster-whisper" if has_faster_whisper
              else ("vosk" if has_vosk
                    else ("whisper-cli" if has_whisper_cli else None)))
    )

    return {
        "providers": [
            {
                "id": "browser_web_speech",
                "name": "Browser Web Speech API",
                "mode": "online_browser",
                "available": True,
                "note": "Works in Chrome/Edge with internet access; requires no local model.",
            },
            {
                "id": "local_offline_stt",
                "name": "Local Offline STT (Optional Whisper.cpp / Faster-Whisper / Vosk)",
                "mode": "local_laptop_server",
                "available": offline_ready,
                "engine": active_local,
                "setup_hint": "See OFFLINE_SPEECH_SETUP.md to run an optional local Whisper/Vosk server and set LOCAL_STT_URL.",
            },
            {
                "id": "manual_text",
                "name": "Manual Text Input",
                "mode": "fully_offline",
                "available": True,
                "note": "Always available offline on phone or desktop.",
            },
        ],
        "offline_stt_ready": offline_ready,
        "active_local_engine": active_local,
    }


def transcribe_audio(audio_bytes, language="hi-IN"):
    """Transcribe WAV audio using an explicitly configured local offline engine.
    Raw audio is never retained after processing."""
    if not audio_bytes:
        return 400, {"ok": False, "error": "empty audio payload"}

    local_url = _check_local_url()
    t0 = time.perf_counter()

    if local_url:
        try:
            req = urllib.request.Request(
                local_url,
                data=audio_bytes,
                headers={"Content-Type": "audio/wav", "X-Language": language},
            )
            with urllib.request.urlopen(req, timeout=20) as r:
                data = json.loads(r.read().decode("utf-8"))
            return 200, {
                "ok": True,
                "transcript": (data.get("text") or data.get("transcript") or "").strip(),
                "provider": "local_http",
                "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
            }
        except Exception as e:
            return 502, {"ok": False, "error": "local STT server unreachable: " + type(e).__name__}

    if _check_python_pkg("faster_whisper"):
        tmp_path = None
        try:
            from faster_whisper import WhisperModel
            model_name = os.environ.get("WHISPER_MODEL", "small")
            model = WhisperModel(model_name, device="cpu", compute_type="int8")
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tf:
                tf.write(audio_bytes)
                tmp_path = tf.name
            lang_short = (language or "hi").split("-")[0]
            segments, _ = model.transcribe(tmp_path, language=lang_short)
            text = " ".join(seg.text.strip() for seg in segments).strip()
            return 200, {
                "ok": True,
                "transcript": text,
                "provider": "faster-whisper (" + model_name + ")",
                "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
            }
        except Exception as e:
            return 500, {"ok": False, "error": "faster-whisper error: " + type(e).__name__}
        finally:
            if tmp_path and os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except Exception:
                    pass

    return 501, {
        "ok": False,
        "available": False,
        "setup_required": True,
        "error": "No local offline STT engine is installed or configured. Set LOCAL_STT_URL or see OFFLINE_SPEECH_SETUP.md.",
    }
