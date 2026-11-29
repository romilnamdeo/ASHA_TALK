"""ASHA Talk: standard-library-only REST & static server (no pip install needed).
Starts without any API key. Uses SQLite for persistent storage."""
import datetime as dt
import json
import mimetypes
import os
import re
import sys
import tempfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import db
import llm
import referral
import visit_parser as vp
from risk import DISCLAIMER, REVIEW_STATUS, RULE_VERSION, RULES, SYMPTOM_CODES, check_risk

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FRONT = os.environ.get("ASHA_FRONTEND_DIR") or os.path.join(ROOT, "frontend")
DATA = os.environ.get("ASHA_DATA_DIR") or os.path.join(ROOT, "data")
MAX_BODY_BYTES = 1024 * 1024  # 1 MB request-size limit

with open(os.path.join(DATA, "followup.json"), encoding="utf-8") as _f:
    NEXT_DAYS = json.load(_f)["days_until_next_visit"]

SYM_HI = {
    "swelling": "सूजन",
    "headache": "सिर दर्द",
    "severe_headache": "तेज़ सिर दर्द",
    "blurred_vision": "धुंधला दिखना",
    "bleeding": "ब्लीडिंग",
    "fever": "बुखार",
    "convulsions": "दौरे",
    "reduced_baby_movement": "बच्चा कम हिल रहा",
    "severe_abdominal_pain": "तेज़ पेट दर्द",
    "water_break": "पानी की थैली फटी",
    "breathlessness": "साँस फूलना",
    "pallor": "पीलापन",
}

SYM_MR = {
    "swelling": "सूज",
    "headache": "डोकेदुखी",
    "severe_headache": "तीव्र डोकेदुखी",
    "blurred_vision": "धूसर दिसणे",
    "bleeding": "रक्तस्त्राव",
    "fever": "ताप",
    "convulsions": "झटके",
    "reduced_baby_movement": "बाळाची हालचाल कमी",
    "severe_abdominal_pain": "तीव्र पोटदुखी",
    "water_break": "पाणी गेले",
    "breathlessness": "दम लागणे",
    "pallor": "फिकटपणा",
}

QUESTIONS = {
    "name": ("महिला का नाम क्या है?", "What is the patient's name?", "Mahila ka naam kya hai?", "रुग्णाचे नाव काय आहे?"),
    "pregnancy_month": ("कितने महीने की गर्भवती हैं?", "How many months pregnant?", "Kitne mahine ki pregnant hain?", "गर्भारपणाचा कितवा महिना सुरू आहे?"),
    "bp": ("बीपी कितना था? ऊपर वाला और नीचे वाला बोलें, या 'नहीं लिया' बोलें।", "What was the BP? Say both numbers, or say 'not taken'.", "BP kitna tha? Dono number bolein ya 'nahi liya' bolein.", "बीपी किती होता? दोन्ही आकडे सांगा किंवा 'मोजले नाही' म्हणा."),
    "bp_invalid": ("बीपी ठीक से समझ नहीं आया (60-260 / 30-160 से बाहर या नीचे वाला बड़ा)। फिर से बोलें, जैसे 140 बाय 90।", "BP looks out of range or diastolic >= systolic. Please re-enter, e.g. 140 by 90.", "BP theek se samajh nahi aaya. Phir se bolein, jaise 140 by 90.", "बीपी नीट समजला नाही. कृपया पुन्हा सांगा, जसे 140 बाय 90."),
    "month_invalid": ("महीना 1 से 9 के बीच बोलें।", "Please say a pregnancy month from 1 to 9.", "Mahina 1 se 9 ke beech bolein.", "महिना 1 ते 9 मध्ये सांगा."),
}

FIELDS = (
    "patient_id",
    "name",
    "pregnancy_month",
    "bp_systolic",
    "bp_diastolic",
    "bp_not_taken",
    "symptoms",
    "iron_tablets",
    "tt_injection",
    "uncertain_fields",
    "correction_details",
)


def empty():
    return {k: None for k in FIELDS} | {"symptoms": [], "uncertain_fields": [], "bp_not_taken": False}


def merge(base, new, union_symptoms=True):
    out = dict(base)
    for k in FIELDS:
        v = new.get(k)
        if k == "symptoms":
            out[k] = sorted(set(base.get(k) or []) | set(v or [])) if union_symptoms else list(v or [])
        elif k == "uncertain_fields":
            out[k] = sorted(set(base.get(k) or []) | set(v or [])) if union_symptoms else list(v or [])
        elif v is not None:
            out[k] = v
    return out


def extract(text):
    """Returns (record, source, notes). AI if key set and call works, else built-in parser."""
    parsed = vp.parse_visit(text)
    notes = []
    if parsed.get("bp_changed"):
        notes.append("bp_changed")
    if llm.key_set():
        try:
            ai_rec = llm.extract_with_ai(text, SYMPTOM_CODES)
            if ai_rec.get("correction_details"):
                notes.append("bp_changed")
            return ai_rec, "AI (Anthropic)", notes
        except Exception as e:
            notes.append("ai_failed")
            return parsed, "built-in parser (AI call failed: %s)" % type(e).__name__, notes
    return parsed, "built-in parser (AI key not set)", notes


def validate(rec, allow_missing_bp=False):
    """Returns the first problem as a question key, or None if the record is ready."""
    if not rec.get("name"):
        return "name"
    m = rec.get("pregnancy_month")
    if m is None:
        return "pregnancy_month"
    if not 1 <= m <= 9:
        rec["pregnancy_month"] = None
        return "month_invalid"
    if rec.get("bp_not_taken") and allow_missing_bp:
        return None
    s, d = rec.get("bp_systolic"), rec.get("bp_diastolic")
    if s is None or d is None:
        if rec.get("bp_not_taken"):
            return None
        return "bp"
    if not (60 <= s <= 260 and 30 <= d <= 160 and d < s):
        rec["bp_systolic"] = rec["bp_diastolic"] = None
        return "bp_invalid"
    return None


def readback(rec, notes):
    sy = rec.get("symptoms") or []
    bp_hi = "नहीं लिया गया" if rec.get("bp_not_taken") or rec.get("bp_systolic") is None else "%s बाय %s" % (rec["bp_systolic"], rec["bp_diastolic"])
    bp_en = "not recorded" if rec.get("bp_not_taken") or rec.get("bp_systolic") is None else "%s/%s" % (rec["bp_systolic"], rec["bp_diastolic"])
    bp_hl = "nahi liya" if rec.get("bp_not_taken") or rec.get("bp_systolic") is None else "%s by %s" % (rec["bp_systolic"], rec["bp_diastolic"])
    bp_mr = "मोजले नाही" if rec.get("bp_not_taken") or rec.get("bp_systolic") is None else "%s बाय %s" % (rec["bp_systolic"], rec["bp_diastolic"])
    hi = "%s, %s महीने, बीपी %s, लक्षण: %s। क्या यह सही है?" % (
        rec["name"],
        rec["pregnancy_month"],
        bp_hi,
        ", ".join(SYM_HI.get(s, s) for s in sy) or "कोई नहीं",
    )
    en = "%s, %s months, BP %s, symptoms: %s. Is this correct?" % (
        rec["name"],
        rec["pregnancy_month"],
        bp_en,
        ", ".join(sy).replace("_", " ") or "none",
    )
    hl = "%s, %s mahine, BP %s, lakshan: %s. Kya yeh sahi hai?" % (
        rec["name"],
        rec["pregnancy_month"],
        bp_hl,
        ", ".join(sy).replace("_", " ") or "koi nahi",
    )
    mr = "%s, %s महिने, बीपी %s, लक्षणे: %s. हे बरोबर आहे का?" % (
        rec["name"],
        rec["pregnancy_month"],
        bp_mr,
        ", ".join(SYM_MR.get(s, s) for s in sy) or "काही नाही",
    )
    if "bp_changed" in notes:
        hi = "बीपी दो बार बोला गया, आख़िरी वाला लिया है। " + hi
        en = "BP was said twice; the last one is used. " + en
        hl = "BP do baar bola gaya; aakhri wala liya hai. " + hl
        mr = "बीपी दोनदा सांगितला; शेवटचा आकडा घेतला आहे. " + mr
    return hi, en, hl, mr


def api_process(b):
    text = (b.get("text") or "").strip()
    draft = b.get("draft") or None
    answering = b.get("answering")
    if not text:
        return 400, {"error": "empty text"}

    notes, source = [], "built-in parser"
    if draft and answering:
        rec = merge(draft, vp.parse_answer(answering, text))
    else:
        new, source, notes = extract(text)
        if draft:
            if draft.get("name") and not re.search(r"(naam|name|नाम|नाव)", text, re.I):
                new["name"] = None
            rec = merge(draft, new)
        else:
            rec = merge(empty(), new)

    # Check for duplicate patients with same name if patient_id is not yet selected
    duplicate_patients = []
    if rec.get("name") and not rec.get("patient_id"):
        matches = db.find_patients_by_name(rec["name"])
        if len(matches) > 1:
            duplicate_patients = matches

    problem = validate(rec, allow_missing_bp=bool(rec.get("bp_not_taken")))
    out = {
        "record": rec,
        "source": source,
        "notes": notes,
        "complete": problem is None,
        "next_question": None,
        "duplicate_patients": duplicate_patients,
    }
    if problem:
        key = (
            "bp"
            if problem in ("bp", "bp_invalid")
            else ("pregnancy_month" if problem in ("pregnancy_month", "month_invalid") else "name")
        )
        hi, en, hl, mr = QUESTIONS[problem]
        out["next_question"] = {"field": key, "hi": hi, "en": en, "hinglish": hl, "mr": mr}
    else:
        out["risk"] = check_risk(rec)
        out["readback_hi"], out["readback_en"], out["readback_hinglish"], out["readback_mr"] = readback(rec, notes)
    return 200, out


def api_save(b):
    rec = merge(empty(), b.get("record") or {}, union_symptoms=False)
    problem = validate(rec, allow_missing_bp=True)
    if problem:
        return 400, {"error": "record incomplete or invalid", "problem": problem}
    risk = check_risk(rec)
    next_days = NEXT_DAYS.get(risk["level"], 7)
    vid, due, pid, duplicate_sync = db.save_visit(
        rec,
        b.get("raw_text", ""),
        b.get("language", ""),
        b.get("source", ""),
        risk["level"],
        next_days,
        b.get("asha_name"),
        b.get("village"),
        patient_id=rec.get("patient_id") or b.get("patient_id"),
        client_id=b.get("client_id"),
        alerts=risk["alerts"],
    )
    return 200, {
        "visit_id": vid,
        "patient_id": pid,
        "next_visit_due": due,
        "risk": risk,
        "referral_suggested": risk["level"] == "red",
        "duplicate_sync": duplicate_sync,
    }


def api_referral(b):
    v = db.get_visit(b.get("visit_id"))
    if not v:
        return 404, {"error": "visit not found"}
    syms = json.loads(v["symptoms"] or "[]")
    risk = check_risk({"bp_systolic": v["bp_systolic"], "bp_diastolic": v["bp_diastolic"], "symptoms": syms})
    lat, lng = b.get("lat"), b.get("lng")
    link = referral.maps_link(lat, lng)
    village = b.get("village") or v.get("village")
    top = [a["reason_en"] for a in risk["alerts"] if a["level"] == risk["level"]]
    msg = referral.build_message(v, top, b.get("asha_name"), b.get("asha_phone"), village, b.get("landmark"), link, symptoms=syms)
    delivery, sent_ok = referral.send_with_status(msg)
    status = "sent" if sent_ok else "pending"
    rid = db.add_referral(v["id"], v["name"], village, b.get("landmark"), lat, lng, link, msg, delivery, status=status)
    return 200, {"referral_id": rid, "message": msg, "maps_link": link, "delivery": delivery, "status": status}


def api_referral_decline(b):
    vid = b.get("visit_id")
    if not vid or not db.get_visit(vid):
        return 404, {"error": "visit not found"}
    rid = db.record_referral_decision(vid, "declined", b.get("reason") or "Worker declined referral", b.get("asha_name"))
    return 200, {"referral_id": rid, "status": "declined"}


def api_seed(_b):
    today = dt.date.today()

    def visit(name, month, s, d, sy, days_ago, village="Demo Gaon", bp_not_taken=False):
        rec = empty() | {
            "name": name,
            "pregnancy_month": month,
            "bp_systolic": s,
            "bp_diastolic": d,
            "bp_not_taken": bp_not_taken,
            "symptoms": sy,
        }
        risk = check_risk(rec)
        r = risk["level"]
        return db.save_visit(
            rec,
            "(demo data)",
            "demo",
            "demo seed",
            r,
            NEXT_DAYS.get(r, 7),
            "Sunita Kumari (Demo ASHA)",
            village,
            today=today - dt.timedelta(days=days_ago),
            alerts=risk["alerts"],
        )[0]

    visit("Radha (demo)", 5, 118, 76, [], 40, "Rampur")
    visit("Radha (demo)", 6, 120, 78, [], 31, "Rampur")  # overdue (green: 30d)
    visit("Meena (demo)", 4, 110, 70, [], 36, "Kishanpur")  # overdue
    visit("Geeta (demo)", 8, 142, 92, [], 7, "Rampur")  # yellow, due today
    visit("Pooja (demo)", 3, 112, 72, [], 0, "Sitapur")  # green, upcoming in 30d
    visit("Kiran (demo)", 5, None, None, [], 0, "Sitapur", bp_not_taken=True)  # incomplete
    v_red = visit("Rekha (demo)", 7, 150, 100, ["swelling", "headache"], 0, "Rampur")  # urgent RED
    v_old = visit("Savita (demo)", 8, 165, 112, [], 2, "Kishanpur")  # urgent, referral acknowledged
    rid = db.add_referral(v_old, "Savita (demo)", "Kishanpur", "near the temple", None, None, None, "demo referral", "demo data")
    db.set_referral_status(rid, "acknowledged")
    return 200, {"seeded": True, "urgent_example_visit_id": v_red}


def api_config(_b=None):
    return 200, {
        "app_name": "ASHA Talk",
        "ai_key_set": llm.key_set(),
        "model": os.environ.get("LLM_MODEL", "claude-sonnet-5-5"),
        "telegram_set": referral.telegram_configured(),
        "stt": "browser (Web Speech API, no key needed)",
        "rule_version": RULE_VERSION,
        "review_status": REVIEW_STATUS,
        "version": "asha-talk-1.0",
    }


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, obj=None, raw=None, ctype="application/json"):
        data = raw if raw is not None else json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype + ("; charset=utf-8" if ctype.startswith("text") or ctype == "application/json" else ""))
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(data)

    def _body(self):
        try:
            n = int(self.headers.get("Content-Length") or 0)
            if n > MAX_BODY_BYTES:
                # Drain bounded payload so HTTP/1.1 clients (e.g. urllib through Docker proxy) receive 413 without write deadlock
                rem = min(n, MAX_BODY_BYTES * 2)
                while rem > 0:
                    chunk = self.rfile.read(min(rem, 65536))
                    if not chunk:
                        break
                    rem -= len(chunk)
                return {"__too_large__": True}
            return json.loads(self.rfile.read(n) or b"{}")
        except Exception:
            return {}

    def do_GET(self):
        u = urlparse(self.path)
        if u.path == "/api/config":
            return self._send(*api_config())
        if u.path == "/healthz":
            return self._send(200, {"ok": True, "app": "ASHA Talk"})
        if u.path == "/api/rules":
            return self._send(200, {"version": RULE_VERSION, "review_status": REVIEW_STATUS, "disclaimer": DISCLAIMER, "rules": RULES, "next_days": NEXT_DAYS})
        if u.path == "/api/export":
            return self._send(200, db.export_all())
        if u.path == "/api/patients":
            qs = parse_qs(u.query)
            q = qs.get("q", [None])[0]
            v = qs.get("village", [None])[0]
            return self._send(200, {"patients": db.find_patients(q, v)})
        if u.path.startswith("/api/patients/"):
            try:
                pid = int(u.path.split("/")[3])
                prof = db.get_patient_profile(pid)
                return self._send(200, prof) if prof else self._send(404, {"error": "patient not found"})
            except (ValueError, IndexError):
                return self._send(400, {"error": "invalid patient id"})
        if u.path == "/api/dashboard":
            q = parse_qs(u.query).get("today", [None])[0]
            try:
                t = dt.date.fromisoformat(q) if q else None
            except ValueError:
                t = None
            return self._send(200, db.dashboard(t))

        path = "/index.html" if u.path in ("/", "") else u.path
        full = os.path.realpath(os.path.join(FRONT, path.lstrip("/")))
        if not full.startswith(os.path.realpath(FRONT)) or not os.path.isfile(full):
            return self._send(404, {"error": "not found"})
        with open(full, "rb") as f:
            self._send(200, raw=f.read(), ctype=mimetypes.guess_type(full)[0] or "application/octet-stream")

    def do_POST(self):
        u = urlparse(self.path).path
        b = self._body()
        if b.get("__too_large__"):
            self.close_connection = True
            data = json.dumps({"error": "request body too large"}).encode()
            self.send_response(413)
            self.send_header("Connection", "close")
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return

        routes = {
            "/api/classify": lambda x: (200, {"kind": vp.classify_confirmation(x.get("text", ""))}),
            "/api/process": api_process,
            "/api/visits": api_save,
            "/api/referrals": api_referral,
            "/api/referrals/decline": api_referral_decline,
            "/api/demo/seed": api_seed,
        }
        try:
            if u in routes:
                return self._send(*routes[u](b))
            if u == "/api/patients":
                name = (b.get("name") or "").strip()
                if not name:
                    return self._send(400, {"error": "patient name required"})
                p = db.create_patient(name, b.get("village"), b.get("age"), b.get("phone"), b.get("pregnancy_month"))
                return self._send(200, {"patient": p})
            if u == "/api/demo/reset":
                db.reset()
                return self._send(200, {"reset": True})
            if u.startswith("/api/referrals/") and u.endswith("/ack"):
                db.set_referral_status(int(u.split("/")[3]), "acknowledged")
                return self._send(200, {"ok": True})
            if u.startswith("/api/referrals/") and u.endswith("/complete"):
                db.set_referral_status(int(u.split("/")[3]), "completed")
                return self._send(200, {"ok": True})
            if u.startswith("/api/tasks/") and u.endswith("/done"):
                db.set_task_status(int(u.split("/")[3]), "done")
                return self._send(200, {"ok": True})
            if u.startswith("/api/tasks/") and u.endswith("/reschedule"):
                due = b.get("due_date")
                if not due:
                    return self._send(400, {"error": "due_date required"})
                dt.date.fromisoformat(due)
                db.set_task_status(int(u.split("/")[3]), "open", due_date=due)
                return self._send(200, {"ok": True})
        except ValueError:
            return self._send(400, {"error": "invalid parameter"})
        except Exception as e:
            return self._send(500, {"error": "server error: %s" % type(e).__name__})
        self._send(404, {"error": "not found"})


def make_server(port):
    try:
        db.init()
    except Exception:
        db.DB_PATH = os.path.join(tempfile.gettempdir(), "asha.db")
        db.init()
    return ThreadingHTTPServer(("0.0.0.0", port), H)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8000"))
    print("ASHA Talk running on http://localhost:%d  (AI key set: %s)" % (port, llm.key_set()), flush=True)
    make_server(port).serve_forever()
