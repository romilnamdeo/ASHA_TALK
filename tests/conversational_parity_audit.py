"""Contract & Multi-Turn Conversational Parity Audit for ASHA Talk.

Verifies:
1. Multi-turn conversational dev & held-out datasets via backend /api/process.
2. Source-linked evidence tracking on extracted fields (no fabricated confidence %).
3. Online (backend visit_parser.py) vs Offline (frontend/parser.js) parity across key inputs.
"""
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "backend"))

import server as srv
import visit_parser as vp
import db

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


def run_dataset(path):
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    for case in data["cases"]:
        draft = None
        answering = None
        for idx, turn in enumerate(case["turns"], 1):
            st, res = srv.api_process({
                "text": turn["text"],
                "draft": draft,
                "answering": answering,
                "input_mode": "typed",
            })
            rec = res.get("record", {})
            prefix = f"{case['id']} turn {idx}"
            ok(st == 200, f"{prefix}: HTTP 200")
            if "expect_complete" in turn:
                ok(res.get("complete") == turn["expect_complete"], f"{prefix}: complete={turn['expect_complete']}")
            if "expect_next" in turn:
                ok((res.get("next_question") or {}).get("field") == turn["expect_next"], f"{prefix}: next={turn['expect_next']}")
            if "expect_symptoms" in turn:
                ok(sorted(rec.get("symptoms") or []) == sorted(turn["expect_symptoms"]), f"{prefix}: symptoms={rec.get('symptoms')}")
            if "expect_status" in turn:
                ok(rec.get("symptom_status") == turn["expect_status"], f"{prefix}: symptom_status={rec.get('symptom_status')}")
            if "expect_risk" in turn:
                ok((res.get("risk") or {}).get("level") == turn["expect_risk"], f"{prefix}: risk={turn['expect_risk']}")
            if "expect_name" in turn:
                ok(rec.get("name") == turn["expect_name"], f"{prefix}: name={rec.get('name')}")
            if "expect_month" in turn:
                ok(rec.get("pregnancy_month") == turn["expect_month"], f"{prefix}: month={rec.get('pregnancy_month')}")
            draft = rec
            answering = (res.get("next_question") or {}).get("field") if not res.get("complete") else None


def run_evidence_check():
    st, r1 = srv.api_process({"text": "Sunita saat mahine ki pregnant hai.", "input_mode": "voice"})
    _, r2 = srv.api_process({"text": "150 by 100.", "draft": r1["record"], "answering": "bp", "input_mode": "voice"})
    _, r3 = srv.api_process({"text": "Pairon mein sujan hai.", "draft": r2["record"], "answering": "symptoms", "input_mode": "typed"})
    ev = r3.get("record", {}).get("evidence", {})
    ok(bool(ev.get("name", {}).get("source_fragment")), "Evidence tracks name source_fragment")
    ok(ev.get("bp", {}).get("clarified") is True and ev.get("bp", {}).get("value") == "150/100", "Evidence tracks clarified BP")
    ok(ev.get("symptoms", {}).get("input_mode") == "typed", "Evidence tracks symptoms input_mode")
    ok("confidence" not in ev.get("bp", {}), "No fabricated confidence percentage in evidence")


def run_online_offline_parity():
    samples = [
        ("Sunita 7 mahine BP 150/100, pairon mein sujan hai", "reported"),
        ("Meena 5 mahine BP 120/80, sab theek hai", "none_confirmed"),
        ("Kamla 6 mahine BP 110/70", "not_asked"),
        ("Radha 4 mahine BP 120/80, not assessed", "unknown"),
        ("Poonam 5 mahine BP 120/80, pichli baar sir dard tha, aaj nahi hai", "not_asked"),
        ("Poonam 5 mahine BP 120/80, sir dard nahi hai", "not_asked"),
        ("Sunita 7 mahine BP 150/100, headache, swelling nahi hai", "reported"),
    ]
    js_path = os.path.join(ROOT, "frontend", "parser.js").replace("\\", "\\\\")
    node_script = (
        f"require('{js_path}');"
        "const P = global.AshaLocalParser;"
        f"const texts = {json.dumps([s[0] for s in samples])};"
        "console.log(JSON.stringify(texts.map(t => P.parse(t))));"
    )
    out = subprocess.check_output(["node", "-e", node_script], text=True)
    js_recs = json.loads(out)
    for (txt, exp_status), js_rec in zip(samples, js_recs):
        py_rec = vp.parse_visit(txt)
        ok(py_rec["symptom_status"] == js_rec["symptom_status"] == exp_status,
           f"Parity symptom_status ({exp_status}) for '{txt[:38]}'")
        ok(sorted(py_rec["symptoms"]) == sorted(js_rec["symptoms"]),
           f"Parity symptoms ({py_rec['symptoms']}) for '{txt[:38]}'")


def run_six_lang_spoken_normalization():
    # Dev cases (6 languages spoken BP & symptoms)
    dev_cases = [
        ("Sunita 7 months pregnant, BP 150 by 100, headache", 150, 100, ["headache"]),
        ("सुनीता 7 महीने, बीपी 150 बटा 100, सूजन है", 150, 100, ["swelling"]),
        ("Sunita saat mahine, BP dedh sau by sau, pairon mein sujan", 150, 100, ["swelling"]),
        ("सुनीता सात महिने, दीडशे बाय शंभर, पायावर सूज आणि डोकं दुखतंय", 150, 100, ["swelling", "headache"]),
        ("সুনীতা ৭ মাস, দেড়শ বাই একশো, পা ফুলেছে এবং মাথাব্যথা", 150, 100, ["swelling", "headache"]),
        ("સુનીતા ૭ મહિના, દોઢસો બાય સો, પગમાં સોજો અને માથું દુખે છે", 150, 100, ["swelling", "headache"]),
    ]
    # Held-out cases (unseen combinations)
    heldout_cases = [
        ("बीपी एक सौ पचास बटा सौ, सर दर्द", 150, 100, ["headache"]),
        ("BP 140 bata 90, chakkar aa rahe hain", 140, 90, ["dizziness"]),
        ("बीपी 150 भागिले 100, माथं दुखतंय", 150, 100, ["headache"]),
        ("বিপি ১৫০ বাই ১০০, মাথা ধরেছে", 150, 100, ["headache"]),
        ("બીપી ૧૫૦ બાય ૧૦૦, પગ પર સોજો", 150, 100, ["swelling"]),
        ("डेढ़ सौ बटा अस्सी, सिर दर्द", 150, 80, ["headache"]),
        ("150 बटे 100, सूजन है", 150, 100, ["swelling"]),
        ("150 बाई 100, बुखार है", 150, 100, ["fever"]),
        ("एक सौ पच्चीस बटा पचासी, सिर दर्द", 125, 85, ["headache"]),
        ("BP 150 100, swelling", 150, 100, ["swelling"]),
        ("150 और 100, बुखार", 150, 100, ["fever"]),
    ]
    js_path = os.path.join(ROOT, "frontend", "parser.js").replace("\\", "\\\\")
    all_cases = [("dev", c) for c in dev_cases] + [("heldout", c) for c in heldout_cases]
    node_script = (
        f"require('{js_path}');"
        "const P = global.AshaLocalParser;"
        f"const texts = {json.dumps([c[1][0] for c in all_cases])};"
        "console.log(JSON.stringify(texts.map(t => P.parse(t))));"
    )
    out = subprocess.check_output(["node", "-e", node_script], text=True)
    js_recs = json.loads(out)
    for (split, (txt, exp_sys, exp_dia, exp_syms)), js_rec in zip(all_cases, js_recs):
        py_rec = vp.parse_visit(txt)
        ok(py_rec.get("bp_systolic") == exp_sys and py_rec.get("bp_diastolic") == exp_dia,
           f"[{split}] Py BP {exp_sys}/{exp_dia} for '{txt[:35]}' -> {py_rec.get('bp_systolic')}/{py_rec.get('bp_diastolic')}")
        ok(js_rec.get("bp_systolic") == exp_sys and js_rec.get("bp_diastolic") == exp_dia,
           f"[{split}] JS BP {exp_sys}/{exp_dia} for '{txt[:35]}' -> {js_rec.get('bp_systolic')}/{js_rec.get('bp_diastolic')}")
        ok(all(s in py_rec.get("symptoms", []) for s in exp_syms),
           f"[{split}] Py symptoms {exp_syms} in {py_rec.get('symptoms')} for '{txt[:35]}'")
        ok(all(s in js_rec.get("symptoms", []) for s in exp_syms),
           f"[{split}] JS symptoms {exp_syms} in {js_rec.get('symptoms')} for '{txt[:35]}'")


def main():
    db.init()
    print("=== Conversational Dev Dataset ===")
    run_dataset(os.path.join(ROOT, "data", "conversational_dev.json"))
    print("\n=== Conversational Held-Out Dataset ===")
    run_dataset(os.path.join(ROOT, "data", "conversational_heldout.json"))
    print("\n=== Source-Linked Evidence ===")
    run_evidence_check()
    print("\n=== Online vs Offline Parity ===")
    run_online_offline_parity()
    print("\n=== 6-Language Spoken Normalization (Dev + Held-Out) ===")
    run_six_lang_spoken_normalization()
    print(f"\nCONVERSATIONAL PARITY AUDIT: {PASSED} passed, {FAILED} failed")
    sys.exit(1 if FAILED else 0)


if __name__ == "__main__":
    main()
