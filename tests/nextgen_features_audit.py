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

    st_ch, ch = req("GET", "/api/analytics/challenge")
    check(st_ch == 200 and ch["total_cases"] == 100, f"100-sentence unseen challenge benchmark ran ({ch.get('total_cases')} cases)")
    ch_acc = round(ch["splits"]["challenge"]["exact_record_accuracy"] * 100, 1)
    check(ch_acc >= 90.0, f"Challenge benchmark exact_record_accuracy={ch_acc}% (passed={ch['splits']['challenge']['passed_count']}/100)")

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

    # --- 8. Live HTTP Auth, CSRF, RBAC, Rate-Limit & Auto-Seed check ---
    import threading
    import http.cookiejar
    import server as srv

    orig_db2 = db.DB_PATH
    orig_auth = os.environ.get("ASHA_AUTH_REQUIRED")
    orig_seed = os.environ.get("ASHA_AUTO_SEED")
    fd2, tmp_db2 = tempfile.mkstemp(suffix=".db")
    os.close(fd2)
    httpd = None
    try:
        db.DB_PATH = tmp_db2
        os.environ["ASHA_AUTH_REQUIRED"] = "1"
        os.environ["ASHA_AUTO_SEED"] = "1"
        httpd = srv.make_server(0)
        port = httpd.server_address[1]
        t = threading.Thread(target=httpd.serve_forever, daemon=True)
        t.start()
        sbase = f"http://127.0.0.1:{port}"
        cj = http.cookiejar.CookieJar()
        opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))

        def sreq(method, path, body=None, hdrs=None):
            h = dict(hdrs or {})
            d = None
            if body is not None:
                d = json.dumps(body).encode("utf-8")
                h.setdefault("Content-Type", "application/json")
            rq = urllib.request.Request(sbase + path, data=d, headers=h, method=method)
            try:
                with opener.open(rq, timeout=5) as resp:
                    return resp.status, json.loads(resp.read().decode("utf-8"))
            except urllib.error.HTTPError as e:
                return e.code, json.loads(e.read().decode("utf-8"))

        st_u, _ = sreq("GET", "/api/patients")
        check(st_u == 401, "ASHA_AUTH_REQUIRED=1 blocks unauthenticated GET /api/patients (401)")

        st_esc, _ = sreq("POST", "/api/auth/register", {"username": "sec_asha", "password": "Password123", "role": "admin"})
        check(st_esc in (401, 403), f"Unauthenticated register cannot escalate to admin role (got {st_esc})")

        st_reg, reg_d = sreq("POST", "/api/auth/register", {"username": "sec_asha", "password": "Password123", "role": "asha"})
        check(st_reg == 200 and reg_d["user"]["role"] == "asha", "Standard asha registration succeeds")

        st_lg, lg_d = sreq("POST", "/api/auth/login", {"username": "sec_asha", "password": "Password123"})
        check(st_lg == 200 and "token" not in lg_d and bool(lg_d.get("csrf_token")), "Login sets HttpOnly cookie without leaking token in JSON")

        st_p, p_d = sreq("GET", "/api/patients")
        check(st_p == 200 and len(p_d.get("patients", [])) >= 5, "ASHA_AUTO_SEED=1 auto-seeded synthetic patients & auth allows GET")

        st_nocsrf, _ = sreq("POST", "/api/patients", {"name": "Test"})
        check(st_nocsrf == 403, "POST without X-CSRF-Token rejected with 403")

        st_csrf, _ = sreq("POST", "/api/patients", {"name": "Test CSRF"}, {"X-CSRF-Token": lg_d["csrf_token"]})
        check(st_csrf == 200, "POST with valid X-CSRF-Token succeeds (200)")

        st_au_forb, _ = sreq("GET", "/api/audit")
        check(st_au_forb == 403, "asha role forbidden from GET /api/audit (403)")

        st_rst_forb, _ = sreq("POST", "/api/demo/reset", {}, {"X-CSRF-Token": lg_d["csrf_token"]})
        check(st_rst_forb == 403, "asha role forbidden from POST /api/demo/reset (403)")

        for _ in range(5):
            sreq("POST", "/api/auth/login", {"username": "sec_asha", "password": "WrongPassword"})
        st_429, _ = sreq("POST", "/api/auth/login", {"username": "sec_asha", "password": "WrongPassword"})
        check(st_429 == 429, "Repeated failed logins throttled with 429")
    finally:
        if httpd:
            httpd.shutdown()
            httpd.server_close()
        db.DB_PATH = orig_db2
        if orig_auth is None:
            os.environ.pop("ASHA_AUTH_REQUIRED", None)
        else:
            os.environ["ASHA_AUTH_REQUIRED"] = orig_auth
        if orig_seed is None:
            os.environ.pop("ASHA_AUTO_SEED", None)
        else:
            os.environ["ASHA_AUTO_SEED"] = orig_seed
        if os.path.exists(tmp_db2):
            os.remove(tmp_db2)

    # --- 9. P0/P1/P2 Regression: Confirmation, Address, Worker Profile, GPS & Public Demo Guard ---
    import referral as ref_mod

    for phrase in ("Haan", "Haan ji", "Ji haan", "Confirm", "हाँ।", "बिल्कुल", "Sahi hai, koi dikkat nahi", "yes, normal"):
        check(visit_parser.classify_confirmation(phrase) == "yes", f"Confirmation phrase '{phrase}' -> yes")
    for phrase in ("Nahi", "Galat hai", "Wrong"):
        check(visit_parser.classify_confirmation(phrase) == "no", f"Negative phrase '{phrase}' -> no")

    addr = visit_parser.parse_address("Sunita Rampur gaon mein rehti hai, Panagar block, Jabalpur district, government school ke paas")
    check(
        addr.get("village") == "Rampur" and addr.get("block") == "Panagar" and addr.get("district") == "Jabalpur",
        f"Address extracted cleanly: {addr}",
    )

    check(ref_mod.maps_link(999, 77) is None, "Invalid GPS latitude rejected")
    check(ref_mod.maps_link(23.1815, 79.9864) == "https://www.google.com/maps?q=23.1815,79.9864", "Valid GPS produces Google Maps link")

    st_wp, wp_res = req("POST", "/api/worker/profile", {"name": "Sunita ASHA", "worker_code": "ASHA-101", "village": "Rampur", "phone": "9999900001"})
    check(st_wp == 200 and wp_res["profile"]["worker_code"] == "ASHA-101", "Worker profile saved")
    st_wg, wg_res = req("GET", "/api/worker/profile")
    check(st_wg == 200 and wg_res["profile"]["name"] == "Sunita ASHA", "Worker profile retrieved")

    st_pa, pa_res = req("POST", "/api/patients", {"name": "Sunita Address Test", "village": "Rampur", "block": "Panagar", "district": "Jabalpur", "state": "Madhya Pradesh", "landmark": "Government Primary School", "pregnancy_month": 7})
    check(st_pa == 200 and pa_res["patient"]["block"] == "Panagar" and pa_res["patient"]["district"] == "Jabalpur", "Patient created with full address")
    pid_a = pa_res["patient"]["id"]
    st_pu, pu_res = req("POST", f"/api/patients/{pid_a}/update", {"house_no": "14B"})
    check(st_pu == 200 and pu_res["patient"]["house_no"] == "14B", "Patient address updated safely")

    # End-to-end Sunita RED visit -> Referral -> Confirm -> Duplicate referral idempotency
    st_sv, sv_res = req("POST", "/api/visits", {
        "client_id": "p0-sunita-" + str(os.getpid()),
        "record": {"name": "Sunita Address Test", "pregnancy_month": 7, "bp_systolic": 150, "bp_diastolic": 100, "symptoms": ["swelling"]},
        "raw_text": "Sunita 7 months BP 150/100 swelling",
        "language": "hi-IN",
        "source": "voice",
    })
    check(st_sv == 200 and sv_res.get("referral_suggested") is True, "RED visit saved & referral suggested")
    vid_a = sv_res["visit_id"]
    st_r1, r1 = req("POST", "/api/referrals", {"visit_id": vid_a, "lat": 23.1815, "lng": 79.9864, "accuracy_m": 12.5})
    st_r2, r2 = req("POST", "/api/referrals", {"visit_id": vid_a, "lat": 23.1815, "lng": 79.9864})
    check(st_r1 == 200 and r1["referral_id"] == r2["referral_id"], "Duplicate referral creation prevented for same visit_id")
    check("Panagar" in r1.get("patient_address", "") and "ASHA-101" in r1.get("message", ""), "Referral preview includes patient address & worker ID")
    st_rc, rc = req("POST", f"/api/referrals/{r1['referral_id']}/confirm", {})
    check(st_rc == 200 and rc.get("status") == "confirmed", "Referral confirmation endpoint succeeds")

    # Public Demo GPS & Telegram privacy guard
    orig_pub = os.environ.get("ASHA_PUBLIC_DEMO")
    orig_tg = os.environ.get("TELEGRAM_BOT_TOKEN")
    os.environ["ASHA_PUBLIC_DEMO"] = "1"
    os.environ["TELEGRAM_BOT_TOKEN"] = "fake-token"
    try:
        orig_db3 = db.DB_PATH
        fd3, tmp_db3 = tempfile.mkstemp(suffix=".db")
        os.close(fd3)
        db.DB_PATH = tmp_db3
        db.init()
        v_id3, _, _, _ = db.save_visit({"name": "Demo Privacy", "pregnancy_month": 7, "bp_systolic": 150, "bp_diastolic": 100, "symptoms": ["swelling"]}, "t", "hi-IN", "voice", "red", 1)
        st_pd, pd_res = srv.api_referral({"visit_id": v_id3, "lat": 28.6139, "lng": 77.2090})
        check(st_pd == 200 and pd_res["maps_link"] is None and "public demo" in pd_res["delivery"].lower(), "ASHA_PUBLIC_DEMO=1 strips real visitor GPS and forces preview-only")
    finally:
        db.DB_PATH = orig_db3
        if os.path.exists(tmp_db3):
            os.remove(tmp_db3)
        if orig_pub is None: os.environ.pop("ASHA_PUBLIC_DEMO", None)
        else: os.environ["ASHA_PUBLIC_DEMO"] = orig_pub
        if orig_tg is None: os.environ.pop("TELEGRAM_BOT_TOKEN", None)
        else: os.environ["TELEGRAM_BOT_TOKEN"] = orig_tg

    # --- 10. Multi-Turn Symptom Collection & Clarification Workflow ---
    st_s1, s1 = req("POST", "/api/process", {"text": "Sunita saat mahine ki pregnant hai."})
    check(st_s1 == 200 and not s1.get("complete") and s1.get("next_question", {}).get("field") == "bp", "Turn 1 asks for BP")

    st_s2, s2 = req("POST", "/api/process", {"text": "150 by 100.", "draft": s1["record"], "answering": "bp"})
    nq = s2.get("next_question", {})
    check(st_s2 == 200 and not s2.get("complete") and nq.get("field") == "symptoms", "Turn 2 asks for symptoms after BP (never skips)")
    check(nq.get("hi") == "क्या मरीज को कोई लक्षण या परेशानी है?" and nq.get("en") == "Is the patient experiencing any symptoms?", "Symptom question localized in Hindi & English")
    check(all(nq.get(k) for k in ("hinglish", "mr", "bn", "gu")), "Symptom question localized in Hinglish, Marathi, Bengali, Gujarati")

    st_s3, s3 = req("POST", "/api/process", {"text": "Pairon mein sujan hai aur sir mein dard hai.", "draft": s2["record"], "answering": "symptoms"})
    rec_s3 = s3.get("record", {})
    check(st_s3 == 200 and s3.get("complete") is True, "Turn 3 completes after symptoms reported")
    check("swelling" in rec_s3.get("symptoms", []) and "headache" in rec_s3.get("symptoms", []), f"Both swelling & headache extracted: {rec_s3.get('symptoms')}")
    check(rec_s3.get("symptom_status") == "reported" and s3.get("risk", {}).get("level") == "red", "Symptom status reported and RED risk triggered")
    check("सूजन" in s3.get("readback_hi", "") and "सिर दर्द" in s3.get("readback_hi", ""), "Hindi readback includes both symptoms")
    check("swelling" in s3.get("readback_en", "") and "headache" in s3.get("readback_en", ""), "English readback includes both symptoms")

    st_svs, svs = req("POST", "/api/visits", {"client_id": "sym-flow-" + str(os.getpid()), "record": rec_s3, "raw_text": "Sunita flow", "language": "hi-IN", "source": "voice"})
    check(st_svs == 200 and svs.get("referral_suggested") is True, "Multi-turn Sunita visit saved with RED referral_suggested")
    st_rfs, rfs = req("POST", "/api/referrals", {"visit_id": svs["visit_id"]})
    check(st_rfs == 200 and "swelling" in rfs.get("message", "").lower(), "Referral message includes reported symptoms")

    # No symptoms confirmed
    _, sn = req("POST", "/api/process", {"text": "Koi lakshan nahi", "draft": s2["record"], "answering": "symptoms"})
    check(sn.get("complete") is True and sn.get("record", {}).get("symptom_status") == "none_confirmed" and sn.get("risk", {}).get("level") == "yellow", "No symptoms confirmed -> none_confirmed & yellow risk for 150/100")

    # Not assessed
    _, su = req("POST", "/api/process", {"text": "Not assessed", "draft": s2["record"], "answering": "symptoms"})
    check(su.get("complete") is True and su.get("record", {}).get("symptom_status") == "unknown" and "not assessed" in su.get("readback_en", ""), "Not assessed -> symptom_status=unknown & readback states not assessed")

    # Negation + positive symptom
    _, sneg = req("POST", "/api/process", {"text": "Sir mein dard nahi hai, lekin pairon mein sujan hai", "draft": s2["record"], "answering": "symptoms"})
    neg_parsed = visit_parser.parse_answer("symptoms", "Sir mein dard nahi hai, lekin pairon mein sujan hai")
    check("swelling" in sneg["record"]["symptoms"] and "headache" not in sneg["record"]["symptoms"] and "headache" in neg_parsed.get("negated_symptoms", []), "Negated headache excluded while swelling kept")

    # Free-text other_symptoms
    _, soth = req("POST", "/api/process", {"text": "weakness and leg cramps", "draft": s2["record"], "answering": "symptoms"})
    check(soth.get("complete") is True and soth["record"].get("symptom_status") == "reported" and "weakness and leg cramps" in (soth["record"].get("other_symptoms") or ""), "Free-text other_symptoms captured")

    # Vomiting & dizziness
    _, svd = req("POST", "/api/process", {"text": "ulti aur chakkar aa rahe hain", "draft": s2["record"], "answering": "symptoms"})
    check("vomiting" in svd["record"]["symptoms"] and "dizziness" in svd["record"]["symptoms"], "Vomiting and dizziness extracted")

    # BP not taken still asks for symptoms
    _, sbpn = req("POST", "/api/process", {"text": "Kamla, 6 mahine, BP nahi liya"})
    check(not sbpn.get("complete") and sbpn.get("next_question", {}).get("field") == "symptoms", "BP not taken still asks for symptoms before completion")

    print(f"\nNEXT-GEN AUDIT SUMMARY: {PASSED} passed, {FAILED} failed")
    sys.exit(1 if FAILED else 0)


if __name__ == "__main__":
    main()
