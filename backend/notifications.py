"""Event-driven notification inbox, deduplication, and preference management for ASHA Talk."""
import datetime as dt
import json

import db


def _scope(user_id=None, demo_session_id=None):
    if user_id is not None:
        return int(user_id), ""
    return None, (demo_session_id or "shared-demo")


def _scope_where(user_id=None, demo_session_id=None):
    uid, dsid = _scope(user_id, demo_session_id)
    if uid is not None:
        return "recipient_user_id=?", [uid]
    return "recipient_user_id IS NULL AND COALESCE(demo_session_id,'')=?", [dsid]


def create_notification(
    notification_type,
    priority="normal",
    title_key="",
    message_key="",
    params=None,
    title_fallback="",
    body_fallback="",
    related_entity_type=None,
    related_entity_id=None,
    deduplication_key=None,
    user_id=None,
    demo_session_id=None,
):
    uid, dsid = _scope(user_id, demo_session_id)
    pjson = json.dumps(params or {}, ensure_ascii=False)
    with db._lock, db.conn() as c:
        cur = c.execute(
            """INSERT OR IGNORE INTO notifications(
                recipient_user_id, demo_session_id, notification_type, priority,
                title_key, message_key, params_json, title_fallback, body_fallback,
                related_entity_type, related_entity_id, deduplication_key, created_at
            ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                uid,
                dsid,
                notification_type,
                priority,
                title_key,
                message_key,
                pjson,
                title_fallback,
                body_fallback,
                related_entity_type,
                related_entity_id,
                deduplication_key,
                db._now(),
            ),
        )
        return cur.lastrowid


def sync_task_notifications(user_id=None, demo_session_id=None):
    """Derive due-today and overdue follow-up notifications from stored tasks (idempotent & scoped)."""
    today = dt.date.today().isoformat()
    sc = {"user_id": user_id, "demo_session_id": "" if demo_session_id == "shared-demo" else (demo_session_id or ""), "role": "asha"}
    sc_sql, sc_args = db._scope_sql("t", sc, include_shared_seed=True)
    with db.conn() as c:
        rows = c.execute(
            f"SELECT t.id, t.patient_id, t.name, t.due_date, t.risk FROM tasks t WHERE t.status='open' AND t.due_date <= ? AND ({sc_sql}) ORDER BY t.due_date ASC LIMIT 25",
            [today] + sc_args,
        ).fetchall()
    for r in rows:
        is_overdue = r["due_date"] < today
        tkey = "notif_overdue_title" if is_overdue else "notif_due_today_title"
        mkey = "notif_overdue_body" if is_overdue else "notif_due_today_body"
        prio = "high" if (is_overdue or r["risk"] == "red") else "normal"
        dedup = f"task_{'overdue' if is_overdue else 'due'}_{r['id']}_{r['due_date']}"
        create_notification(
            notification_type="followup",
            priority=prio,
            title_key=tkey,
            message_key=mkey,
            params={"name": r["name"], "due_date": r["due_date"], "risk": r["risk"]},
            title_fallback=("Overdue follow-up" if is_overdue else "Follow-up due today"),
            body_fallback=f"{r['name']} ({r['due_date']})",
            related_entity_type="patient" if r["patient_id"] else "followup",
            related_entity_id=r["patient_id"] or r["id"],
            deduplication_key=dedup,
            user_id=user_id,
            demo_session_id=demo_session_id,
        )


def resolve_task_notifications(task_id, user_id=None, demo_session_id=None):
    """Archive/mark read notifications associated with a completed task (without affecting other tasks)."""
    where, args = _scope_where(user_id, demo_session_id)
    now = db._now()
    with db._lock, db.conn() as c:
        c.execute(
            f"UPDATE notifications SET read_at=COALESCE(read_at, ?), archived_at=? WHERE {where} AND deduplication_key LIKE ?",
            [now, now] + args + [f"task_%_{task_id}_%"],
        )


def list_notifications(user_id=None, demo_session_id=None, filter_by="all", limit=50, offset=0):
    sync_task_notifications(user_id=user_id, demo_session_id=demo_session_id)
    where, args = _scope_where(user_id, demo_session_id)
    clauses = [where, "archived_at IS NULL"]
    if filter_by == "unread":
        clauses.append("read_at IS NULL")
    elif filter_by == "high":
        clauses.append("priority = 'high'")
    elif filter_by in ("followup", "referral", "risk_alert", "documentation", "sync", "system"):
        clauses.append("notification_type = ?")
        args.append(filter_by)

    sql = f"SELECT * FROM notifications WHERE {' AND '.join(clauses)} ORDER BY id DESC LIMIT ? OFFSET ?"
    with db.conn() as c:
        rows = [dict(r) for r in c.execute(sql, args + [limit, offset]).fetchall()]
        for row in rows:
            try:
                row["params"] = json.loads(row.get("params_json") or "{}")
            except Exception:
                row["params"] = {}
        unread = c.execute(
            f"SELECT COUNT(*) FROM notifications WHERE {where} AND archived_at IS NULL AND read_at IS NULL",
            _scope_where(user_id, demo_session_id)[1],
        ).fetchone()[0]
    return {"notifications": rows, "unread_count": unread}


def unread_count(user_id=None, demo_session_id=None):
    sync_task_notifications(user_id=user_id, demo_session_id=demo_session_id)
    where, args = _scope_where(user_id, demo_session_id)
    with db.conn() as c:
        cnt = c.execute(
            f"SELECT COUNT(*) FROM notifications WHERE {where} AND archived_at IS NULL AND read_at IS NULL",
            args,
        ).fetchone()[0]
    return int(cnt)


def set_state(notif_id, action, user_id=None, demo_session_id=None):
    where, args = _scope_where(user_id, demo_session_id)
    now = db._now()
    with db._lock, db.conn() as c:
        row = c.execute(f"SELECT id FROM notifications WHERE id=? AND {where}", [notif_id] + args).fetchone()
        if not row:
            return False
        if action == "read":
            c.execute("UPDATE notifications SET read_at=? WHERE id=?", (now, notif_id))
        elif action == "unread":
            c.execute("UPDATE notifications SET read_at=NULL WHERE id=?", (notif_id,))
        elif action == "archive":
            c.execute("UPDATE notifications SET archived_at=? WHERE id=?", (now, notif_id))
    return True


def mark_all_read(user_id=None, demo_session_id=None):
    where, args = _scope_where(user_id, demo_session_id)
    now = db._now()
    with db._lock, db.conn() as c:
        c.execute(
            f"UPDATE notifications SET read_at=? WHERE {where} AND archived_at IS NULL AND read_at IS NULL",
            [now] + args,
        )


def get_preferences(user_id=None, demo_session_id=None):
    uid, dsid = _scope(user_id, demo_session_id)
    with db.conn() as c:
        if uid is not None:
            row = c.execute("SELECT * FROM notification_preferences WHERE user_id=?", (uid,)).fetchone()
        else:
            row = c.execute(
                "SELECT * FROM notification_preferences WHERE user_id IS NULL AND COALESCE(demo_session_id,'')=?",
                (dsid,),
            ).fetchone()
    if row:
        d = dict(row)
        return {
            "followup_reminders": bool(d["followup_reminders"]),
            "referral_updates": bool(d["referral_updates"]),
            "doc_reminders": bool(d["doc_reminders"]),
            "sync_updates": bool(d["sync_updates"]),
            "system_updates": bool(d["system_updates"]),
            "device_notifications": bool(d["device_notifications"]),
            "sound_enabled": bool(d["sound_enabled"]),
            "quiet_hours_start": d.get("quiet_hours_start") or "",
            "quiet_hours_end": d.get("quiet_hours_end") or "",
        }
    return {
        "followup_reminders": True,
        "referral_updates": True,
        "doc_reminders": True,
        "sync_updates": True,
        "system_updates": True,
        "device_notifications": False,
        "sound_enabled": False,
        "quiet_hours_start": "",
        "quiet_hours_end": "",
    }


def save_preferences(data, user_id=None, demo_session_id=None):
    uid, dsid = _scope(user_id, demo_session_id)
    vals = (
        1 if data.get("followup_reminders", True) else 0,
        1 if data.get("referral_updates", True) else 0,
        1 if data.get("doc_reminders", True) else 0,
        1 if data.get("sync_updates", True) else 0,
        1 if data.get("system_updates", True) else 0,
        1 if data.get("device_notifications", False) else 0,
        1 if data.get("sound_enabled", False) else 0,
        (data.get("quiet_hours_start") or "")[:10],
        (data.get("quiet_hours_end") or "")[:10],
        db._now(),
    )
    with db._lock, db.conn() as c:
        if uid is not None:
            existing = c.execute("SELECT id FROM notification_preferences WHERE user_id=?", (uid,)).fetchone()
        else:
            existing = c.execute(
                "SELECT id FROM notification_preferences WHERE user_id IS NULL AND COALESCE(demo_session_id,'')=?",
                (dsid,),
            ).fetchone()
        if existing:
            c.execute(
                """UPDATE notification_preferences SET
                    followup_reminders=?, referral_updates=?, doc_reminders=?, sync_updates=?,
                    system_updates=?, device_notifications=?, sound_enabled=?,
                    quiet_hours_start=?, quiet_hours_end=?, updated_at=?
                   WHERE id=?""",
                vals + (existing["id"],),
            )
        else:
            c.execute(
                """INSERT INTO notification_preferences(
                    user_id, demo_session_id,
                    followup_reminders, referral_updates, doc_reminders, sync_updates,
                    system_updates, device_notifications, sound_enabled,
                    quiet_hours_start, quiet_hours_end, updated_at
                ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",
                (uid, dsid) + vals,
            )
    return get_preferences(user_id=user_id, demo_session_id=demo_session_id)
