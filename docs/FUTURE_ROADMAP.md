# ASHA Talk — Future Roadmap & Architecture Notes

## Planned / Unimplemented Capabilities
1. **Offline On-Device Speech Recognition (STT)**:
   - Current prototype uses browser Web Speech API (`SpeechRecognition`) which requires connectivity on most Android devices, plus deterministic/typed offline fallback.
   - `backend/stt.py` provides a modular provider interface (`web_speech`, `whisper_local`, `vosk_local`). Installing Vosk (~40–50 MB per Indian language) or Whisper (`faster-whisper`) requires >512 MB RAM and is deferred from the Free-tier Render deployment.
2. **ANM / PHC Bidirectional Integration**:
   - Current public demo runs in preview-only mode (`ASHA_PUBLIC_DEMO=1`). Real Telegram/SMS/FHIR/RCH portal integration requires authorized government credentials and formal clinical/privacy review.
3. **Clinical & Usability Validation**:
   - Predefined rules (`data/rules.json`, `data/followup.json`) are draft hackathon demonstration rules only and require qualified medical review before any field pilot.
