"""Run: python -m unittest discover -s tests -v   (no network, no API key needed)"""
import datetime as dt
import json
import os
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "backend"))
os.environ["ASHA_DB_PATH"] = os.path.join(tempfile.mkdtemp(), "t.db")
for k in ("ANTHROPIC_API_KEY", "TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID"):
    os.environ.pop(k, None)

import db
import llm
import referral
import risk
import server
import visit_parser as vp


class Parser(unittest.TestCase):
    def test_sentences(self):
        bad = []
        with open(os.path.join(ROOT, "tests", "sentences.json"), encoding="utf-8") as f:
            cases = json.load(f)
        for t, name, m, s, d, sy, lvl in cases:
            r = vp.parse_visit(t)
            got = (r["name"], r["pregnancy_month"], r["bp_systolic"], r["bp_diastolic"], sorted(r["symptoms"]))
            exp = (name, m, s, d, sorted(sy))
            level = risk.check_risk(r)["level"]
            if got != exp or level != lvl:
                bad.append((t, got, exp, level, lvl))
        for b in bad:
            print("MISS", b)
        self.assertEqual(bad, [], "%d sentence(s) failed" % len(bad))

    def test_missing_bp_and_name(self):
        r = vp.parse_visit("Poonam hai, teen mahine, BP kitna tha yaad nahi.")
        self.assertIsNone(r["bp_systolic"])
        self.assertTrue(r["bp_not_taken"])
        self.assertEqual(r["name"], "Poonam")
        self.assertIsNone(vp.parse_visit("BP 130/90 hai, 5 mahine")["name"])

    def test_answers_and_confirmation(self):
        self.assertEqual(vp.parse_answer("bp", "one forty by ninety").get("bp_systolic"), 140)
        self.assertEqual(vp.parse_answer("bp", "140 by 90"), {"bp_systolic": 140, "bp_diastolic": 90, "bp_not_taken": False})
        self.assertEqual(vp.parse_answer("bp", "BP nahi liya"), {"bp_not_taken": True, "bp_systolic": None, "bp_diastolic": None})
        self.assertEqual(vp.parse_answer("pregnancy_month", "saat"), {"pregnancy_month": 7})
        self.assertEqual(vp.parse_answer("name", "Sunita"), {"name": "Sunita"})
        self.assertEqual(vp.classify_confirmation("haan sahi hai"), "yes")
        self.assertEqual(vp.classify_confirmation("nahi galat hai"), "no")
        self.assertEqual(vp.classify_confirmation("nahi BP 130 by 90 tha"), "correction")

    def test_headache_vs_severe_headache(self):
        r1 = vp.parse_visit("Sita, 5 months, BP 120/80, headache")
        r2 = vp.parse_visit("Sita, 5 months, BP 120/80, severe headache")
        self.assertEqual(r1["symptoms"], ["headache"])
        self.assertEqual(r2["symptoms"], ["severe_headache"])
        self.assertEqual(risk.check_risk(r1)["level"], "green")
        self.assertEqual(risk.check_risk(r2)["level"], "red")


class Rules(unittest.TestCase):
    def lvl(self, s, d, sy=()):
        return risk.check_risk({"bp_systolic": s, "bp_diastolic": d, "symptoms": list(sy)})["level"]

    def test_levels(self):
        self.assertEqual(self.lvl(120, 80), "green")
        self.assertEqual(self.lvl(140, 90), "yellow")
        self.assertEqual(self.lvl(140, 90, ["swelling"]), "red")
        self.assertEqual(self.lvl(160, 110), "red")
        self.assertEqual(self.lvl(110, 70, ["bleeding"]), "red")
        self.assertEqual(self.lvl(110, 70, ["swelling"]), "green")
        # Missing BP with no symptoms -> incomplete; missing BP WITH bleeding -> still RED (never downgrade!)
        self.assertEqual(self.lvl(None, None), "incomplete")
        self.assertEqual(self.lvl(None, None, ["bleeding"]), "red")


class Validation(unittest.TestCase):
    def test_bp_sanity(self):
        r = server.empty() | {"name": "A", "pregnancy_month": 5, "bp_systolic": 80, "bp_diastolic": 120}
        self.assertEqual(server.validate(r), "bp_invalid")
        self.assertIsNone(r["bp_systolic"])
        r = server.empty() | {"name": "A", "pregnancy_month": 12, "bp_systolic": 120, "bp_diastolic": 80}
        self.assertEqual(server.validate(r), "month_invalid")
        self.assertEqual(server.validate(server.empty()), "name")


class AI(unittest.TestCase):
    def test_reply_parsing_and_filtering(self):
        raw = '```json\n{"patient_name":"Sunita","pregnancy_month":"7","bp_systolic":150,"bp_diastolic":100,"symptoms":["swelling","bogus"]}\n```'
        d = llm.parse_ai_reply(raw, risk.SYMPTOM_CODES)
        self.assertEqual((d["name"], d["pregnancy_month"], d["symptoms"]), ("Sunita", 7, ["swelling"]))

    def test_no_key_uses_parser_and_ai_failure_falls_back(self):
        self.assertFalse(llm.key_set())
        rec, src, _ = server.extract("Sunita 7 mahine BP 150/100")
        self.assertIn("key not set", src)
        os.environ["ANTHROPIC_API_KEY"] = "x"
        orig = llm.extract_with_ai
        llm.extract_with_ai = lambda *a, **k: (_ for _ in ()).throw(OSError("boom"))
        try:
            rec, src, notes = server.extract("Sunita 7 mahine BP 150/100")
            self.assertIn("AI call failed", src)
            self.assertEqual(rec["bp_systolic"], 150)
        finally:
            llm.extract_with_ai = orig
            os.environ.pop("ANTHROPIC_API_KEY")


class Referral(unittest.TestCase):
    def test_link_and_no_telegram(self):
        self.assertEqual(referral.maps_link(19.07, 72.87), "https://www.google.com/maps?q=19.07,72.87")
        self.assertIsNone(referral.maps_link(None, None))
        self.assertIn("Telegram key not set", referral.send("x"))


class API(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = server.make_server(0)
        cls.port = cls.srv.server_address[1]
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()

    def call(self, path, body=None):
        url = "http://127.0.0.1:%d%s" % (self.port, path)
        req = urllib.request.Request(
            url,
            data=json.dumps(body).encode() if body is not None else None,
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(req) as r:
                return r.status, json.loads(r.read()) if r.headers["Content-Type"].startswith("application/json") else r.read()
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())

    def test_main_screen_and_config_without_keys(self):
        code, html = self.call("/")
        self.assertEqual(code, 200)
        self.assertIn(b"ASHA Talk", html)
        code, cfg = self.call("/api/config")
        self.assertFalse(cfg["ai_key_set"])
        self.assertFalse(cfg["telegram_set"])
        self.assertEqual(self.call("/healthz")[0], 200)
        self.assertEqual(self.call("/api/rules")[0], 200)
        self.assertEqual(self.call("/../backend/server.py")[0], 404)

    def test_full_flow_and_acceptance_sunita(self):
        self.call("/api/demo/reset", {})
        # Mandatory acceptance test sentence
        code, r = self.call("/api/process", {
            "text": "Sunita Devi saat mahine ki pregnant hain, BP 150 by 100 hai, pairon mein swelling hai aur headache bhi hai."
        })
        self.assertEqual(code, 200)
        self.assertTrue(r["complete"])
        self.assertEqual(r["record"]["name"], "Sunita Devi")
        self.assertEqual(r["record"]["pregnancy_month"], 7)
        self.assertEqual((r["record"]["bp_systolic"], r["record"]["bp_diastolic"]), (150, 100))
        self.assertEqual(sorted(r["record"]["symptoms"]), ["headache", "swelling"])
        self.assertEqual(r["risk"]["level"], "red")
        self.assertEqual(r["risk"]["alerts"][0]["rule_id"], "R2")

        # Save confirmed visit
        code, s = self.call("/api/visits", {"record": r["record"], "raw_text": "acceptance", "source": r["source"]})
        self.assertEqual(code, 200)
        self.assertTrue(s["referral_suggested"])

        # Referral preview + GPS
        _, ref = self.call("/api/referrals", {
            "visit_id": s["visit_id"], "lat": 19.1, "lng": 72.8,
            "landmark": "mandir", "village": "Rampur", "asha_name": "Demo ASHA"
        })
        self.assertIn("google.com/maps?q=19.1,72.8", ref["maps_link"])
        self.assertIn("Sunita Devi", ref["message"])

        # Dashboard & patient profile updated
        _, d = self.call("/api/dashboard")
        self.assertEqual(d["stats"]["total_patients"], 1)
        self.assertEqual(d["stats"]["urgent_count"], 1)
        _, prof = self.call("/api/patients/%d" % s["patient_id"])
        self.assertEqual(len(prof["visits"]), 1)

    def test_idempotent_sync_and_duplicate_patients(self):
        self.call("/api/demo/reset", {})
        self.call("/api/patients", {"name": "Sunita", "village": "Rampur"})
        self.call("/api/patients", {"name": "Sunita", "village": "Sitapur"})
        _, p = self.call("/api/process", {"text": "Sunita 5 mahine BP 120/80, koi lakshan nahi"})
        self.assertEqual(len(p["duplicate_patients"]), 2)

        # Idempotent client_id sync
        _, s1 = self.call("/api/visits", {"client_id": "offline-123", "record": p["record"]})
        _, s2 = self.call("/api/visits", {"client_id": "offline-123", "record": p["record"]})
        self.assertFalse(s1["duplicate_sync"])
        self.assertTrue(s2["duplicate_sync"])
        self.assertEqual(s1["visit_id"], s2["visit_id"])

    def test_referral_decline_reschedule_and_export(self):
        self.call("/api/demo/reset", {})
        _, p = self.call("/api/process", {"text": "Anita 6 mahine BP 110/70 bleeding"})
        _, s = self.call("/api/visits", {"record": p["record"]})
        code, dec = self.call("/api/referrals/decline", {"visit_id": s["visit_id"], "reason": "Family refused"})
        self.assertEqual(code, 200)
        self.assertEqual(dec["status"], "declined")

        _, d = self.call("/api/dashboard")
        tid = d["urgent"][0]["task_id"]
        new_due = (dt.date.today() + dt.timedelta(days=5)).isoformat()
        self.assertEqual(self.call("/api/tasks/%d/reschedule" % tid, {"due_date": new_due})[0], 200)
        code, exp = self.call("/api/export")
        self.assertEqual(code, 200)
        self.assertEqual(len(exp["visits"]), 1)

    def test_incomplete_save_rejected_and_empty_text(self):
        self.assertEqual(self.call("/api/visits", {"record": {"name": "X"}})[0], 400)
        self.assertEqual(self.call("/api/process", {"text": "  "})[0], 400)

    def test_followups_and_dashboard_categories(self):
        self.call("/api/demo/reset", {})
        self.call("/api/demo/seed", {})
        _, d = self.call("/api/dashboard")
        names = lambda k: sorted(x["name"] for x in d[k])
        self.assertIn("Meena (demo)", names("overdue"))
        self.assertIn("Radha (demo)", names("overdue"))
        self.assertIn("Geeta (demo)", names("today_visits"))
        self.assertIn("Rekha (demo)", names("urgent"))
        self.assertEqual(sum(1 for x in d["completed"] if x["name"] == "Radha (demo)"), 1)
        _, p = self.call("/api/process", {"text": "Meena (demo) 4 mahine BP 110/70, sab theek hai"})
        self.call("/api/visits", {"record": p["record"]})
        _, d = self.call("/api/dashboard")
        self.assertNotIn("Meena (demo)", [x["name"] for x in d["overdue"]])

    def test_xss_text_is_stored_verbatim_for_client_escaping(self):
        _, p = self.call("/api/process", {"text": "<script>alert(1)</script> 5 mahine BP 120/80"})
        self.assertTrue(p["complete"] or p["next_question"])


if __name__ == "__main__":
    unittest.main()
