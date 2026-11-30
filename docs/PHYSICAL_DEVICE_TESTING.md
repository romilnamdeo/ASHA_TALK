# Physical Android Device Acceptance Checklist

> **Note:** Chrome DevTools mobile emulation and CDP automation verify layout, Service Worker caching, IndexedDB, and simulated speech/permission callbacks, **not** physical smartphone hardware microphones, real Web Speech API audio recognition, or real GPS hardware. Use this checklist on a physical Android phone.

## Prerequisites
- Open `https://asha-talk.onrender.com` in **Android Chrome** (HTTPS required for microphone & GPS).
- Ensure microphone permission is initially set to **Ask** or **Allow**.

## Test Steps
1. **3-Turn Voice Visit**:
   - Tap the microphone and say: `"Sunita saat mahine ki pregnant hai."`
   - **Expected:** App extracts `Sunita`, `7 months`, asks for BP aloud, and shows `Not Measured`.
   - Say: `"150 by 100."`
   - **Expected:** App asks `"क्या मरीज को कोई लक्षण या परेशानी है?"` and shows `No Symptoms` / `Not Assessed`.
   - Say: `"Pairon mein sujan hai aur sir mein dard hai."`
   - **Expected:** Both `swelling` and `headache` appear, RED risk banner shows, and collapsible **Source Information** lists each field's spoken fragment.
2. **Spoken Correction & Confirmation**:
   - Say `"Sir dard nahi hai"` or `"Nahi, BP 120 by 80 tha"` → verify only the corrected field updates.
   - Say `"Haan"` → verify visit saves and referral card appears (preview-only in public demo).
3. **Permission Denial & Recovery**:
   - Deny microphone in Chrome Site Settings → tap Mic.
   - **Expected:** `Stop Recording` and `Pause` stay hidden, `Retry Microphone` appears with Android Chrome permission instructions, draft is preserved, and typed input remains usable.
4. **Offline & PWA**:
   - Enable Airplane Mode → reload `/` → type `"Sita 6 months BP 120/80"` → verify offline symptom question appears → tap `No Symptoms` → save to IndexedDB → disable Airplane Mode → verify automatic sync.
