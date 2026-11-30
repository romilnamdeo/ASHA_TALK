"""Authentication, Account Management, Demo Isolation & Notification Inbox Audit."""
import http.cookiejar
import json
import os
import sys
import tempfile
import threading
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "backend"))

import auth
import db
import notifications
import server as srv

PASSED = 0
FAILED = 0


def ok(cond, msg):
    global PASSED, FAILED
    if cond:
        PASSED += 1
        print(f"  PASS  {msg}")
    else:
        FAILED += 1
        print(f"  FAIL  {msg}")


def make_client(base):
    cj = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))

    def req(method, path, body=None, hdrs=None):
        h = dict(hdrs or {})
        d = None
        if body is not None:
            d = json.dumps(body).encode("utf-8")
            h.setdefault("Content-Type", "application/json")
        r = urllib.request.Request(base + path, data=d, headers=h, method=method)
        try:
            with opener.open(r, timeout=5) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read().decode("utf-8"))

    return req


def main():
    orig_db = db.DB_PATH
    orig_auth = os.environ.get("ASHA_AUTH_REQUIRED")
    fd, tmp_db = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    httpd = None
    try:
        db.DB_PATH = tmp_db
        os.environ["ASHA_AUTH_REQUIRED"] = "1"
        db.init()
        httpd = srv.make_server(0)
        port = httpd.server_address[1]
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{port}"

        req_a = make_client(base)
        req_b = make_client(base)

        # 1. Demo blocked when ASHA_AUTH_REQUIRED=1
        st_d, _ = req_a("POST", "/api/auth/demo", {})
        ok(st_d == 403, "Demo endpoint blocked (403) when ASHA_AUTH_REQUIRED=1")

        # 2. Register two ASHA users
        st_ra, _ = req_a("POST", "/api/auth/register", {"username": "asha_alice", "password": "Password123", "role": "asha", "display_name": "Alice ASHA"})
        st_rb, _ = req_b("POST", "/api/auth/register", {"username": "asha_bob", "password": "Password123", "role": "asha", "display_name": "Bob ASHA"})
        ok(st_ra == 200 and st_rb == 200, "Two ASHA accounts registered")

        # 3. Invalid login & valid login with remember_me
        st_bad, bad_d = req_a("POST", "/api/auth/login", {"username": "asha_alice", "password": "WrongPassword"})
        ok(st_bad == 401 and bad_d.get("error") == "invalid credentials", "Invalid login returns generic error (no user enumeration)")

        st_la, la = req_a("POST", "/api/auth/login", {"username": "asha_alice", "password": "Password123", "remember_me": True})
        st_lb, lb = req_b("POST", "/api/auth/login", {"username": "asha_bob", "password": "Password123", "remember_me": False})
        ok(st_la == 200 and bool(la.get("csrf_token")) and bool(la.get("expires_at")), "Alice login with remember_me returns session + CSRF")
        ok(st_lb == 200 and bool(lb.get("csrf_token")), "Bob login succeeds")

        csrf_a = {"X-CSRF-Token": la["csrf_token"]}
        csrf_b = {"X-CSRF-Token": lb["csrf_token"]}

        # 4. Change password & reject wrong current password
        st_pw_bad, _ = req_a("POST", "/api/auth/change-password", {"current_password": "Wrong", "new_password": "NewPassword123"}, csrf_a)
        ok(st_pw_bad == 400, "Change password rejects wrong current password")
        st_pw_ok, _ = req_a("POST", "/api/auth/change-password", {"current_password": "Password123", "new_password": "NewPassword123"}, csrf_a)
        ok(st_pw_ok == 200, "Change password succeeds")

        # 5. Event-driven notification creation & deduplication
        st_sv, sv = req_a("POST", "/api/visits", {
            "client_id": "notif-visit-1",
            "record": {"name": "Sunita Notif", "pregnancy_month": 7, "bp_systolic": 150, "bp_diastolic": 100, "symptoms": ["swelling"], "symptom_status": "reported"},
            "raw_text": "Sunita 7m BP 150/100 swelling",
            "source": "voice",
        }, csrf_a)
        ok(st_sv == 200 and sv.get("visit_id", 0) > 0, "RED visit saved by Alice")

        _, na1 = req_a("GET", "/api/notifications")
        _, na2 = req_a("GET", "/api/notifications")
        ok(len(na1.get("notifications", [])) >= 1 and len(na1["notifications"]) == len(na2["notifications"]),
           f"Notifications created without duplicates on reload (count={len(na1['notifications'])})")
        nid = na1["notifications"][0]["id"]

        # 6. Cross-account notification isolation
        st_xb, _ = req_b("POST", f"/api/notifications/{nid}/read", {}, csrf_b)
        ok(st_xb == 404, "Bob cannot mark Alice's notification as read (404)")

        # 7. Read/unread/archive & reading does NOT complete task
        st_rd, _ = req_a("POST", f"/api/notifications/{nid}/read", {}, csrf_a)
        ok(st_rd == 200, "Alice marks notification read")
        _, dash = req_a("GET", "/api/dashboard")
        ok(len(dash.get("urgent", [])) >= 1, "Marking notification read does NOT close underlying urgent task")
        st_un, _ = req_a("POST", f"/api/notifications/{nid}/unread", {}, csrf_a)
        ok(st_un == 200, "Alice marks notification unread")
        st_ra_all, _ = req_a("POST", "/api/notifications/read-all", {}, csrf_a)
        ok(st_ra_all == 200, "Mark all read succeeds")
        _, uc = req_a("GET", "/api/notifications/unread-count")
        ok(uc.get("unread_count") == 0, "Unread count is 0 after mark-all-read")
        st_ar, _ = req_a("POST", f"/api/notifications/{nid}/archive", {}, csrf_a)
        ok(st_ar == 200, "Archive notification succeeds")

        # 8. Preferences persistence
        st_sp, sp = req_a("POST", "/api/notification-preferences", {"device_notifications": True, "sound_enabled": False, "followup_reminders": True}, csrf_a)
        _, gp = req_a("GET", "/api/notification-preferences")
        ok(st_sp == 200 and gp["preferences"]["device_notifications"] is True, "Notification preferences persisted per user")

        # 9. Logout invalidates session
        req_a("POST", "/api/auth/logout", {}, csrf_a)
        st_after, _ = req_a("GET", "/api/notifications")
        ok(st_after == 401, "After logout, /api/notifications rejects with 401")

    finally:
        if httpd:
            httpd.shutdown()
            httpd.server_close()
        db.DB_PATH = orig_db
        if orig_auth is None:
            os.environ.pop("ASHA_AUTH_REQUIRED", None)
        else:
            os.environ["ASHA_AUTH_REQUIRED"] = orig_auth
        if os.path.exists(tmp_db):
            os.remove(tmp_db)

    print(f"\nAUTH & NOTIFICATIONS AUDIT: {PASSED} passed, {FAILED} failed")
    sys.exit(1 if FAILED else 0)


if __name__ == "__main__":
    main()
