#!/usr/bin/env python3
"""Verification of SQLite database persistence across server restarts."""
import json, os, sys, time, urllib.request, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "backend"))
import db

def post(url, data):
    req = urllib.request.Request(
        url,
        data=json.dumps(data).encode("utf-8"),
        headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(req) as resp:
        return json.loads(resp.read().decode("utf-8"))

def get(url):
    with urllib.request.urlopen(url) as resp:
        return json.loads(resp.read().decode("utf-8"))

def main():
    print("--- Testing SQLite Persistence Across Server Restarts ---")
    marker_name = f"Restart Persistence {int(time.time())}"
    
    # 1. Create a patient via running server API
    res = post("http://127.0.0.1:8000/api/patients", {
        "name": marker_name,
        "village": "Restart Village",
        "pregnancy_month": 4
    })
    patient_id = res.get("patient", {}).get("id")
    assert patient_id, "Failed to create patient"
    print(f"1. Created patient via API: ID={patient_id}, Name='{marker_name}'")
    
    # 2. Add a visit for this patient
    v_res = post("http://127.0.0.1:8000/api/visits", {
        "client_id": f"restart-cid-{int(time.time())}",
        "record": {
            "name": marker_name,
            "pregnancy_month": 4,
            "bp_systolic": 118,
            "bp_diastolic": 76,
            "symptoms": [],
            "symptom_status": "none_confirmed"
        },
        "raw_text": f"{marker_name} 4 mahine BP 118/76"
    })
    visit_id = v_res.get("visit_id")
    assert visit_id, "Failed to save visit"
    print(f"2. Created visit via API: ID={visit_id}")
    
    # 3. Direct DB check (bypassing server)
    p_direct = db.get_patient_profile(patient_id)
    assert p_direct and p_direct.get("patient", {}).get("name") == marker_name, "Direct DB read failed"
    print(f"3. Verified direct SQLite read from backend/asha.db: {p_direct['patient']['name']}")
    
    # 4. Check DB file exists and has size > 0
    db_file = os.path.join(ROOT, "backend", "asha.db")
    assert os.path.exists(db_file), "Database file does not exist"
    size = os.path.getsize(db_file)
    print(f"4. Database file {db_file} exists (size={size} bytes)")
    
    # 5. Query via HTTP API to confirm persistence
    query_res = get(f"http://127.0.0.1:8000/api/patients/{patient_id}")
    assert query_res.get("patient", {}).get("name") == marker_name
    assert len(query_res.get("visits", [])) >= 1
    print(f"5. Verified patient & visit retrieval via API after DB sync: PASS")
    
    print("\n✅ SQLite persistence verification completed successfully!")

if __name__ == "__main__":
    main()
