# ASHA Talk — Demo Video Script (<= 3:00)

Before recording: Run `start.bat` (or `python backend/server.py`), open `http://localhost:8000` in Chrome, go to **Settings & Demo** and click **Load Demo Data**.

- **0:00–0:20 Problem**: Explain that ASHA workers write pregnancy visit registers by hand after long days. Show the ASHA Talk Voice Visit screen and note that this is a demonstration prototype using synthetic data.
- **0:20–1:15 Voice Visit & Clarification**: Tap the mic (or use the demo chip) with `"Poonam hai, teen mahine."` -> App asks `"बीपी कितना था?"` -> Say `"150 by 100"` -> Banner turns Yellow -> Say `"sujan bhi hai"` -> Banner turns Red -> Say `"haan"` to confirm and save.
- **1:15–1:45 Referral Preview**: App asks `"Referral alert bhejein?"` -> Click/say `"Haan, alert bhejein"` -> Show the generated referral preview with Google Maps link and `"preview only: Telegram key not set"`.
- **1:45–2:20 Dashboard, Patients & Risk Rules**: Switch to **Dashboard** (show live KPI counts and risk distribution), **Patients** (open a patient profile with BP history), and **Risk Alerts** (show transparent deterministic rules).
- **2:20–2:45 Offline PWA**: Explain IndexedDB offline queueing and idempotent Sync.
- **2:45–3:00 Safety & Next Steps**: Emphasize that rules are unreviewed defaults requiring MoHFW/NHM clinical validation, and future pilot targets are 50% lower documentation time and 90% same-day recording.
