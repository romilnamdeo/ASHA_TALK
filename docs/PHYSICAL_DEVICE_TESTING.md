# Physical Android Device Acceptance Checklist

> **Note:** Chrome DevTools mobile emulation and CDP automation verify layout, Service Worker caching, IndexedDB scope partitioning, and simulated permission/notification callbacks, **not** physical smartphone hardware microphones, real Web Speech API audio recognition, real GPS hardware, or actual Android OS lock-screen notifications. Use this checklist on a physical Android phone.

## Prerequisites
- Open `https://asha-talk.onrender.com` in **Android Chrome** (HTTPS required for microphone, GPS, and notifications).
- Tap **Explore Demo** on the login page.

## Manual Test Steps (Requires User Participation)
1. **Microphone Recognition & Spoken 3-Turn Visit**:
   - Tap the microphone and say: `"Sunita saat mahine ki pregnant hai."`
   - **Expected:** App extracts `Sunita`, `7 months`, asks for BP aloud, and shows `Not Measured`.
   - Say: `"150 by 100."`
   - **Expected:** App asks `"क्या मरीज को कोई लक्षण या परेशानी है?"` and shows `No Symptoms` / `Not Assessed`.
   - Say: `"Pairon mein sujan hai aur sir mein dard hai."`
   - **Expected:** Both `swelling` and `headache` appear, RED risk banner shows, and collapsible **Source Information** lists each field's spoken fragment.
2. **Spoken Correction & Confirmation**:
   - Say `"Sir dard nahi hai"` or `"Nahi, BP 120 by 80 tha"` → verify only the corrected field updates.
   - Say `"Haan"` → verify visit saves and referral card appears (preview-only in public demo).
3. **GPS Retrieval**:
   - Tap **Prepare Referral** → allow Location permission when prompted → verify coordinates/accuracy appear locally in preview, while `ASHA_PUBLIC_DEMO=1` keeps real visitor coordinates out of the shared database.
4. **Device Notification Permissions & Delivery**:
   - Go to **Settings → Notification Preferences** → toggle **Enable device notifications** ON.
   - **Expected:** Android Chrome prompts for Notification permission ONLY after toggling ON.
   - Trigger a new alert/visit while active → verify OS notification shows generic privacy-preserving text (`"Open ASHA Talk to review a new alert."`) with **no** patient name, BP, symptoms, or address on the lock screen; tapping the notification focuses ASHA Talk.
5. **Mobile Keyboard & App Switching**:
   - Tap the typed input box → verify the virtual keyboard does not obscure the input or submit button.
   - Switch to another app mid-visit and return → verify active conversation pauses cleanly and unfinished draft is preserved.
6. **Offline Documentation & Demo Session Isolation**:
   - Enable Airplane Mode → reload `/` → type `"Sita 6 months BP 120/80"` → verify offline symptom question appears → tap `No Symptoms` → save to IndexedDB → disable Airplane Mode → verify automatic sync.
   - Open an Incognito tab on Chrome and tap **Explore Demo** → verify patients/visits/preferences created in the first demo tab do **not** appear in the second demo session.
