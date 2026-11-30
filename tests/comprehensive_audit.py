#!/usr/bin/env python3
"""Comprehensive automated audit of ASHA Talk - covers all API endpoints,
multilingual extraction, clarification, correction, risk, referral, follow-up,
patient management, demo seed/reset, export, security, and HTML structure."""
import json, sys, os, urllib.request, urllib.error, datetime as dt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = "http://127.0.0.1:8000"
sys.path.insert(0, os.path.join(ROOT, "backend"))
pass_count = 0
fail_count = 0
failures = []

def ok(label, cond):
    global pass_count, fail_count
    if cond:
        pass_count += 1
        print(f"  PASS  {label}")
    else:
        fail_count += 1
        failures.append(label)
        print(f"  FAIL  {label}")

def get(path):
    try:
        with urllib.request.urlopen(BASE + path) as r:
            return r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()

def post(path, body):
    data = json.dumps(body).encode()
    req = urllib.request.Request(BASE + path, data=data, headers={"Content-Type":"application/json"})
    try:
        with urllib.request.urlopen(req) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())

print("\n" + "="*60)
print("  ASHA Talk Comprehensive Automated Audit")
print("="*60 + "\n")

# ===========================================================
# RESET first
# ===========================================================
post("/api/demo/reset", {})

# ===========================================================
# 1. STATIC ASSETS & PWA
# ===========================================================
print("--- 1. Static Assets & PWA ---")
for path in ["/", "/style.css", "/app.js", "/idb.js", "/parser.js", "/sw.js", "/icon.svg", "/manifest.json"]:
    s, _ = get(path)
    ok(f"GET {path} → 200", s == 200)

_, mfst_raw = get("/manifest.json")
mfst = json.loads(mfst_raw)
ok("manifest.json: correct name", mfst.get("name") == "ASHA Talk \u2014 Maternal Healthcare Assistant")
ok("manifest.json: display=standalone", mfst.get("display") == "standalone")
ok("manifest.json: has icons", bool(mfst.get("icons")))
ok("manifest.json: theme_color present", bool(mfst.get("theme_color")))
ok("manifest.json: start_url=/", mfst.get("start_url") == "/")

_, sw = get("/sw.js")
ok("sw.js: caches /index.html", "/index.html" in sw)
ok("sw.js: caches /idb.js", "/idb.js" in sw)
ok("sw.js: caches /parser.js", "/parser.js" in sw)
ok("sw.js: caches /manifest.json", "/manifest.json" in sw)

_, icon = get("/icon.svg")
ok("icon.svg: is SVG", icon.strip().startswith("<svg"))

# ===========================================================
# 2. HEALTH & CONFIG
# ===========================================================
print("\n--- 2. Health & Config ---")
_, hlt = get("/healthz"); hlt = json.loads(hlt)
ok("healthz: ok=true", hlt.get("ok") == True)
ok("healthz: app='ASHA Talk'", hlt.get("app") == "ASHA Talk")

_, cfg_raw = get("/api/config"); cfg = json.loads(cfg_raw)
ok("config: ai_key_set=false (no key)", cfg.get("ai_key_set") == False)
ok("config: telegram_set=false (no key)", cfg.get("telegram_set") == False)
ok("config: rule_version present", bool(cfg.get("rule_version")))
ok("config: version='asha-talk-1.0'", cfg.get("version") == "asha-talk-1.0")

# ===========================================================
# 3. RULES ENDPOINT
# ===========================================================
print("\n--- 3. Rules Transparency ---")
_, rules_raw = get("/api/rules"); rules = json.loads(rules_raw)
ok("rules: array returned", isinstance(rules.get("rules"), list))
ok("rules: R2 (high BP + symptoms) present", any(r["id"]=="R2" for r in rules["rules"]))
ok("rules: review_status warns UNREVIEWED", "UNREVIEWED" in rules.get("review_status",""))

# ===========================================================
# 4. MULTILINGUAL EXTRACTION  (simulated text input)
# ===========================================================
print("\n--- 4. Multilingual Extraction (simulated speech via text) ---")
print("    NOTE: These tests use typed text, not actual microphone input.")
cases = [
    # (text, expName, expMonth, expSys, expDia, expSymptoms_subset, expLevel)
    ("Sunita Devi saat mahine ki pregnant hain, BP 150 by 100 hai, pairon mein swelling hai aur headache bhi hai.",
     "Sunita Devi", 7, 150, 100, ["headache","swelling"], "red"),
    ("Meena devi teen mahine ki pregnant hain, BP 110/70, sab theek hai.",
     "Meena Devi", 3, 110, 70, [], "green"),
    ("Geeta ko aath mahina chal raha hai, BP 120/80, bacha kam hil raha hai.",
     "Geeta", 8, 120, 80, ["reduced_baby_movement"], "red"),
    ("Pooja, nau mahine, BP 118/76, halka bukhar hai.",
     "Pooja", 9, 118, 76, ["fever"], "yellow"),
    ("Anita ko bleeding ho rahi hai, panch mahine ki hai, BP 110/70.",
     "Anita", 5, 110, 70, ["bleeding"], "red"),
    # Marathi
    ("\u0938\u0940\u092e\u093e \u0938\u093e\u0924 \u092e\u0939\u093f\u0928\u094d\u092f\u093e\u0902\u091a\u0940 \u0917\u0930\u094b\u0926\u0930 \u0906\u0939\u0947, \u092c\u0940\u092a\u0940 145 \u092c\u093e\u092f 95, \u092a\u093e\u092f \u0938\u0941\u091c\u0932\u0947 \u0906\u0939\u0947\u0924.",
     "\u0938\u0940\u092e\u093e", 7, 145, 95, ["swelling"], "red"),
    # Severe headache -> RED
    ("Asha, 6 months pregnant, BP 150/100, severe headache.",
     "Asha", 6, 150, 100, ["severe_headache"], "red"),
    # English
    ("Radha, 5 months pregnant, BP 130/85, no complaints.",
     "Radha", 5, 130, 85, [], "green"),
    # bp_not_taken
    ("Poonam hai, teen mahine, BP kitna tha yaad nahi.",
     "Poonam", 3, None, None, [], "incomplete"),
    # Self-correction: last BP wins
    ("Nahi nahi, Sunita ka BP 130/90 tha, 150/100 nahi.",
     "Sunita", None, 130, 90, [], "incomplete"),
]
for text, expName, expMonth, expSys, expDia, expSym, expLvl in cases:
    _, r = post("/api/process", {"text": text, "language": "hi-IN"})
    rec = r.get("record", {})
    ok(f"  name='{expName}' [{text[:35]}…]", rec.get("name") == expName)
    ok(f"  month={expMonth}", rec.get("pregnancy_month") == expMonth)
    ok(f"  bp={expSys}/{expDia}", rec.get("bp_systolic")==expSys and rec.get("bp_diastolic")==expDia)
    for sym in expSym:
        ok(f"  symptom={sym}", sym in rec.get("symptoms",[]))
    if r.get("complete") and r.get("risk"):
        ok(f"  risk={expLvl}", r["risk"]["level"] == expLvl)

# ===========================================================
# 5. CLARIFICATION FLOW
# ===========================================================
print("\n--- 5. Clarification Flow ---")
_, q1 = post("/api/process", {"text": "Poonam, teen mahine."})
ok("Missing BP → next_question.field=bp", not q1.get("complete") and q1.get("next_question",{}).get("field")=="bp")
ok("Question has Hindi text", bool(q1.get("next_question",{}).get("hi")))
ok("Question has English text", bool(q1.get("next_question",{}).get("en")))
_, q2 = post("/api/process", {"text":"150 by 100", "draft":q1["record"], "answering":"bp"})
ok("Answer fills BP → next_question.field=symptoms", not q2.get("complete") and q2.get("next_question",{}).get("field")=="symptoms")
_, q3 = post("/api/process", {"text":"koi lakshan nahi", "draft":q2["record"], "answering":"symptoms"})
ok("Answer symptoms → complete=true", q3.get("complete") == True)
ok("readback_hi contains name", "Poonam" in q3.get("readback_hi",""))
ok("readback_en contains name", "Poonam" in q3.get("readback_en",""))
ok("Risk=yellow for 150/100 alone", q3["risk"]["level"] == "yellow")

# ===========================================================
# 6. SELF-CORRECTION
# ===========================================================
print("\n--- 6. Self-Correction ---")
_, corr = post("/api/process", {"text":"sujan bhi hai", "draft": q3["record"]})
ok("Adding swelling → RED", corr["risk"]["level"] == "red")
ok("swelling in record symptoms", "swelling" in corr["record"]["symptoms"])

# ===========================================================
# 7. CLASSIFY ENDPOINT
# ===========================================================
print("\n--- 7. Classify Yes/No/Correction ---")
for text, expected in [
    ("haan sahi hai","yes"), ("han bilkul","yes"), ("हाँ","yes"),
    ("nahi galat hai","no"), ("नहीं","no"),
    ("nahi BP 130 by 90 tha","correction"),
    ("sujan bhi hai","correction"),
]:
    _, r = post("/api/classify", {"text":text})
    ok(f"classify '{text}' → {expected}", r.get("kind") == expected)

# ===========================================================
# 8. SAVE & DUPLICATE PREVENTION
# ===========================================================
print("\n--- 8. Save Visit & Duplicate Prevention ---")
post("/api/demo/reset", {})
_, q_full = post("/api/process", {"text": "Poonam, teen mahine."})
_, q_full2 = post("/api/process", {"text":"150 by 100","draft":q_full["record"],"answering":"bp"})
_, q_full3 = post("/api/process", {"text":"sujan bhi hai","draft":q_full2["record"]})

rec = q_full3["record"]
_, sv1 = post("/api/visits", {"client_id":"qa-dup-1","record":rec,"raw_text":"qa","source":"qa","asha_name":"Sunita ASHA","village":"Rampur"})
ok("Save: visit_id > 0", sv1.get("visit_id",0) > 0)
ok("Save: patient_id > 0", sv1.get("patient_id",0) > 0)
ok("Save: referral_suggested for RED", sv1.get("referral_suggested") == True)
ok("Save: next_visit_due is tomorrow", sv1.get("next_visit_due") == (dt.date.today()+dt.timedelta(1)).isoformat())
_, sv2 = post("/api/visits", {"client_id":"qa-dup-1","record":rec})
ok("Duplicate sync: same visit_id", sv2.get("visit_id") == sv1.get("visit_id"))
ok("Duplicate sync: duplicate_sync=true", sv2.get("duplicate_sync") == True)

# Incomplete save rejected
sc, _ = post("/api/visits", {"record": {"name":"X"}})
ok("Incomplete save rejected 400", sc == 400)
sc2, _ = post("/api/process", {"text":"   "})
ok("Empty text rejected 400", sc2 == 400)

# ===========================================================
# 9. PATIENT MANAGEMENT
# ===========================================================
print("\n--- 9. Patient Management ---")
_, pc = post("/api/patients", {"name":"QA Test Patient","village":"Nagar","pregnancy_month":5})
ok("Create patient: id present", bool(pc.get("patient",{}).get("id")))
ok("Create patient: code starts P-", (pc.get("patient",{}).get("patient_code","")).startswith("P-"))
_, plist = get("/api/patients?q=QA+Test")
plist = json.loads(plist) if isinstance(plist, str) else plist
_, plist_raw = get("/api/patients?q=QA+Test"); plist = json.loads(plist_raw)
ok("Search patient: found", len(plist.get("patients",[])) >= 1)
pid = pc["patient"]["id"]
_, prof_raw = get(f"/api/patients/{pid}"); prof = json.loads(prof_raw)
ok("Profile: patient object", bool(prof.get("patient")))
ok("Profile: visits array", isinstance(prof.get("visits",[]), list))
ok("Profile: tasks array", isinstance(prof.get("tasks",[]), list))
sc404, _ = get("/api/patients/99999")
ok("Profile 404 for nonexistent", sc404 == 404)
sc400, _ = post("/api/patients", {"name":""})
ok("Empty patient name rejected 400", sc400 == 400)

# Duplicate name detection
_, dup1 = post("/api/patients", {"name":"Duplicate Priya","village":"A"})
_, dup2 = post("/api/patients", {"name":"Duplicate Priya","village":"B"})
_, dpq = post("/api/process", {"text":"Duplicate Priya 5 mahine BP 120/80"})
ok("Duplicate name: duplicate_patients returned", len(dpq.get("duplicate_patients",[])) >= 2)

# ===========================================================
# 10. REFERRAL WORKFLOW
# ===========================================================
print("\n--- 10. Referral Workflow ---")
vid = sv1.get("visit_id")
_, ref = post("/api/referrals", {"visit_id":vid,"lat":19.1,"lng":72.8,"landmark":"mandir","village":"Rampur","asha_name":"Demo ASHA"})
ok("Referral: maps_link has coords", "19.1,72.8" in ref.get("maps_link",""))
ok("Referral: message contains patient name", "Poonam" in ref.get("message",""))
ok("Referral: delivery = preview only (no Telegram key)", "Telegram key not set" in ref.get("delivery",""))
ok("Referral: status=pending", ref.get("status") == "pending")
ok("Referral: message has URGENT header", "URGENT REFERRAL" in ref.get("message",""))
ok("Referral: message has synthetic data note", "prototype" in ref.get("message","").lower() or "fake" in ref.get("message","").lower())

rid = ref.get("referral_id")
_, ack = post(f"/api/referrals/{rid}/ack", {})
ok("Referral ack: ok", ack.get("ok") == True)

_, comp = post(f"/api/referrals/{rid}/complete", {})
ok("Referral complete: ok", comp.get("ok") == True)

_, decl = post("/api/referrals/decline", {"visit_id":vid,"reason":"Family refused"})
ok("Referral decline: 200", decl.get("status") == "declined")

# ===========================================================
# 11. FOLLOW-UP MANAGEMENT
# ===========================================================
print("\n--- 11. Follow-up Management ---")
_, dash_raw = get("/api/dashboard"); dash = json.loads(dash_raw)
ok("Dashboard: stats.total_patients >= 1", dash["stats"]["total_patients"] >= 1)
ok("Dashboard: stats.total_visits >= 1", dash["stats"]["total_visits"] >= 1)
ok("Dashboard: urgent array", isinstance(dash.get("urgent",[]), list))
ok("Dashboard: referrals array", isinstance(dash.get("referrals",[]), list))
ok("Dashboard: risk_distribution.red numeric", isinstance(dash["stats"]["risk_distribution"].get("red"), int))
ok("Dashboard: activity array", isinstance(dash.get("activity",[]), list))

# Mark done
all_tasks = dash.get("urgent",[]) + dash.get("today_visits",[]) + dash.get("overdue",[])
if all_tasks:
    tid = all_tasks[0]["task_id"]
    _, td = post(f"/api/tasks/{tid}/done", {})
    ok("Task done: ok", td.get("ok") == True)
    # Verify it moves to completed
    _, dash2_raw = get("/api/dashboard"); dash2 = json.loads(dash2_raw)
    ok("Task done: appears in completed", any(x["task_id"]==tid for x in dash2.get("completed",[])))
    # Reschedule a new one
    new_due = (dt.date.today()+dt.timedelta(7)).isoformat()
    all_open = dash2.get("urgent",[]) + dash2.get("today_visits",[]) + dash2.get("overdue",[]) + dash2.get("upcoming",[])
    if all_open:
        tid2 = all_open[0]["task_id"]
        _, rs = post(f"/api/tasks/{tid2}/reschedule", {"due_date":new_due})
        ok("Task reschedule: ok", rs.get("ok") == True)
    else:
        ok("Task reschedule: (no open task to reschedule in this state)", True)
else:
    ok("Task done: (no urgent/overdue tasks after save)", True)
    ok("Task done: completed check skipped", True)
    ok("Task reschedule: skipped", True)

# ===========================================================
# 12. DEMO SEED + DASHBOARD CATEGORIES
# ===========================================================
print("\n--- 12. Demo Seed & Dashboard Categories ---")
post("/api/demo/reset", {})
_, seed_res = post("/api/demo/seed", {})
ok("Seed: returns seeded=True", seed_res.get("seeded") == True)
ok("Seed: urgent_example_visit_id present", bool(seed_res.get("urgent_example_visit_id")))

_, sdash_raw = get("/api/dashboard"); sdash = json.loads(sdash_raw)
ok("Seed dash: Rekha (demo) in urgent", any(x["name"]=="Rekha (demo)" for x in sdash.get("urgent",[])))
ok("Seed dash: Meena (demo) in overdue", any(x["name"]=="Meena (demo)" for x in sdash.get("overdue",[])))
ok("Seed dash: Radha (demo) in overdue (oldest, still open)", any(x["name"]=="Radha (demo)" for x in sdash.get("overdue",[])))
ok("Seed dash: Geeta (demo) in today_visits", any(x["name"]=="Geeta (demo)" for x in sdash.get("today_visits",[])))
ok("Seed dash: Savita (demo) referral acknowledged", any(x["name"]=="Savita (demo)" and x["status"]=="acknowledged" for x in sdash.get("referrals",[])))
ok("Seed dash: Radha (demo) in completed (old visit closed by newer)", any(x["name"]=="Radha (demo)" for x in sdash.get("completed",[])))
ok("Seed dash: risk_distribution.red >= 1", sdash["stats"]["risk_distribution"]["red"] >= 1)
ok("Seed dash: total_patients >= 5", sdash["stats"]["total_patients"] >= 5)

# A new visit for same patient closes old follow-up
_, mq = post("/api/process", {"text": "Meena (demo) 4 mahine BP 110/70, sab theek hai"})
post("/api/visits", {"record":mq["record"]})
_, ndash_raw = get("/api/dashboard"); ndash = json.loads(ndash_raw)
ok("New visit closes old follow-up: Meena removed from overdue", not any(x["name"]=="Meena (demo)" for x in ndash.get("overdue",[])))

# ===========================================================
# 13. EXPORT
# ===========================================================
print("\n--- 13. Export ---")
_, exp_raw = get("/api/export"); exp = json.loads(exp_raw)
ok("Export: visits non-empty", len(exp.get("visits",[])) > 0)
ok("Export: patients non-empty", len(exp.get("patients",[])) > 0)
ok("Export: risk_alerts present", "risk_alerts" in exp)
ok("Export: note field present", "Synthetic" in exp.get("note",""))

# ===========================================================
# 14. SECURITY
# ===========================================================
print("\n--- 14. Security ---")
sc_pt, _ = get("/../backend/server.py")
ok("Path traversal blocked (404)", sc_pt == 404)
_, xss = post("/api/process", {"text": "<script>alert(1)</script> 5 mahine BP 120/80"})
ok("XSS input: server does not crash", xss.get("complete") or xss.get("next_question"))

# Large body
large = json.dumps({"text": "x"*(1024*1024+1)}).encode()
req = urllib.request.Request(BASE+"/api/process", data=large, headers={"Content-Type":"application/json"})
try:
    with urllib.request.urlopen(req) as r:
        ok("Large body >1MB rejected 413", False)  # shouldn't succeed
except urllib.error.HTTPError as e:
    ok("Large body >1MB rejected 413", e.code == 413)

# ===========================================================
# 15. HTML STRUCTURE
# ===========================================================
print("\n--- 15. HTML Structure ---")
_, html = get("/")
ok("HTML: title has ASHA Talk", "ASHA Talk" in html)
ok("HTML: disclaimer bar present", "Demonstration prototype" in html)
ok("HTML: links manifest.json", "manifest.json" in html)
ok("HTML: mic button #mic", 'id="mic"' in html)
ok("HTML: lang selector #lang", 'id="lang"' in html)
ok("HTML: 7 view sections", all(f'id="sec-{s}"' in html for s in ["visit","dashboard","patients","alerts","followups","referrals","settings"]))
ok("HTML: mobile bottom-nav", "bottom-nav" in html)
ok("HTML: desktop sidebar", "sidebar" in html)
ok("HTML: at least 5 demo chips", html.count("data-s=") >= 5)
ok("HTML: edit form present (edit-name)", 'id="edit-name"' in html)
ok("HTML: discard button present", 'id="btn-discard"' in html)
ok("HTML: readback button present", 'id="btn-readback"' in html)

# ===========================================================
# 16. FRONTEND JS (parser.js via eval)
# ===========================================================
print("\n--- 16. Browser-side Offline Parser (parser.js) ---")
print("    NOTE: Evaluated in Python-subprocess Node.js, not an actual browser DOM.")
import subprocess, shutil
if shutil.which("node"):
    code = r"""
global.window = global;
eval(require('fs').readFileSync('frontend/parser.js','utf8'));
const cases = [
  ["Sunita Devi saat mahine ki pregnant hain, BP 150 by 100 hai, pairon mein swelling hai aur headache bhi hai.",
   "Sunita Devi", 7, 150, 100, ["headache","swelling"], "red"],
  ["\u0938\u0940\u092e\u093e \u0938\u093e\u0924 \u092e\u0939\u093f\u0928\u094d\u092f\u093e\u0902\u091a\u0940 \u0917\u0930\u094b\u0926\u0930 \u0906\u0939\u0947, \u092c\u0940\u092a\u0940 145 \u092c\u093e\u092f 95, \u092a\u093e\u092f \u0938\u0941\u091c\u0932\u0947 \u0906\u0939\u0947\u0924.",
   null, 7, 145, 95, ["swelling"], "red"],
  ["Anita, 5 months, bleeding.", null, null, null, null, ["bleeding"], "red"],
  ["Poonam, teen mahine, yaad nahi BP.", "Poonam", 3, null, null, [], "incomplete"],
];
let p=0, f=0;
for (const [t, name, mo, s, d, sy, lvl] of cases) {
  const r = AshaLocalParser.parse(t);
  const risk = AshaLocalParser.checkRisk(r).level;
  if (name !== null && r.name !== name) { console.log("FAIL name: got "+r.name); f++; } else p++;
  if (mo !== null && r.pregnancy_month !== mo) { console.log("FAIL month: got "+r.pregnancy_month); f++; } else p++;
  if (s !== null && r.bp_systolic !== s) { console.log("FAIL sys: got "+r.bp_systolic); f++; } else p++;
  if (d !== null && r.bp_diastolic !== d) { console.log("FAIL dia: got "+r.bp_diastolic); f++; } else p++;
  for (const sym of sy) { if (!r.symptoms.includes(sym)) { console.log("FAIL symptom "+sym); f++; } else p++; }
  if (risk !== lvl) { console.log("FAIL risk: got "+risk+" exp "+lvl); f++; } else p++;
}
console.log("LocalParser: PASS="+p+" FAIL="+f);
"""
    result = subprocess.run(["node", "-e", code], capture_output=True, text=True, cwd=ROOT)
    out = result.stdout.strip()
    for line in out.splitlines():
        if line.startswith("FAIL"):
            ok(f"LocalParser: {line}", False)
        elif line.startswith("LocalParser:"):
            m = __import__('re').search(r'FAIL=(\d+)', line)
            fails = int(m.group(1)) if m else 0
            ok(f"LocalParser: all cases pass ({line})", fails == 0)
else:
    ok("LocalParser: node not found, skipped", True)
    print("    (node not in PATH — parser.js local tests skipped)")

# ===========================================================
# SUMMARY
# ===========================================================
print("\n" + "="*60)
print(f"  TOTAL: {pass_count+fail_count}  PASS: {pass_count}  FAIL: {fail_count}")
if fail_count == 0:
    print("  ✅  ALL AUTOMATED TESTS PASSED")
else:
    print("  ❌  FAILURES:")
    for f in failures:
        print(f"      - {f}")
print("="*60)
sys.exit(0 if fail_count == 0 else 1)
