"""Relational SQLite database layer for ASHA Talk.
Supports workers, patients, pregnancy_records, visits, vital_measurements,
visit_symptoms, risk_alerts, tasks (follow-ups), referrals, referral_decisions,
activity_history, and sync_metadata with safe non-destructive migrations."""
import contextlib
import datetime as dt
import json
import os
import sqlite3
import threading
import uuid

DB_PATH = os.environ.get("ASHA_DB_PATH", os.path.join(os.path.dirname(os.path.abspath(__file__)), "asha.db"))
_lock = threading.Lock()

SCHEMA = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS workers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    worker_code TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL,
    phone TEXT,
    village TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS patients (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_code TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL,
    village TEXT,
    age INTEGER,
    phone TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS pregnancy_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id INTEGER NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
    pregnancy_month INTEGER,
    status TEXT DEFAULT 'active',
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS visits (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    client_id TEXT UNIQUE,
    patient_id INTEGER REFERENCES patients(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL,
    name TEXT NOT NULL,
    pregnancy_month INTEGER,
    bp_systolic INTEGER,
    bp_diastolic INTEGER,
    bp_not_taken INTEGER DEFAULT 0,
    symptoms TEXT,
    risk TEXT NOT NULL,
    raw_text TEXT,
    language TEXT,
    source TEXT,
    asha_name TEXT,
    village TEXT,
    uncertain_fields TEXT,
    iron_tablets INTEGER,
    tt_injection INTEGER
);

CREATE TABLE IF NOT EXISTS vital_measurements (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    visit_id INTEGER NOT NULL REFERENCES visits(id) ON DELETE CASCADE,
    bp_systolic INTEGER,
    bp_diastolic INTEGER,
    bp_not_taken INTEGER DEFAULT 0,
    recorded_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS visit_symptoms (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    visit_id INTEGER NOT NULL REFERENCES visits(id) ON DELETE CASCADE,
    symptom_code TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS risk_alerts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    visit_id INTEGER NOT NULL REFERENCES visits(id) ON DELETE CASCADE,
    patient_id INTEGER REFERENCES patients(id) ON DELETE SET NULL,
    level TEXT NOT NULL,
    rule_id TEXT,
    reason_en TEXT,
    message_en TEXT,
    message_hi TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    visit_id INTEGER NOT NULL REFERENCES visits(id) ON DELETE CASCADE,
    patient_id INTEGER REFERENCES patients(id) ON DELETE SET NULL,
    name TEXT NOT NULL,
    due_date TEXT NOT NULL,
    risk TEXT NOT NULL,
    status TEXT DEFAULT 'open',
    notes TEXT,
    created_at TEXT NOT NULL,
    completed_at TEXT
);

CREATE TABLE IF NOT EXISTS referrals (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    visit_id INTEGER NOT NULL REFERENCES visits(id) ON DELETE CASCADE,
    patient_id INTEGER REFERENCES patients(id) ON DELETE SET NULL,
    name TEXT NOT NULL,
    village TEXT,
    landmark TEXT,
    lat REAL,
    lng REAL,
    maps_link TEXT,
    message TEXT,
    delivery TEXT,
    status TEXT DEFAULT 'pending',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS referral_decisions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    referral_id INTEGER REFERENCES referrals(id) ON DELETE CASCADE,
    visit_id INTEGER NOT NULL REFERENCES visits(id) ON DELETE CASCADE,
    decision TEXT NOT NULL,
    reason TEXT,
    decided_by TEXT,
    decided_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS activity_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    entity_type TEXT NOT NULL,
    entity_id INTEGER,
    action TEXT NOT NULL,
    summary TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sync_metadata (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    client_id TEXT UNIQUE NOT NULL,
    visit_id INTEGER REFERENCES visits(id) ON DELETE SET NULL,
    synced_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS analytics_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_type TEXT NOT NULL,
    input_mode TEXT,
    duration_ms INTEGER,
    clarifications INTEGER DEFAULT 0,
    corrections INTEGER DEFAULT 0,
    failures INTEGER DEFAULT 0,
    latency_ms INTEGER,
    language TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE NOT NULL,
    role TEXT NOT NULL DEFAULT 'asha',
    display_name TEXT,
    password_hash TEXT NOT NULL,
    active INTEGER DEFAULT 1,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    token_hash TEXT UNIQUE NOT NULL,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    csrf_token TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS audit_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id TEXT NOT NULL,
    user_role TEXT,
    action TEXT NOT NULL,
    record_type TEXT,
    record_id TEXT,
    result TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS patient_consents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id INTEGER REFERENCES patients(id) ON DELETE CASCADE,
    patient_name TEXT,
    consent_given INTEGER NOT NULL DEFAULT 1,
    processing_mode TEXT DEFAULT 'local_parser',
    withdrawn INTEGER NOT NULL DEFAULT 0,
    recorded_by TEXT,
    recorded_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS notifications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    recipient_user_id INTEGER,
    demo_session_id TEXT,
    notification_type TEXT NOT NULL,
    priority TEXT NOT NULL DEFAULT 'normal',
    title_key TEXT,
    message_key TEXT,
    params_json TEXT,
    title_fallback TEXT,
    body_fallback TEXT,
    related_entity_type TEXT,
    related_entity_id INTEGER,
    deduplication_key TEXT,
    created_at TEXT NOT NULL,
    read_at TEXT,
    archived_at TEXT
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_notif_dedup
ON notifications(COALESCE(recipient_user_id, 0), COALESCE(demo_session_id, ''), COALESCE(deduplication_key, id));

CREATE TABLE IF NOT EXISTS notification_preferences (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    demo_session_id TEXT,
    followup_reminders INTEGER NOT NULL DEFAULT 1,
    referral_updates INTEGER NOT NULL DEFAULT 1,
    doc_reminders INTEGER NOT NULL DEFAULT 1,
    sync_updates INTEGER NOT NULL DEFAULT 1,
    system_updates INTEGER NOT NULL DEFAULT 1,
    device_notifications INTEGER NOT NULL DEFAULT 0,
    sound_enabled INTEGER NOT NULL DEFAULT 0,
    quiet_hours_start TEXT,
    quiet_hours_end TEXT,
    updated_at TEXT NOT NULL
);
"""


@contextlib.contextmanager
def conn():
    c = sqlite3.connect(DB_PATH, check_same_thread=False)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys = ON")
    try:
        with c:
            yield c
    finally:
        c.close()


def _migrate(c):
    """Non-destructive column migrations if upgrading an existing asha.db."""
    existing_visits = {r["name"] for r in c.execute("PRAGMA table_info(visits)")}
    for col, coldef in [
        ("client_id", "TEXT"),
        ("patient_id", "INTEGER"),
        ("bp_not_taken", "INTEGER DEFAULT 0"),
        ("uncertain_fields", "TEXT"),
        ("iron_tablets", "INTEGER"),
        ("tt_injection", "INTEGER"),
        ("symptom_status", "TEXT DEFAULT 'not_asked'"),
        ("other_symptoms", "TEXT"),
    ]:
        if col not in existing_visits:
            c.execute(f"ALTER TABLE visits ADD COLUMN {col} {coldef}")

    existing_tasks = {r["name"] for r in c.execute("PRAGMA table_info(tasks)")}
    for col, coldef in [("patient_id", "INTEGER"), ("notes", "TEXT"), ("completed_at", "TEXT")]:
        if col not in existing_tasks:
            c.execute(f"ALTER TABLE tasks ADD COLUMN {col} {coldef}")

    existing_refs = {r["name"] for r in c.execute("PRAGMA table_info(referrals)")}
    for col, coldef in [
        ("patient_id", "INTEGER"),
        ("accuracy_m", "REAL"),
        ("location_captured_at", "TEXT"),
        ("location_source", "TEXT"),
        ("patient_address", "TEXT"),
        ("asha_worker_id", "TEXT"),
        ("confirmed", "INTEGER DEFAULT 0"),
    ]:
        if col not in existing_refs:
            c.execute(f"ALTER TABLE referrals ADD COLUMN {col} {coldef}")

    existing_patients = {r["name"] for r in c.execute("PRAGMA table_info(patients)")}
    for col, coldef in [
        ("assigned_worker", "TEXT"),
        ("block", "TEXT"),
        ("district", "TEXT"),
        ("state", "TEXT"),
        ("landmark", "TEXT"),
        ("house_no", "TEXT"),
        ("address_notes", "TEXT"),
    ]:
        if col not in existing_patients:
            c.execute(f"ALTER TABLE patients ADD COLUMN {col} {coldef}")

    existing_workers = {r["name"] for r in c.execute("PRAGMA table_info(workers)")}
    if "user_id" not in existing_workers:
        c.execute("ALTER TABLE workers ADD COLUMN user_id INTEGER")
    if "demo_session_id" not in existing_workers:
        c.execute("ALTER TABLE workers ADD COLUMN demo_session_id TEXT")

    for tbl in ("patients", "visits", "tasks", "referrals"):
        cols = {r["name"] for r in c.execute(f"PRAGMA table_info({tbl})")}
        if "owner_user_id" not in cols:
            c.execute(f"ALTER TABLE {tbl} ADD COLUMN owner_user_id INTEGER")
        if "demo_session_id" not in cols:
            c.execute(f"ALTER TABLE {tbl} ADD COLUMN demo_session_id TEXT")


def _scope_vals(scope):
    if not scope:
        return None, ""
    uid = scope.get("user_id")
    if isinstance(uid, int):
        return uid, ""
    return None, (scope.get("demo_session_id") or "")


def _scope_sql(alias, scope, include_shared_seed=True):
    if scope is None:
        return "1=1", []
    if scope.get("role") in ("admin", "anm") and isinstance(scope.get("user_id"), int):
        return "1=1", []
    uid, dsid = _scope_vals(scope)
    if uid is not None:
        if include_shared_seed:
            return f"({alias}.owner_user_id = ? OR ({alias}.owner_user_id IS NULL AND COALESCE({alias}.demo_session_id,'') = ''))", [uid]
        return f"{alias}.owner_user_id = ?", [uid]
    if dsid:
        if include_shared_seed:
            return f"(({alias}.owner_user_id IS NULL AND COALESCE({alias}.demo_session_id,'') = '') OR {alias}.demo_session_id = ?)", [dsid]
        return f"({alias}.owner_user_id IS NULL AND {alias}.demo_session_id = ?)", [dsid]
    return f"({alias}.owner_user_id IS NULL AND COALESCE({alias}.demo_session_id,'') = '')", []


def _can_access(c, table, row_id, scope, allow_shared_read=True):
    if scope is None:
        return True
    sql_f, args = _scope_sql("t", scope, include_shared_seed=allow_shared_read)
    row = c.execute(f"SELECT 1 FROM {table} t WHERE t.id=? AND ({sql_f})", [row_id] + args).fetchone()
    return bool(row)


def init():
    os.makedirs(os.path.dirname(DB_PATH) or ".", exist_ok=True)
    with _lock, conn() as c:
        c.executescript(SCHEMA)
        _migrate(c)


def _now():
    return dt.datetime.now().isoformat(timespec="seconds")


def _new_patient_code():
    return "P-" + uuid.uuid4().hex[:6].upper()


def _log_activity(c, entity_type, entity_id, action, summary):
    c.execute(
        "INSERT INTO activity_history(entity_type, entity_id, action, summary, created_at) VALUES(?,?,?,?,?)",
        (entity_type, entity_id, action, summary, _now()),
    )


def find_patients(query=None, village=None, scope=None):
    with conn() as c:
        sc_sql, sc_args = _scope_sql("p", scope, include_shared_seed=True)
        sql = f"""
            SELECT p.*,
                   (SELECT v.pregnancy_month FROM visits v WHERE v.patient_id = p.id ORDER BY v.id DESC LIMIT 1) AS pregnancy_month,
                   (SELECT v.risk FROM visits v WHERE v.patient_id = p.id ORDER BY v.id DESC LIMIT 1) AS latest_risk,
                   (SELECT v.bp_systolic FROM visits v WHERE v.patient_id = p.id ORDER BY v.id DESC LIMIT 1) AS latest_bp_sys,
                   (SELECT v.bp_diastolic FROM visits v WHERE v.patient_id = p.id ORDER BY v.id DESC LIMIT 1) AS latest_bp_dia,
                   (SELECT v.bp_not_taken FROM visits v WHERE v.patient_id = p.id ORDER BY v.id DESC LIMIT 1) AS latest_bp_not_taken,
                   (SELECT v.symptoms FROM visits v WHERE v.patient_id = p.id ORDER BY v.id DESC LIMIT 1) AS latest_symptoms,
                   (SELECT v.created_at FROM visits v WHERE v.patient_id = p.id ORDER BY v.id DESC LIMIT 1) AS last_visit_date,
                   (SELECT t.due_date FROM tasks t WHERE t.patient_id = p.id AND t.status = 'open' ORDER BY t.due_date ASC LIMIT 1) AS next_due_date,
                   (SELECT COUNT(*) FROM visits v WHERE v.patient_id = p.id) AS visit_count
            FROM patients p WHERE {sc_sql}
        """
        params = list(sc_args)
        if query:
            sql += " AND (LOWER(p.name) LIKE ? OR LOWER(p.patient_code) LIKE ? OR LOWER(COALESCE(p.village,'')) LIKE ?)"
            q = "%" + query.strip().lower() + "%"
            params.extend([q, q, q])
        if village:
            sql += " AND LOWER(COALESCE(p.village,'')) = ?"
            params.append(village.strip().lower())
        sql += " ORDER BY p.id DESC"
        rows = [dict(r) for r in c.execute(sql, params)]
        for r in rows:
            try:
                r["latest_symptoms"] = json.loads(r.get("latest_symptoms") or "[]")
            except Exception:
                r["latest_symptoms"] = []
        return rows


def find_patients_by_name(name, scope=None):
    with conn() as c:
        sc_sql, sc_args = _scope_sql("p", scope, include_shared_seed=True)
        rows = c.execute(f"SELECT * FROM patients p WHERE LOWER(p.name)=LOWER(?) AND ({sc_sql})", [name.strip()] + sc_args).fetchall()
        return [dict(r) for r in rows]


def create_patient(name, village=None, age=None, phone=None, pregnancy_month=None, scope=None):
    uid, dsid = _scope_vals(scope)
    with _lock, conn() as c:
        code = _new_patient_code()
        cur = c.execute(
            "INSERT INTO patients(patient_code, name, village, age, phone, owner_user_id, demo_session_id, created_at) VALUES(?,?,?,?,?,?,?,?)",
            (code, name.strip(), village, age, phone, uid, dsid, _now()),
        )
        pid = cur.lastrowid
        if pregnancy_month is not None:
            c.execute(
                "INSERT INTO pregnancy_records(patient_id, pregnancy_month, status, updated_at) VALUES(?,?, 'active', ?)",
                (pid, pregnancy_month, _now()),
            )
        _log_activity(c, "patient", pid, "registered", f"Registered patient {name} ({code})")
        return dict(c.execute("SELECT * FROM patients WHERE id=?", (pid,)).fetchone())


def get_patient_profile(patient_id, scope=None):
    with conn() as c:
        if not _can_access(c, "patients", patient_id, scope, allow_shared_read=True):
            return None
        p = c.execute("SELECT * FROM patients WHERE id=?", (patient_id,)).fetchone()
        if not p:
            return None
        visits = [dict(r) for r in c.execute("SELECT * FROM visits WHERE patient_id=? ORDER BY id DESC", (patient_id,))]
        for v in visits:
            v["symptoms"] = json.loads(v["symptoms"] or "[]")
        tasks = [dict(r) for r in c.execute("SELECT * FROM tasks WHERE patient_id=? ORDER BY due_date DESC", (patient_id,))]
        refs = [dict(r) for r in c.execute("SELECT * FROM referrals WHERE patient_id=? ORDER BY id DESC", (patient_id,))]
        return {"patient": dict(p), "visits": visits, "tasks": tasks, "referrals": refs}


def _resolve_or_create_patient(c, name, village, pregnancy_month, patient_id=None, scope=None):
    uid, dsid = _scope_vals(scope)
    if patient_id and _can_access(c, "patients", patient_id, scope, allow_shared_read=False):
        row = c.execute("SELECT id FROM patients WHERE id=?", (patient_id,)).fetchone()
        if row:
            return row["id"]
    sc_sql, sc_args = _scope_sql("p", scope, include_shared_seed=False)
    row = c.execute(f"SELECT p.id FROM patients p WHERE LOWER(p.name)=LOWER(?) AND ({sc_sql}) ORDER BY p.id ASC LIMIT 1", [name.strip()] + sc_args).fetchone()
    if row:
        pid = row["id"]
        if pregnancy_month is not None:
            c.execute(
                "UPDATE pregnancy_records SET pregnancy_month=?, updated_at=? WHERE patient_id=? AND status='active'",
                (pregnancy_month, _now(), pid),
            )
        return pid
    code = _new_patient_code()
    cur = c.execute(
        "INSERT INTO patients(patient_code, name, village, owner_user_id, demo_session_id, created_at) VALUES(?,?,?,?,?,?)",
        (code, name.strip(), village, uid, dsid, _now()),
    )
    pid = cur.lastrowid
    c.execute(
        "INSERT INTO pregnancy_records(patient_id, pregnancy_month, status, updated_at) VALUES(?,?, 'active', ?)",
        (pid, pregnancy_month, _now()),
    )
    return pid


def save_visit(
    rec,
    raw_text,
    language,
    source,
    risk_level,
    next_days,
    asha_name=None,
    village=None,
    today=None,
    patient_id=None,
    client_id=None,
    alerts=None,
    scope=None,
):
    today = today or dt.date.today()
    uid, dsid = _scope_vals(scope)
    with _lock, conn() as c:
        # Idempotent duplicate prevention for offline sync (scoped to owner/session)
        if client_id:
            existing = c.execute("SELECT id, patient_id, owner_user_id, demo_session_id FROM visits WHERE client_id=?", (client_id,)).fetchone()
            if existing:
                same_owner = (existing["owner_user_id"] == uid and (existing["demo_session_id"] or "") == dsid) if scope is not None else True
                if not same_owner:
                    client_id = f"{client_id}:{uid or dsid or 's'}"
                else:
                    task = c.execute("SELECT due_date FROM tasks WHERE visit_id=? ORDER BY id DESC LIMIT 1", (existing["id"],)).fetchone()
                    return existing["id"], (task["due_date"] if task else today.isoformat()), existing["patient_id"], True

        pid = _resolve_or_create_patient(c, rec["name"], village, rec.get("pregnancy_month"), patient_id=patient_id, scope=scope)
        addr = rec.get("address") or {}
        if any(addr.get(k) for k in ("village", "block", "district", "state", "landmark", "house_no", "address_notes")):
            sets = []
            vals = []
            for k in ("village", "block", "district", "state", "landmark", "house_no", "address_notes"):
                if addr.get(k):
                    sets.append(f"{k}=?")
                    vals.append(str(addr[k]).strip())
            if sets:
                vals.append(pid)
                c.execute(f"UPDATE patients SET {', '.join(sets)} WHERE id=?", vals)
        symptoms = rec.get("symptoms") or []
        bp_not_taken = 1 if rec.get("bp_not_taken") else 0
        other_symptoms = (rec.get("other_symptoms") or "").strip() or None
        sym_status = rec.get("symptom_status") or ("reported" if symptoms or other_symptoms else "not_asked")
        cur = c.execute(
            """INSERT INTO visits(
                client_id, patient_id, created_at, name, pregnancy_month,
                bp_systolic, bp_diastolic, bp_not_taken, symptoms, risk,
                raw_text, language, source, asha_name, village, uncertain_fields,
                iron_tablets, tt_injection, symptom_status, other_symptoms,
                owner_user_id, demo_session_id
            ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                client_id,
                pid,
                _now(),
                rec["name"],
                rec.get("pregnancy_month"),
                rec.get("bp_systolic"),
                rec.get("bp_diastolic"),
                bp_not_taken,
                json.dumps(symptoms),
                risk_level,
                raw_text,
                language,
                source,
                asha_name,
                village,
                json.dumps(rec.get("uncertain_fields") or []),
                1 if rec.get("iron_tablets") else 0,
                1 if rec.get("tt_injection") else 0,
                sym_status,
                other_symptoms,
                uid,
                dsid,
            ),
        )
        vid = cur.lastrowid

        c.execute(
            "INSERT INTO vital_measurements(visit_id, bp_systolic, bp_diastolic, bp_not_taken, recorded_at) VALUES(?,?,?,?,?)",
            (vid, rec.get("bp_systolic"), rec.get("bp_diastolic"), bp_not_taken, _now()),
        )
        for s in symptoms:
            c.execute("INSERT INTO visit_symptoms(visit_id, symptom_code) VALUES(?,?)", (vid, s))
        for a in alerts or []:
            c.execute(
                "INSERT INTO risk_alerts(visit_id, patient_id, level, rule_id, reason_en, message_en, message_hi, created_at) VALUES(?,?,?,?,?,?,?,?)",
                (vid, pid, a["level"], a.get("rule_id"), a.get("reason_en"), a.get("message_en"), a.get("message_hi"), _now()),
            )

        # Complete older open follow-ups for this patient (within same scope)
        tsc_sql, tsc_args = _scope_sql("tasks", scope, include_shared_seed=True)
        c.execute(
            f"UPDATE tasks SET status='done', completed_at=? WHERE (patient_id=? OR LOWER(name)=LOWER(?)) AND status='open' AND ({tsc_sql})",
            [_now(), pid, rec["name"]] + tsc_args,
        )
        due = (today + dt.timedelta(days=next_days)).isoformat()
        c.execute(
            "INSERT INTO tasks(visit_id, patient_id, name, due_date, risk, status, owner_user_id, demo_session_id, created_at) VALUES(?,?,?,?,?,'open',?,?,?)",
            (vid, pid, rec["name"], due, risk_level, uid, dsid, _now()),
        )

        if client_id:
            c.execute("INSERT OR IGNORE INTO sync_metadata(client_id, visit_id, synced_at) VALUES(?,?,?)", (client_id, vid, _now()))

        _log_activity(c, "visit", vid, f"saved ({risk_level})", f"Visit recorded for {rec['name']} (risk: {risk_level})")
    return vid, due, pid, False


def add_referral(visit_id, name, village, landmark, lat, lng, link, message, delivery, status="pending",
                 accuracy_m=None, location_captured_at=None, location_source=None,
                 patient_address=None, asha_worker_id=None, confirmed=0, scope=None):
    uid, dsid = _scope_vals(scope)
    with _lock, conn() as c:
        existing = c.execute(
            "SELECT id FROM referrals WHERE visit_id=? AND status!='declined' ORDER BY id DESC LIMIT 1",
            (visit_id,),
        ).fetchone()
        if existing:
            return existing["id"]
        v = c.execute("SELECT patient_id FROM visits WHERE id=?", (visit_id,)).fetchone()
        pid = v["patient_id"] if v else None
        cur = c.execute(
            """INSERT INTO referrals(
                visit_id, patient_id, name, village, landmark, lat, lng, maps_link,
                message, delivery, status, accuracy_m, location_captured_at,
                location_source, patient_address, asha_worker_id, confirmed,
                owner_user_id, demo_session_id, created_at
            ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                visit_id, pid, name, village, landmark, lat, lng, link,
                message, delivery, status, accuracy_m, location_captured_at,
                location_source, patient_address, asha_worker_id, int(confirmed or 0),
                uid, dsid, _now(),
            ),
        )
        rid = cur.lastrowid
        c.execute(
            "INSERT INTO referral_decisions(referral_id, visit_id, decision, reason, decided_at) VALUES(?,?,?,?,?)",
            (rid, visit_id, status, delivery, _now()),
        )
        _log_activity(c, "referral", rid, status, f"Referral {status} for {name}")
        return rid


def update_patient(patient_id, data, scope=None):
    with _lock, conn() as c:
        if not _can_access(c, "patients", patient_id, scope, allow_shared_read=True):
            return None
        allowed = ("name", "village", "block", "district", "state", "landmark", "house_no", "address_notes", "age", "phone")
        sets, vals = [], []
        for k in allowed:
            if k in data:
                v = data[k]
                sets.append(f"{k}=?")
                vals.append(v.strip() if isinstance(v, str) else v)
        if sets:
            vals.append(patient_id)
            c.execute(f"UPDATE patients SET {', '.join(sets)} WHERE id=?", vals)
        if data.get("pregnancy_month") is not None:
            c.execute(
                "UPDATE pregnancy_records SET pregnancy_month=?, updated_at=? WHERE patient_id=? AND status='active'",
                (data["pregnancy_month"], _now(), patient_id),
            )
    return get_patient_profile(patient_id, scope=scope)


def get_worker_profile(user_id=None, demo_session_id=None):
    with conn() as c:
        if user_id is not None and str(user_id).isdigit():
            r = c.execute("SELECT * FROM workers WHERE user_id=? ORDER BY id DESC LIMIT 1", (int(user_id),)).fetchone()
            return dict(r) if r else None
        if demo_session_id:
            r = c.execute("SELECT * FROM workers WHERE user_id IS NULL AND demo_session_id=? ORDER BY id DESC LIMIT 1", (demo_session_id,)).fetchone()
            if r:
                return dict(r)
        r = c.execute("SELECT * FROM workers WHERE user_id IS NULL AND COALESCE(demo_session_id,'')='' ORDER BY id ASC LIMIT 1").fetchone()
        return dict(r) if r else None


def save_worker_profile(data, user_id=None, demo_session_id=None):
    name = (data.get("name") or "").strip()
    if not name:
        return None
    wcode = (data.get("worker_code") or "").strip() or ("ASHA-" + uuid.uuid4().hex[:4].upper())
    phone = (data.get("phone") or "").strip() or None
    village = (data.get("village") or "").strip() or None
    uid = int(user_id) if (user_id is not None and str(user_id).isdigit()) else None
    dsid = "" if uid is not None else (demo_session_id or "")
    with _lock, conn() as c:
        existing = None
        if uid is not None:
            existing = c.execute("SELECT id FROM workers WHERE user_id=?", (uid,)).fetchone()
        elif dsid:
            existing = c.execute("SELECT id FROM workers WHERE user_id IS NULL AND demo_session_id=?", (dsid,)).fetchone()
        else:
            existing = c.execute("SELECT id FROM workers WHERE worker_code=? AND user_id IS NULL AND COALESCE(demo_session_id,'')=''", (wcode,)).fetchone()
        if existing:
            c.execute(
                "UPDATE workers SET name=?, worker_code=?, phone=?, village=? WHERE id=?",
                (name, wcode, phone, village, existing["id"]),
            )
            wid = existing["id"]
        else:
            if c.execute("SELECT 1 FROM workers WHERE worker_code=?", (wcode,)).fetchone():
                wcode = wcode + "-" + uuid.uuid4().hex[:3].upper()
            cur = c.execute(
                "INSERT INTO workers(worker_code, name, phone, village, user_id, demo_session_id, created_at) VALUES(?,?,?,?,?,?,?)",
                (wcode, name, phone, village, uid, dsid, _now()),
            )
            wid = cur.lastrowid
        r = c.execute("SELECT * FROM workers WHERE id=?", (wid,)).fetchone()
        return dict(r) if r else None


def record_referral_decision(visit_id, decision, reason=None, decided_by=None, scope=None):
    uid, dsid = _scope_vals(scope)
    with _lock, conn() as c:
        if not _can_access(c, "visits", visit_id, scope, allow_shared_read=True):
            return None
        v = c.execute("SELECT name, patient_id, village FROM visits WHERE id=?", (visit_id,)).fetchone()
        if not v:
            return None
        rid = None
        if decision == "declined":
            cur = c.execute(
                "INSERT INTO referrals(visit_id, patient_id, name, village, delivery, status, owner_user_id, demo_session_id, created_at) VALUES(?,?,?,?, 'declined by worker', 'declined', ?, ?, ?)",
                (visit_id, v["patient_id"], v["name"], v["village"], uid, dsid, _now()),
            )
            rid = cur.lastrowid
        c.execute(
            "INSERT INTO referral_decisions(referral_id, visit_id, decision, reason, decided_by, decided_at) VALUES(?,?,?,?,?,?)",
            (rid, visit_id, decision, reason, decided_by, _now()),
        )
        _log_activity(c, "referral", rid or visit_id, decision, f"Referral decision '{decision}' for {v['name']}")
        return rid


def get_visit(vid, scope=None):
    with conn() as c:
        if not _can_access(c, "visits", vid, scope, allow_shared_read=True):
            return None
        r = c.execute("SELECT * FROM visits WHERE id=?", (vid,)).fetchone()
    return dict(r) if r else None


def set_referral_status(rid, status, scope=None):
    with _lock, conn() as c:
        if not _can_access(c, "referrals", rid, scope, allow_shared_read=True):
            return False
        c.execute("UPDATE referrals SET status=? WHERE id=?", (status, rid))
        _log_activity(c, "referral", rid, status, f"Referral #{rid} marked {status}")
    return True


def set_task_status(tid, status, due_date=None, scope=None):
    with _lock, conn() as c:
        if not _can_access(c, "tasks", tid, scope, allow_shared_read=True):
            return False
        if due_date:
            c.execute("UPDATE tasks SET status=?, due_date=? WHERE id=?", (status, due_date, tid))
            _log_activity(c, "task", tid, "rescheduled", f"Follow-up #{tid} rescheduled to {due_date}")
        else:
            comp = _now() if status == "done" else None
            c.execute("UPDATE tasks SET status=?, completed_at=? WHERE id=?", (status, comp, tid))
            _log_activity(c, "task", tid, status, f"Follow-up #{tid} marked {status}")
    return True


def reset():
    with _lock, conn() as c:
        c.executescript("""
            DELETE FROM sync_metadata;
            DELETE FROM activity_history;
            DELETE FROM referral_decisions;
            DELETE FROM referrals;
            DELETE FROM tasks;
            DELETE FROM risk_alerts;
            DELETE FROM visit_symptoms;
            DELETE FROM vital_measurements;
            DELETE FROM visits;
            DELETE FROM pregnancy_records;
            DELETE FROM patients;
        """)


def export_all(scope=None):
    with conn() as c:
        p_sql, p_args = _scope_sql("p", scope, include_shared_seed=True)
        v_sql, v_args = _scope_sql("v", scope, include_shared_seed=True)
        t_sql, t_args = _scope_sql("t", scope, include_shared_seed=True)
        r_sql, r_args = _scope_sql("r", scope, include_shared_seed=True)
        return {
            "exported_at": _now(),
            "note": "Synthetic demonstration records only.",
            "patients": [dict(r) for r in c.execute(f"SELECT * FROM patients p WHERE {p_sql} ORDER BY p.id", p_args)],
            "visits": [dict(r) for r in c.execute(f"SELECT * FROM visits v WHERE {v_sql} ORDER BY v.id", v_args)],
            "tasks": [dict(r) for r in c.execute(f"SELECT * FROM tasks t WHERE {t_sql} ORDER BY t.id", t_args)],
            "referrals": [dict(r) for r in c.execute(f"SELECT * FROM referrals r WHERE {r_sql} ORDER BY r.id", r_args)],
            "risk_alerts": [dict(r) for r in c.execute(f"SELECT ra.* FROM risk_alerts ra JOIN visits v ON v.id=ra.visit_id WHERE {v_sql} ORDER BY ra.id", v_args)],
        }


def dashboard(today=None, scope=None):
    today = (today or dt.date.today()).isoformat()
    with conn() as c:
        t_sql, t_args = _scope_sql("t", scope, include_shared_seed=True)
        r_sql, r_args = _scope_sql("r", scope, include_shared_seed=True)
        p_sql, p_args = _scope_sql("p", scope, include_shared_seed=True)
        v_sql, v_args = _scope_sql("v", scope, include_shared_seed=True)
        rows = [
            dict(r)
            for r in c.execute(
                f"""SELECT t.id task_id, t.patient_id, t.name, t.due_date, t.risk, t.status,
                          v.pregnancy_month, v.bp_systolic, v.bp_diastolic, v.bp_not_taken,
                          v.symptoms, v.id visit_id, v.village, v.created_at visit_date
                   FROM tasks t JOIN visits v ON v.id=t.visit_id WHERE {t_sql} ORDER BY t.due_date""",
                t_args,
            )
        ]
        refs = [dict(r) for r in c.execute(f"SELECT * FROM referrals r WHERE {r_sql} ORDER BY r.id DESC", r_args)]
        total_patients = c.execute(f"SELECT COUNT(*) FROM patients p WHERE {p_sql}", p_args).fetchone()[0]
        total_visits = c.execute(f"SELECT COUNT(*) FROM visits v WHERE {v_sql}", v_args).fetchone()[0]
        risk_counts = {"red": 0, "yellow": 0, "green": 0, "incomplete": 0}
        for r in c.execute(f"SELECT v.risk, COUNT(*) cnt FROM visits v WHERE {v_sql} GROUP BY v.risk", v_args):
            if r["risk"] in risk_counts:
                risk_counts[r["risk"]] = r["cnt"]
        alerts = [
            dict(r)
            for r in c.execute(
                f"""SELECT ra.*, v.name, v.bp_systolic, v.bp_diastolic, v.pregnancy_month, v.symptoms
                   FROM risk_alerts ra JOIN visits v ON v.id=ra.visit_id WHERE {v_sql} ORDER BY ra.id DESC LIMIT 50""",
                v_args,
            )
        ]
        activity = [dict(r) for r in c.execute("SELECT * FROM activity_history ORDER BY id DESC LIMIT 15")]
        recent_visits = [
            dict(r)
            for r in c.execute(
                """SELECT v.id, v.patient_id, v.name, p.patient_code, v.pregnancy_month,
                          v.bp_systolic, v.bp_diastolic, v.bp_not_taken, v.risk, v.created_at,
                          (SELECT t.status FROM tasks t WHERE t.visit_id = v.id ORDER BY t.id DESC LIMIT 1) AS followup_status,
                          (SELECT t.due_date FROM tasks t WHERE t.visit_id = v.id ORDER BY t.id DESC LIMIT 1) AS followup_due
                   FROM visits v LEFT JOIN patients p ON p.id = v.patient_id
                   ORDER BY v.id DESC LIMIT 10"""
            )
        ]

    for r in rows:
        r["symptoms"] = json.loads(r["symptoms"] or "[]")
    for a in alerts:
        a["symptoms"] = json.loads(a["symptoms"] or "[]")

    open_ = [r for r in rows if r["status"] == "open"]
    return {
        "today": today,
        "stats": {
            "total_patients": total_patients,
            "total_visits": total_visits,
            "urgent_count": sum(1 for r in open_ if r["risk"] == "red"),
            "today_count": sum(1 for r in open_ if r["due_date"] == today),
            "overdue_count": sum(1 for r in open_ if r["due_date"] < today),
            "upcoming_count": sum(1 for r in open_ if r["due_date"] > today),
            "pending_referrals": sum(1 for r in refs if r["status"] == "pending"),
            "completed_count": sum(1 for r in rows if r["status"] == "done"),
            "risk_distribution": risk_counts,
        },
        "urgent": [r for r in open_ if r["risk"] == "red"],
        "today_visits": [r for r in open_ if r["due_date"] == today],
        "upcoming": [r for r in open_ if r["due_date"] > today],
        "overdue": [r for r in open_ if r["due_date"] < today],
        "referrals": refs,
        "completed": [r for r in rows if r["status"] == "done"],
        "alerts": alerts,
        "activity": activity,
        "recent_visits": recent_visits,
    }
