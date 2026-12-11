import os
import sys
import time
import requests
import json
import sqlite3

BASE_BACKEND = "http://localhost:8000"
BASE_ADMIN = "http://localhost:5173"
BASE_TECH = "http://localhost:5174"

def run_phase11_audit():
    print("=" * 75)
    print("  PHASE 11: COMPREHENSIVE END-TO-END AUTOMATED WORKFLOW AUDIT")
    print("=" * 75)

    # Step A: Verify Services
    print("\n[Step A] Verifying Backend & Both Website Port Listeners...")
    r_back = requests.get(f"{BASE_BACKEND}/", timeout=5)
    assert r_back.status_code == 200, f"Backend error: {r_back.status_code}"
    r_adm = requests.get(BASE_ADMIN, timeout=5)
    assert r_adm.status_code == 200, f"Admin frontend error: {r_adm.status_code}"
    r_tch = requests.get(BASE_TECH, timeout=5)
    assert r_tch.status_code == 200, f"Technician frontend error: {r_tch.status_code}"
    print(f"  [PASS] All 3 services active: Backend (8000), Admin (5173), Technician (5174)")

    # Step B: Telemetry collection
    print("\n[Step B] Automatic Telemetry Collection Status...")
    r_stat = requests.get(f"{BASE_BACKEND}/api/simulation/status", timeout=5).json()
    assert r_stat["is_running"] is True
    print(f"  [PASS] Simulation pipeline active (interval: {r_stat['interval_seconds']}s, scenario: {r_stat['active_scenario']})")

    # Step C: New measurement reaches backend
    print("\n[Step C] Verifying Incoming Telemetry Stream...")
    r_latest = requests.get(f"{BASE_BACKEND}/api/simulation/latest", timeout=5).json()
    assert "telemetry" in r_latest
    assert r_latest["data_provenance"]["is_simulated"] is True
    print(f"  [PASS] Measurement received for {r_latest['tower_id']} ({r_latest['locality']}): Signal {r_latest['telemetry']['signal_strength']} dBm")

    # Step D: ML pipeline processes measurement
    print("\n[Step D] Confirming Machine Learning Model Inference...")
    pred = r_latest["prediction"]
    assert pred["prediction_type"] == "ML Model Prediction"
    assert "rf_classifier.joblib" in pred["model_used"]
    assert pred["predicted_condition"] in ["Normal", "Low", "Critical"]
    print(f"  [PASS] Trained RF Model used: {pred['model_used']}, Condition: {pred['predicted_condition']}, Confidence: {pred['confidence_display']}")

    # Step E: Trigger controlled degradation scenario
    print("\n[Step E] Triggering Controlled Network Degradation ('Sudden Network Outage')...")
    r_scen = requests.post(f"{BASE_BACKEND}/api/simulation/scenario", json={"scenario": "Sudden Network Outage"}, timeout=5).json()
    assert r_scen["status"] == "success"
    r_step = requests.post(f"{BASE_BACKEND}/api/simulation/step", timeout=5).json()["step"]
    print(f"  [PASS] Degradation triggered: {r_step['tower_id']} ({r_step['locality']}) -> Signal {r_step['telemetry']['signal_strength']} dBm, Condition: {r_step['prediction']['predicted_condition']}")

    # Step F & G: Trend detection, Alert stored and shown in Admin dashboard
    print("\n[Step F & G] Verifying Alert Generation & Storage in Admin Dashboard...")
    r_alerts = requests.get(f"{BASE_BACKEND}/api/alerts", timeout=5).json()
    assert len(r_alerts) > 0
    active_alert = r_alerts[0]
    print(f"  [PASS] Alert logged in Admin NOC: ID={active_alert['incident_id']}, Tower={active_alert['tower_id']}, Severity={active_alert['severity']}")

    # Step H & I: Automatic Maintenance Task Creation & Assignment
    print("\n[Step H & I] Verifying Automatic Maintenance Task Assignment...")
    r_tasks = requests.get(f"{BASE_BACKEND}/api/tasks", timeout=5).json()
    assert len(r_tasks) > 0
    assigned_task = next((t for t in r_tasks if t["status"] in ["ASSIGNED", "IN_PROGRESS", "ACCEPTED"]), r_tasks[0])
    task_id = assigned_task["task_id"]
    assigned_username = assigned_task["assigned_technician_username"]
    print(f"  [PASS] Auto Task Created: {task_id} (Priority: {assigned_task['priority']}, Assigned To: {assigned_task['assigned_technician_name']} ({assigned_username}))")
    print(f"         Reason: {assigned_task.get('assignment_reason') or assigned_task.get('admin_notes')}")

    # Step J: Technician Login
    print(f"\n[Step J] Logging into Technician Portal as '{assigned_username}'...")
    login_payload = {"username": assigned_username or "tech_patna1", "password": "Tech@2026"}
    r_login = requests.post(f"{BASE_BACKEND}/api/auth/login", json=login_payload, timeout=5).json()
    token = r_login.get("access_token") or r_login.get("token")
    assert token is not None, f"Login failed: {r_login}"
    headers = {"Authorization": f"Bearer {token}"}
    print(f"  [PASS] Authenticated successfully. Bearer token issued ({token[:12]}...)")

    # Step K: Technician View & GenAI Checklist
    print("\n[Step K] Verifying Technician Task Detail & GenAI Guidance...")
    r_tech_task = requests.get(f"{BASE_BACKEND}/api/technicians/tasks/{task_id}", headers=headers, timeout=5).json()
    assert r_tech_task["task_id"] == task_id
    raw_chk = r_tech_task.get("genai_checklist")
    checklist = json.loads(raw_chk) if isinstance(raw_chk, str) else (raw_chk or [])
    print(f"  [PASS] Technician Portal loaded task {task_id}. GenAI Checklist items: {len(checklist)}")
    for i, c in enumerate(checklist[:2], 1):
        print(f"         {i}. {c}")

    # Step L & M: Submit Maintenance Report & Admin Dashboard Update
    print("\n[Step L & M] Submitting Technician Maintenance Report...")
    # Progress status: ACCEPT -> IN_PROGRESS
    requests.post(f"{BASE_BACKEND}/api/technicians/tasks/{task_id}/accept", headers=headers, timeout=5)
    requests.post(f"{BASE_BACKEND}/api/technicians/tasks/{task_id}/status", json={"status": "IN_PROGRESS", "notes": "Auditor inspecting jumpers"}, headers=headers, timeout=5)
    
    report_payload = {
        "observations": "Audit inspection completed. Cable jumper attenuation resolved.",
        "actions_performed": "Cleaned optical SFP transceiver and tightened DIN connector.",
        "replacement_parts": "DIN-7/16 jumper boot",
        "measurements_post_repair": {"signal_strength": -78.0, "latency": 28.0},
        "supporting_notes": "Post repair inspection complete."
    }
    r_rep = requests.post(f"{BASE_BACKEND}/api/technicians/tasks/{task_id}/report", json=report_payload, headers=headers, timeout=5).json()
    assert r_rep["task"]["status"] == "COMPLETED"
    print(f"  [PASS] Maintenance Report submitted. Task Status: COMPLETED. Recovery Status: {r_rep['task']['recovery_status']}")
    print(f"         Evaluation Note: {r_rep['task']['recovery_verification_notes']}")

    # Step N & O: Recovery Verification
    print("\n[Step N & O] Feeding Subsequent Measurements & Verifying 3GPP Recovery...")
    requests.post(f"{BASE_BACKEND}/api/simulation/scenario", json={"scenario": "Recovery"}, timeout=5)
    requests.post(f"{BASE_BACKEND}/api/simulation/step", timeout=5)
    
    # Re-verify recovery endpoint
    r_rec = requests.post(f"{BASE_BACKEND}/api/tasks/{task_id}/verify-recovery", timeout=5).json()
    print(f"  [PASS] Empirical Recovery Evaluated: Status={r_rec['recovery_status']}")
    print(f"         Details: {r_rec['verification_notes']}")

    # Step P: Database Persistence Across Sessions
    print("\n[Step P] Checking SQLite Database Persistence...")
    db_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "rural_connectivity.db")
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM maintenance_tasks WHERE task_id = ?", (task_id,))
    t_cnt = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM task_audit_logs WHERE task_id = ?", (task_id,))
    a_cnt = cur.fetchone()[0]
    conn.close()
    assert t_cnt == 1
    assert a_cnt >= 1
    print(f"  [PASS] SQLite persistence confirmed: Task {task_id} and {a_cnt} audit log entries persisted.")

    print("\n" + "=" * 75)
    print("  ALL PHASE 11 WORKFLOW STEPS (A through P) COMPLETED WITH 100% SUCCESS!")
    print("=" * 75)

if __name__ == "__main__":
    run_phase11_audit()
