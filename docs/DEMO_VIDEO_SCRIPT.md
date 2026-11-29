# ASHA Talk — Demo Video Script (<= 3:00)

Before recording: Double-click `start-docker.bat` (or run `python backend/server.py`), open `http://localhost:8000` in Chrome, and load demo data from **Settings** or **Dashboard**.

- **0:00–0:20 Problem & Multilingual UI**: Explain that ASHA workers write pregnancy visit registers by hand after long days. Switch the language selector live between **Hindi**, **Hinglish**, **Marathi**, and **English** to show instant UI translation without losing state. Note that this is a demonstration prototype using synthetic data.
- **0:20–1:15 Two-Way Voice Visit, Clarification & Spoken Correction**: Tap the mic (or use the demo chip) with `"Sunita Devi saat mahine ki pregnant hain."` -> App asks `"बीपी कितना था?"` aloud (waiting for playback before mic activates) -> Say `"150 by 100"` -> Say `"Nahi, BP 120 by 80 tha"` to show spoken correction updating only BP -> Say `"pairon mein sujan hai aur headache bhi hai, BP 150 by 100 tha"` -> RED warning banner appears with exact rule `[R2]` -> Tap or say **Confirm and Save**.
- **1:15–1:45 Referral Preview**: App asks `"Referral alert bhejein?"` -> Click/say `"Haan, alert bhejein"` -> Show the generated referral preview with Google Maps link and `"preview only: Telegram key not set"`.
- **1:45–2:20 Dashboard, Patients & Risk Rules**: Switch to **Dashboard** (show live KPI counts and risk distribution), **Patients** (open a patient profile with BP history), and **Risk Alerts** (show transparent deterministic rules).
- **2:20–2:45 Offline PWA**: Explain IndexedDB offline queueing and idempotent Sync.
- **2:45–3:00 Safety & Next Steps**: Emphasize that rules are unreviewed defaults requiring MoHFW/NHM clinical validation, and future pilot targets are 50% lower documentation time and 90% same-day recording.
