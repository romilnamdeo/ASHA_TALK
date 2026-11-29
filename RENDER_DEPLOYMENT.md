# Deploying ASHA Talk to Render (Free Public HTTPS)

ASHA Talk runs on Render's **Free** Docker Web Service with zero paid dependencies and automatic synthetic demo data initialization.

> **Free Tier Storage Note:** Render's free web service uses ephemeral local storage (`/tmp/asha.db`). Database changes are reset when the service sleeps, restarts, or redeploys, and `ASHA_AUTO_SEED=1` automatically repopulates synthetic demonstration records on startup. Do **not** upload real patient records to a free public demo instance.

---

## Step-by-Step Deployment Instructions

1. **Push this repository to GitHub:**
   - Ensure `.env` and `*.db` files are excluded (`.gitignore` already excludes them).
   - Commit and push your repository to a GitHub repo.

2. **Connect GitHub to Render:**
   - Log in to [https://dashboard.render.com](https://dashboard.render.com).
   - Click **New + → Blueprint** (to use [`render.yaml`](render.yaml) automatically) OR **New + → Web Service**.
   - Select your GitHub repository.

3. **Verify Service Settings (if creating manually instead of Blueprint):**
   - **Runtime:** `Docker`
   - **Instance Type:** `Free`
   - **Health Check Path:** `/healthz`
   - **Environment Variables:**
     - `PORT=8000` (Render also injects `PORT`, which `backend/server.py` reads automatically)
     - `ASHA_DB_PATH=/tmp/asha.db`
     - `ASHA_AUTO_SEED=1`
     - `ASHA_PUBLIC_DEMO=1`
     - `ASHA_AUTH_REQUIRED=0`

4. **Deploy & Test HTTPS:**
   - Click **Create Web Service** / **Apply**.
   - Once live, open your `https://<your-service>.onrender.com` URL in Google Chrome.
   - Because Render serves over **HTTPS**, browser Microphone permissions, Web Speech API, Speech Synthesis, Service Worker (`sw.js`), PWA installation, and IndexedDB work out of the box—even when your laptop is powered off.
