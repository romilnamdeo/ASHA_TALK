"""Minimal audit trail for ASHA Talk (no duplicated medical details)."""
import db


def log(user_id, user_role, action, record_type=None, record_id=None, result="ok"):
    with db._lock, db.conn() as c:
        c.execute(
            "INSERT INTO audit_logs(user_id, user_role, action, record_type, record_id, result, created_at) VALUES(?,?,?,?,?,?,?)",
            (str(user_id or "demo"), str(user_role or "demo"), action, record_type, str(record_id or ""), result, db._now()),
        )


def recent(limit=50):
    with db.conn() as c:
        return [dict(r) for r in c.execute("SELECT * FROM audit_logs ORDER BY id DESC LIMIT ?", (int(limit),))]
