# Mobile Compatibility & Android Readiness Guide — ASHA Talk

> **Evaluation Honesty Notice:** Automated mobile tests in `tests/mobile_compatibility_audit.js` use Google Chrome DevTools Protocol (CDP) device emulation, simulated touch/visibility/popstate events, and simulated 3G throttling. Physical Android microphone speech recognition (WER), incoming phone-call interruptions, and real hardware GPS require testing on a physical smartphone.

---

## 1. Supported Screen Sizes & Orientations
Verified with **zero horizontal overflow** (`document.documentElement.scrollWidth <= viewportWidth`) across:
- **Small phones:** `320×568` (iPhone SE 1st gen), `360×640` (budget Android)
- **Standard smartphones:** `375×667`, `390×844`, `393×873`, `412×915`, `430×932`, `480×854`
- **Landscape smartphone:** `667×375` (compact `78px` mic button & reduced bottom-nav height)
- **Tablets & Desktops:** `640×960`, `768×1024`, `1024×768`, `1280×800`

---

## 2. Mobile Browser Compatibility Matrix

| Browser | Layout & PWA Shell | Web Speech API (`SpeechRecognition`) | Speech Synthesis (`speechSynthesis`) | Geolocation (`getCurrentPosition`) | IndexedDB & Offline Sync |
|---|---|---|---|---|---|
| **Google Chrome (Android)** — *Recommended* | ✅ Verified (CDP) | ✅ Primary (`webkitSpeechRecognition` / `SpeechRecognition`, requires internet) | ✅ Invoked (voice depends on Android TTS pack) | ✅ Supported over HTTPS / `localhost` | ✅ Verified |
| **Microsoft Edge (Android)** | ⚠️ Chromium-based (untested on device) | ⚠️ Chromium Web Speech | ⚠️ Supported | ✅ Over HTTPS | ✅ Chromium IDB |
| **Samsung Internet** | ⚠️ Untested on physical device | ⚠️ Partial / varies by OS version | ⚠️ Supported | ✅ Over HTTPS | ✅ Supported |
| **Safari (iOS)** | ⚠️ Untested on physical iPhone | ⚠️ Limited / requires explicit user gesture per turn | ⚠️ Requires user gesture | ✅ Over HTTPS | ✅ Supported |
| **Firefox (Android)** | ⚠️ Untested on physical device | ❌ `SpeechRecognition` unavailable — uses typed fallback | ⚠️ Supported | ✅ Over HTTPS | ✅ Supported |

---

## 3. Android Permissions & Troubleshooting
- **Microphone Denied (`not-allowed`):** Tap the lock icon in Chrome's address bar → **Permissions → Microphone → Allow**, or use the typed input fallback.
- **Voice Recognition Network Error (`network`):** Chrome's Web Speech API requires internet access. When offline, type visit details in the input box; `AshaLocalParser` extracts fields locally and queues the visit in IndexedDB (`Pending Sync: N`).
- **GPS Permission / Timeout:** Tap **Retry GPS** on the referral card, or tap **Remove Location** and rely on the patient's village/address. On the public Render demo (`ASHA_PUBLIC_DEMO=1`), real visitor GPS is never stored in the shared database.
- **PWA Installation:** In Android Chrome, tap `⋮` → **Install app** (or **Add to Home screen**). In Settings → **Install ASHA Talk App (PWA)**, an install button appears automatically if Chrome fires `beforeinstallprompt`.

---

## 4. Physical Device Testing Checklist
Open `https://asha-talk.onrender.com` (or `http://localhost:8000`) on an Android Chrome phone and verify:
1. Tap **🎤** and speak: *"Sunita saat mahine ki pregnant hai."*
2. Verify spoken BP question plays aloud and auto-listen (or **Speak Answer**) captures *"150 by 100 aur pairon mein sujan hai"*.
3. On read-back, say *"Haan"* → verify visit saves once and offers referral.
4. Say *"Haan"* → verify GPS prompt (`"Getting Location..."`), map link (**Open ASHA's Captured Location**), and referral preview.
5. Minimize Chrome mid-visit, reopen it, and confirm the unfinished draft is preserved and **Resume** works.
