"""Patient consent & data minimization workflow for ASHA Talk."""
import db


def record(patient_id=None, patient_name=None, consent_given=True, processing_mode="local_parser", recorded_by="demo"):
    with db._lock, db.conn() as c:
        cur = c.execute(
            """INSERT INTO patient_consents(patient_id, patient_name, consent_given, processing_mode, withdrawn, recorded_by, recorded_at)
               VALUES(?,?,?,?,0,?,?)""",
            (patient_id, patient_name, 1 if consent_given else 0, processing_mode or "local_parser", recorded_by or "demo", db._now()),
        )
        return cur.lastrowid


def withdraw(consent_id):
    with db._lock, db.conn() as c:
        c.execute("UPDATE patient_consents SET withdrawn=1 WHERE id=?", (int(consent_id),))


def get_for_patient(patient_id):
    with db.conn() as c:
        return [dict(r) for r in c.execute("SELECT * FROM patient_consents WHERE patient_id=? ORDER BY id DESC", (int(patient_id),))]
