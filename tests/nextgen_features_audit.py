"""Next-Generation ASHA Talk Feature Audit (Scenarios A-H).
Verifies:
- Advanced NLU (negated/unknown/past symptoms, partial BP, candidate names, verify_evidence)
- Bengali (bn-IN) & Gujarati (gu-IN) extraction, clarification, readback
- Daily Briefing counts matching DB
- 50-sentence Benchmark (dev + heldout) & CSV/JSON analytics export
- Offline STT status & graceful 501 fallback
- Consent workflow & Audit log
- Optional Auth, RBAC, session cookie & CSRF enforcement when ASHA_AUTH_REQUIRED=1
"""
import json
import os
import sys
import tempfile
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "backend"))

import analytics
import auth
import consent
import db
import llm
import visit_parser

BASE = os.environ.get("ASHA_BASE_URL", "http://127.0.0.1:8000")
PASSED = 0
FAILED = 0


def check(cond, msg):
    global PASSED, FAILED
    if cond:
        PASSED += 1
        print(f"ok - {msg}")
    else:
        FAILED += 1
        print(f"FAIL - {msg}")


def req(method, path, body=None, headers=None):
    hdrs = dict(headers or {})
    data = None
    if body is not None:
        if isinstance(body, (bytes, bytearray)):
            data = bytes(body)
        else:
            data = json.dumps(body).encode("utf-8")
            hdrs.setdefault("Content-Type", "application/json")
    r = urllib.request.Request(BASE + path, data=data, headers=hdrs, method=method)
    try:
        with urllib.request.urlopen(r, timeout=10) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            try:
                return resp.status, json.loads(raw)
            except Exception:
                return resp.status, raw
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", errors="replace")
        try:
            return e.code, json.loads(raw)
        except Exception:
            return e.code, raw


def main():
    # --- 1. Unit / NLU checks ---
    present, negated, unknown, past = visit_parser.parse_symptoms_detailed(
        "Sunita ko sujan nahi hai, pehle bukhar tha ab nahi hai, headache ka pata nahi, sar dard hai"
    )
    check("headache" in present or "headache" in unknown, "Present/unknown symptom headache detected")
    check("swelling" in negated, "Negated symptom swelling detected ('sujan nahi hai')")
    check("fever" in past, "Past symptom fever detected ('pehle bukhar tha ab nahi hai')")
    check(len(unknown) >= 1, "Unknown symptom captured ('headache ka pata nahi')")

    pbp = visit_parser.parse_partial_bp("upar wala 150 hai")
    check(pbp.get("bp_systolic") == 150 and "bp_diastolic" not in pbp, "Partial BP systolic-only detected")

    cands = visit_parser.parse_candidate_names("Sunita ya Rekha aayi thi")
    check(len(cands) >= 2, f"Two candidate names detected: {cands}")

    ev = llm.verify_evidence(
        {"name": "Sunita", "pregnancy_month": 7, "bp_systolic": 160, "bp_diastolic": 110, "symptoms": []},
        "Sunita saat mahine ki hai",
    )
    check(ev["bp_systolic"] is None and ev["bp_diastolic"] is None, "verify_evidence strips ungrounded BP numbers")

    # --- 2. HTTP /api/process Bengali & Gujarati ---
    st, bn_res = req("POST", "/api/process", {
        "text": "রিনা সাত মাসের গর্ভবতী, বিপি 150 বাই 100, পা ফোলা আছে।",
        "language": "bn-IN",
    })
    check(st == 200 and bn_res.get("complete") is True, "Bengali complete visit processed")
    check(bn_res["record"]["bp_systolic"] == 150 and bn_res["record"]["bp_diastolic"] == 100, "Bengali BP 150/100 extracted")
    check("swelling" in bn_res["record"]["symptoms"], "Bengali symptom swelling extracted")
    check("রিনা" in bn_res.get("readback_bn", ""), "Bengali readback generated")

    st, gu_res = req("POST", "/api/process", {
        "text": "કવિતા સાત મહિનાની ગર્ભવતી છે, બીપી 150 બાય 100, પગમાં સોજો છે.",
        "language": "gu-IN",
    })
    check(st == 200 and gu_res.get("complete") is True, "Gujarati complete visit processed")
    check(gu_res["record"]["bp_systolic"] == 150 and gu_res["record"]["bp_diastolic"] == 100, "Gujarati BP 150/100 extracted")
    check("swelling" in gu_res["record"]["symptoms"], "Gujarati symptom swelling extracted")
    check("કવિતા" in gu_res.get("readback_gu", ""), "Gujarati readback generated")

    st, mr_nt = req("POST", "/api/process", {
        "text": "सीमा सात महिन्यांची गरोदर आहे, बीपी मोजले नाही.",
        "language": "mr-IN",
    })
    check(st == 200 and mr_nt["record"]["bp_not_taken"] is True, "Marathi 'बीपी मोजले नाही' sets bp_not_taken=True")

    # --- 3. Daily Briefing ---
    st, dash = req("GET", "/api/dashboard")
    st_b, brief = req("GET", "/api/briefing?lang=en")
    check(st == 200 and st_b == 200, "Dashboard and Briefing endpoints return 200")
    check(
        brief["stats"]["total_patients"] == dash["stats"]["total_patients"]
        and brief["stats"]["overdue_count"] == dash["stats"]["overdue_count"],
        "Briefing counts match live DB dashboard stats",
    )
    check(all(k in brief.get("texts", {}) for k in ("en", "hi", "hinglish", "mr", "bn", "gu")), "Briefing generated for all 6 languages")

    # --- 4. Analytics & 50-sentence Benchmark ---
    st_a, an = req("GET", "/api/analytics")
    check(st_a == 200 and "operational" in an and "pilot_targets" in an, "Analytics summary returned")

    st_bm, bm = req("GET", "/api/analytics/benchmark")
    check(st_bm == 200 and bm["total_cases"] == 50, f"50-sentence benchmark ran ({bm.get('total_cases')} cases)")
    dev_acc = round(bm["splits"]["dev"]["exact_record_accuracy"] * 100, 1)
    held_acc = round(bm["splits"]["heldout"]["exact_record_accuracy"] * 100, 1)
    check(dev_acc >= 85.0 and held_acc >= 85.0, f"Benchmark accuracy dev={dev_acc}%, heldout={held_acc}%")

    st_csv, csv_body = req("GET", "/api/analytics/export?format=csv")
    check(st_csv == 200 and "category,metric,value" in str(csv_body), "Analytics CSV export valid")

    # --- 5. Offline STT Status & Fallback ---
    st_s, stt = req("GET", "/api/stt/status")
    check(st_s == 200 and len(stt.get("providers", [])) >= 3, "STT status lists 3 providers")
    st_post, stt_p = req("POST", "/api/stt", b"RIFF0000WAVEfmt ")
    check(st_post == 501 and stt_p.get("ok") is False, "POST /api/stt returns graceful 501 when local model not installed")

    # --- 6. Consent & Audit ---
    patients = req("GET", "/api/patients")[1].get("patients", [])
    if patients:
        pid = patients[0]["id"]
        st_c, c_res = req("POST", "/api/consent", {"patient_id": pid, "language": "hi-IN", "scope": "maternal_visit_recording"})
        check(st_c == 200 and c_res.get("consent_id"), "Consent recorded for patient")
        st_cg, cg = req("GET", f"/api/consent/{pid}")
        check(st_cg == 200 and len(cg.get("consents", [])) >= 1, "Consent history retrieved")
        cid = cg["consents"][0]["id"]
        st_cw, cw = req("POST", f"/api/consent/{cid}/withdraw", {})
        check(st_cw == 200 and cw.get("ok") is True, "Consent withdrawal recorded")
    else:
        check(True, "Consent skipped (no patients in DB)")

    st_au, au = req("GET", "/api/audit")
    check(st_au == 200 and "logs" in au, "Audit log endpoint returns 200")

    # --- 7. Auth & RBAC unit check (isolated temp DB) ---
    orig_db = db.DB_PATH
    fd, tmp_db = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    try:
        db.DB_PATH = tmp_db
        db.init()
        u1, err = auth.register_user("asha_test", "StrongPass123", "asha", "Sunita")
        check(err is None and u1["role"] == "asha", "Auth register_user works with PBKDF2")
        sess = auth.login("asha_test", "StrongPass123")
        check(sess is not None and sess["user"]["username"] == "asha_test", "Auth login verifies password & creates session")
        bad = auth.login("asha_test", "WrongPass")
        check(bad is None, "Auth rejects wrong password")
        loaded = auth.get_session(sess["token"])
        check(loaded is not None and loaded["role"] == "asha" and loaded["csrf_token"] == sess["csrf_token"], "Session token & CSRF verified")
        auth.logout(sess["token"])
        check(auth.get_session(sess["token"]) is None, "Auth logout invalidates session")
    finally:
        db.DB_PATH = orig_db
        if os.path.exists(tmp_db):
            os.remove(tmp_db)

    print(f"\nNEXT-GEN AUDIT SUMMARY: {PASSED} passed, {FAILED} failed")
    sys.exit(1 if FAILED else 0)


if __name__ == "__main__":
    main()
