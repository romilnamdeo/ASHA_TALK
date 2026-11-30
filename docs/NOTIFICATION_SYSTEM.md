# ASHA Talk — Notification System Architecture

## 1. Database & Isolation
- `notifications` table (`backend/db.py`): stores `recipient_user_id`, `demo_session_id`, `notification_type`, `priority`, `title_key`, `message_key`, `params_json`, `related_entity_type`, `related_entity_id`, `deduplication_key`, `created_at`, `read_at`, `archived_at`.
- Unique deduplication index prevents duplicate notifications on repeated reloads, retries, or offline syncs.
- Cross-account ownership is strictly enforced in `backend/notifications.py`.

## 2. Event-Driven Notification Generation
- **Risk Alerts:** Created when `/api/visits` records a `red` or `yellow` risk visit.
- **Follow-up Reminders:** Derived idempotently from stored `tasks` (`due_date <= today`) and resolved when `/api/tasks/{id}/done` completes the task. Marking a notification as read does **not** complete the underlying healthcare task.
- **Referral Updates:** Created when `/api/referrals` prepares a referral preview.

## 3. Notification Channels & Honest Limitations
- **In-App Notification Centre & Toasts:** Always active (`#btn-notif-bell`, `#notif-drawer`, `#toast-region`). Never interrupts active speech recognition or spoken read-back.
- **Optional Browser Notifications:** Controlled by the user in Settings (`Enable device notifications`). Permission is requested only when the user explicitly enables the setting. OS notifications use privacy-preserving generic wording (no patient names, BP, symptoms, or locations).
- **Background Web Push:** Deferred — Render Free-tier instances sleep when inactive, so guaranteed background delivery when the app is closed is not claimed; catch-up reminders sync automatically when the user opens ASHA Talk.
