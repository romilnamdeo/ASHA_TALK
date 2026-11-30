"""Optional role-based authentication and CSRF protection for ASHA Talk.
Uses standard-library PBKDF2-HMAC-SHA256 password hashing and HMAC-signed session tokens.
Preserves zero-credential synthetic demo mode when ASHA_AUTH_REQUIRED is not '1'."""
import datetime as dt
import hashlib
import hmac
import os
import secrets

import db

ROLES = ("asha", "anm", "admin")
_FALLBACK_SECRET = secrets.token_hex(32)


def _secret():
    return (os.environ.get("ASHA_SESSION_SECRET") or _FALLBACK_SECRET).encode("utf-8")


def auth_required():
    return os.environ.get("ASHA_AUTH_REQUIRED", "0").strip() == "1"


def hash_password(password, salt=None):
    salt_hex = salt or secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt_hex.encode("utf-8"), 120000)
    return f"pbkdf2_sha256${salt_hex}${dk.hex()}"


def verify_password(password, stored_hash):
    try:
        alg, salt_hex, expected_hex = stored_hash.split("$", 2)
        if alg != "pbkdf2_sha256":
            return False
        actual = hash_password(password, salt_hex).split("$", 2)[2]
        return hmac.compare_digest(actual, expected_hex)
    except Exception:
        return False


def _token_hash(raw_token):
    return hmac.new(_secret(), raw_token.encode("utf-8"), hashlib.sha256).hexdigest()


def register_user(username, password, role="asha", display_name=None):
    username = (username or "").strip().lower()
    if not username or len(username) < 3 or not password or len(password) < 6:
        return None, "username (>=3 chars) and password (>=6 chars) required"
    if role not in ROLES:
        return None, "invalid role"
    pw_hash = hash_password(password)
    with db._lock, db.conn() as c:
        existing = c.execute("SELECT id FROM users WHERE username=?", (username,)).fetchone()
        if existing:
            return None, "username already exists"
        cur = c.execute(
            "INSERT INTO users(username, role, display_name, password_hash, active, created_at) VALUES(?,?,?,?,1,?)",
            (username, role, (display_name or username).strip(), pw_hash, db._now()),
        )
        uid = cur.lastrowid
    return {"id": uid, "username": username, "role": role, "display_name": display_name or username}, None


def login(username, password, ttl_hours=12, remember_me=False):
    username = (username or "").strip().lower()
    with db.conn() as c:
        row = c.execute("SELECT * FROM users WHERE username=? AND active=1", (username,)).fetchone()
    if not row or not verify_password(password or "", row["password_hash"]):
        return None
    eff_hours = (24 * 7) if remember_me else ttl_hours
    raw_token = secrets.token_urlsafe(32)
    csrf_token = secrets.token_urlsafe(24)
    expires = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=eff_hours)).replace(microsecond=0).isoformat()
    with db._lock, db.conn() as c:
        c.execute(
            "INSERT INTO sessions(token_hash, user_id, csrf_token, expires_at, created_at) VALUES(?,?,?,?,?)",
            (_token_hash(raw_token), row["id"], csrf_token, expires, db._now()),
        )
    return {
        "token": raw_token,
        "csrf_token": csrf_token,
        "expires_at": expires,
        "ttl_seconds": eff_hours * 3600,
        "user": {"id": row["id"], "username": row["username"], "role": row["role"], "display_name": row["display_name"]},
    }


def change_password(user_id, current_password, new_password, keep_token=None):
    if not new_password or len(new_password) < 6:
        return False, "new password must be at least 6 characters"
    with db.conn() as c:
        row = c.execute("SELECT id, password_hash FROM users WHERE id=? AND active=1", (user_id,)).fetchone()
    if not row or not verify_password(current_password or "", row["password_hash"]):
        return False, "current password is incorrect"
    new_hash = hash_password(new_password)
    with db._lock, db.conn() as c:
        c.execute("UPDATE users SET password_hash=? WHERE id=?", (new_hash, user_id))
        if keep_token:
            c.execute("DELETE FROM sessions WHERE user_id=? AND token_hash!=?", (user_id, _token_hash(keep_token)))
        else:
            c.execute("DELETE FROM sessions WHERE user_id=?", (user_id,))
    return True, None


def get_session(raw_token):
    if not raw_token:
        return None
    th = _token_hash(raw_token)
    with db.conn() as c:
        row = c.execute(
            """SELECT s.id AS sid, s.csrf_token, s.expires_at, u.id AS user_id, u.username, u.role, u.display_name
               FROM sessions s JOIN users u ON u.id = s.user_id
               WHERE s.token_hash=? AND u.active=1""",
            (th,),
        ).fetchone()
    if not row:
        return None
    now = dt.datetime.now(dt.timezone.utc).isoformat()
    if row["expires_at"] < now:
        logout(raw_token)
        return None
    return dict(row)


def logout(raw_token):
    if not raw_token:
        return
    with db._lock, db.conn() as c:
        c.execute("DELETE FROM sessions WHERE token_hash=?", (_token_hash(raw_token),))


def parse_cookies(header_val):
    out = {}
    for part in (header_val or "").split(";"):
        if "=" in part:
            k, v = part.strip().split("=", 1)
            out[k.strip()] = v.strip()
    return out
