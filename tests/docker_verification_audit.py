#!/usr/bin/env python3
"""Automated Docker Verification Suite for ASHA Talk.
Tests:
  1. Frontend assets delivery via Docker container
  2. REST API endpoints & database operations inside container
  3. Docker volume persistence across container restart
  4. Docker volume persistence across container destruction & recreation (down / up)
  5. Environment variable overrides (PORT, LLM_MODEL, etc.)
  6. Voice-text-to-referral complete workflow
  7. Container error log analysis
"""

import json, os, subprocess, sys, time, urllib.request, urllib.error

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = "http://127.0.0.1:8000"

pass_count = 0
fail_count = 0
failures = []

def ok(label, cond, detail=""):
    global pass_count, fail_count
    if cond:
        pass_count += 1
        print(f"  PASS  {label}{' (' + detail + ')' if detail else ''}")
    else:
        fail_count += 1
        failures.append(label + (": " + detail if detail else ""))
        print(f"  FAIL  {label}{' (' + detail + ')' if detail else ''}")

def get(path):
    try:
        req = urllib.request.Request(BASE + path)
        with urllib.request.urlopen(req) as resp:
            return resp.status, resp.read().decode("utf-8"), dict(resp.headers)
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8"), dict(e.headers)

def post(path, body):
    try:
        data = json.dumps(body).encode("utf-8")
        req = urllib.request.Request(BASE + path, data=data, headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read().decode("utf-8"))
        except Exception:
            return e.code, {}

def run_cmd(cmd):
    p = subprocess.run(cmd, shell=True, capture_output=True, text=True, cwd=ROOT)
    return p.returncode, p.stdout.strip(), p.stderr.strip()

def wait_for_server(timeout=20):
    start = time.time()
    while time.time() - start < timeout:
        try:
            status, _, _ = get("/healthz")
            if status == 200:
                return True
        except Exception:
            pass
        time.sleep(0.5)
    return False

def main():
    print("\n" + "="*60)
    print("  ASHA Talk — Docker Deployment Verification Suite")
    print("="*60 + "\n")

    # ---------------------------------------------------------
    # 1. CONTAINER STATUS
    # ---------------------------------------------------------
    print("--- 1. Container Status & Engine ---")
    rc, ps_out, _ = run_cmd("docker compose ps --format json")
    ok("docker compose ps succeeds", rc == 0)
    ok("Container is running", "asha-bol-r2" in ps_out or "app" in ps_out)

    status, h_text, _ = get("/healthz")
    ok("GET /healthz returns 200 inside Docker", status == 200)
    hlt = json.loads(h_text)
    ok("healthz app name is 'ASHA Talk'", hlt.get("app") == "ASHA Talk")

    # ---------------------------------------------------------
    # 2. FRONTEND ASSETS IN DOCKER
    # ---------------------------------------------------------
    print("\n--- 2. Frontend Assets Delivery ---")
    for path in ["/", "/style.css", "/app.js", "/parser.js", "/idb.js", "/manifest.json", "/icon.svg", "/sw.js"]:
        s, body, headers = get(path)
        ok(f"GET {path} -> 200", s == 200)

    _, mfst_text, _ = get("/manifest.json")
    mfst = json.loads(mfst_text)
    ok("manifest.json name is ASHA Talk", "ASHA Talk" in mfst.get("name", ""))
    ok("manifest.json display is standalone", mfst.get("display") == "standalone")

    # ---------------------------------------------------------
    # 3. BACKEND APIS & DATABASE OPERATIONS
    # ---------------------------------------------------------
    print("\n--- 3. Backend APIs & Database in Docker ---")
    post("/api/demo/reset", {})
    _, seed_res = post("/api/demo/seed", {})
    ok("POST /api/demo/seed succeeds", seed_res.get("seeded") == True)

    _, dash, _ = get("/api/dashboard")
    dash = json.loads(dash)
    ok("Dashboard returned from Docker SQLite", bool(dash.get("stats")))
    ok("Dashboard total_patients >= 5", dash.get("stats", {}).get("total_patients", 0) >= 5)

    # ---------------------------------------------------------
    # 4. DOCKER VOLUME PERSISTENCE: RESTART TEST
    # ---------------------------------------------------------
    print("\n--- 4. SQLite Volume Persistence: Container Restart ---")
    restart_patient_name = f"Docker Restart Patient {int(time.time())}"
    _, cp = post("/api/patients", {"name": restart_patient_name, "village": "Docker Village", "pregnancy_month": 4})
    pid1 = cp.get("patient", {}).get("id")
    ok("Created test patient before container restart", bool(pid1))

    # Inspect db file inside container
    rc, ls_out, _ = run_cmd("docker compose exec app ls -lh /data")
    ok("Database file exists in /data/asha.db inside container", "asha.db" in ls_out, ls_out)

    print("    Restarting container with 'docker compose restart app'...")
    rc_rst, _, _ = run_cmd("docker compose restart app")
    ok("docker compose restart app succeeded", rc_rst == 0)
    ok("Server back online after restart", wait_for_server(20))

    # Verify patient still exists after container restart
    _, query_res, _ = get(f"/api/patients/{pid1}")
    p_data = json.loads(query_res).get("patient", {})
    ok("Patient persisted across container restart", p_data.get("name") == restart_patient_name)

    # ---------------------------------------------------------
    # 5. DOCKER VOLUME PERSISTENCE: DESTRUCTION & RECREATION TEST
    # ---------------------------------------------------------
    print("\n--- 5. SQLite Volume Persistence: Container Down & Up ---")
    recreate_patient_name = f"Docker Recreate Patient {int(time.time())}"
    _, cp2 = post("/api/patients", {"name": recreate_patient_name, "village": "Volume Village", "pregnancy_month": 7})
    pid2 = cp2.get("patient", {}).get("id")
    ok("Created test patient before container destruction", bool(pid2))

    print("    Destroying container with 'docker compose down' (retaining volumes)...")
    rc_down, _, _ = run_cmd("docker compose down")
    ok("docker compose down succeeded", rc_down == 0)

    # Confirm port 8000 is down
    try:
        get("/healthz")
        port_down = False
    except Exception:
        port_down = True
    ok("Port 8000 confirmed down after docker compose down", port_down)

    print("    Recreating container with 'docker compose up -d'...")
    rc_up, _, _ = run_cmd("docker compose up -d")
    ok("docker compose up -d succeeded", rc_up == 0)
    ok("Server back online after container recreation", wait_for_server(20))

    # Verify BOTH patients still exist in newly created container
    _, q1_after, _ = get(f"/api/patients/{pid1}")
    _, q2_after, _ = get(f"/api/patients/{pid2}")
    p1_found = json.loads(q1_after).get("patient", {}).get("name") == restart_patient_name
    p2_found = json.loads(q2_after).get("patient", {}).get("name") == recreate_patient_name
    ok("Patient 1 persisted across container destruction/recreation", p1_found)
    ok("Patient 2 persisted across container destruction/recreation", p2_found)

    # ---------------------------------------------------------
    # 6. ENVIRONMENT VARIABLE HANDLING
    # ---------------------------------------------------------
    print("\n--- 6. Environment Variable Handling ---")
    _, cfg_text, _ = get("/api/config")
    cfg = json.loads(cfg_text)
    ok("Config endpoint responds in Docker", bool(cfg))
    ok("Default LLM model configured in compose", cfg.get("model") == "claude-sonnet-5-5")
    ok("ai_key_set correctly reflects container env", cfg.get("ai_key_set") == False)
    ok("telegram_set correctly reflects container env", cfg.get("telegram_set") == False)

    # ---------------------------------------------------------
    # 7. COMPLETE VOICE-TO-REFERRAL WORKFLOW IN DOCKER
    # ---------------------------------------------------------
    print("\n--- 7. Complete Voice-to-Referral Workflow in Docker ---")
    # Step A: Process input with missing BP
    _, q1 = post("/api/process", {"text": "Rani Devi, saat mahine."})
    ok("Missing BP triggers clarification in Docker", q1.get("next_question", {}).get("field") == "bp")

    # Step B: Provide BP (now asks for symptoms next)
    _, q2 = post("/api/process", {"text": "160 by 100", "draft": q1.get("record"), "answering": "bp"})
    ok("Answering BP asks for symptoms in Docker", not q2.get("complete") and q2.get("next_question", {}).get("field") == "symptoms")

    # Step B2: Provide symptoms
    _, q3 = post("/api/process", {"text": "sir mein dard hai", "draft": q2.get("record"), "answering": "symptoms"})
    ok("Answering symptoms marks complete in Docker", q3.get("complete") == True)
    ok("Risk flagged RED for 160/100 + headache", q3.get("risk", {}).get("level") == "red")

    # Step C: Save visit
    v_rec = q3.get("record")
    v_cid = f"docker-workflow-cid-{int(time.time())}"
    _, sv = post("/api/visits", {
        "client_id": v_cid,
        "record": v_rec,
        "raw_text": "Rani Devi saat mahine BP 160 by 100",
        "asha_name": "Demo ASHA",
        "village": "Docker Village"
    })
    vid = sv.get("visit_id")
    ok("Visit saved in Docker SQLite", bool(vid))
    ok("Referral suggested for RED condition", sv.get("referral_suggested") == True)

    # Step D: Generate referral
    _, ref = post("/api/referrals", {
        "visit_id": vid,
        "lat": 19.076,
        "lng": 72.877,
        "landmark": "CHC Clinic",
        "village": "Docker Village",
        "asha_name": "Demo ASHA"
    })
    rid = ref.get("referral_id")
    ok("Referral generated in Docker", bool(rid))
    ok("Referral contains Google Maps link", "google.com/maps" in ref.get("maps_link", ""))
    ok("Referral contains patient name Rani Devi", "Rani Devi" in ref.get("message", ""))

    # Step E: Referral complete
    _, comp = post(f"/api/referrals/{rid}/complete", {})
    ok("Referral marked complete in Docker", comp.get("ok") == True)

    # ---------------------------------------------------------
    # 8. CONTAINER LOG ANALYSIS
    # ---------------------------------------------------------
    print("\n--- 8. Container Log Analysis ---")
    rc_logs, logs_out, logs_err = run_cmd("docker compose logs")
    ok("docker compose logs retrieved", rc_logs == 0)
    all_logs = logs_out + "\n" + logs_err
    has_traceback = "Traceback" in all_logs
    has_unhandled_err = "Unhandled exception" in all_logs
    ok("No Python Tracebacks in container logs", not has_traceback)
    ok("No unhandled exceptions in container logs", not has_unhandled_err)

    # Summary
    print("\n" + "="*60)
    print(f"  TOTAL: {pass_count + fail_count}  PASS: {pass_count}  FAIL: {fail_count}")
    if fail_count == 0:
        print("  ✅  ALL DOCKER VERIFICATION CHECKS PASSED")
    else:
        print("  ❌  FAILURES:")
        for f in failures:
            print(f"      - {f}")
    print("="*60 + "\n")

    sys.exit(0 if fail_count == 0 else 1)

if __name__ == "__main__":
    main()
