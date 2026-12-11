import sys
import os
import json
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from database import SessionLocal, UserRecord, MaintenanceTaskRecord, Alert, TowerRecord
from technician_service import TechnicianService, calculate_haversine_distance
from genai_engine import GenAIEngine

def test_full_technician_backend_flow():
    print("=== TESTING TECHNICIAN SERVICE & BACKEND FLOW ===")
    db = SessionLocal()
    genai = GenAIEngine()
    svc = TechnicianService(genai_engine=genai)

    # 1. Test Distance Calculation
    dist = calculate_haversine_distance(25.6120, 85.1380, 25.7067, 85.1122)
    print(f"1. Haversine distance (Tech Patna 1 -> Danapur TWR-107): {dist} km")
    assert dist is not None and 9.0 < dist < 15.0, f"Distance unexpected: {dist}"

    # 2. Test Auth
    auth_res = svc.authenticate(db, "tech_patna1", "Tech@2026")
    assert auth_res is not None, "Auth failed for tech_patna1"
    user, token = auth_res
    print(f"2. Auth Success: user={user.username}, token={token[:10]}..., role={user.role}")

    # Test Bad Password
    bad_res = svc.authenticate(db, "tech_patna1", "WrongPass")
    assert bad_res is None, "Bad password should fail"
    print("   Bad password correctly rejected.")

    # 3. Test Automatic Task Assignment for Critical Alert
    import time
    ts = int(time.time())
    tower_107 = db.query(TowerRecord).filter(TowerRecord.tower_id == "TWR-107").first()
    alert_107 = Alert(
        incident_id=f"INC-TWR-107-FLOW-{ts}",
        incident_key=f"TWR-107_Critical_flow_{ts}",
        tower_id="TWR-107",
        locality="Danapur",
        severity="CRITICAL",
        status="ACTIVE",
        message="[CRITICAL] Severe backhaul transport outage and packet discard",
        genai_recommendation="Dispatch Tier-2 field emergency crew for microwave link verification.",
        confidence_score=0.96,
        occurrence_count=1,
        is_simulated=True
    )
    db.add(alert_107)
    db.commit()

    task = svc.auto_create_or_update_task_for_alert(db, alert_107)
    print(f"3. Auto Task Assignment Created: task_id={task.task_id}, status={task.status}, priority={task.priority}")
    print(f"   Assigned To: {task.assigned_technician_name} ({task.assigned_technician_username}), Distance: {task.distance_km} km")
    assert task.status in ["ASSIGNED", "UNASSIGNED"], f"Unexpected initial status: {task.status}"
    assert task.priority == "P1_CRITICAL", f"Expected P1_CRITICAL, got {task.priority}"

    # 4. Test Deduplication
    task_dup = svc.auto_create_or_update_task_for_alert(db, alert_107)
    assert task_dup.id == task.id, "Deduplication failed! Created duplicate task instead of reusing existing."
    print("4. Deduplication verified: Re-alert returned existing task ID without duplicate.")

    # 5. Test Data Isolation: Unauthorized Access
    # tech_bhojpur1 should NOT be allowed to access tech_patna's task if assigned to tech_patna
    assigned_tech = db.query(UserRecord).filter(UserRecord.id == task.assigned_technician_id).first()
    other_tech = db.query(UserRecord).filter(
        UserRecord.role == "TECHNICIAN",
        UserRecord.id != assigned_tech.id
    ).first()

    try:
        svc._get_task_and_validate_access(db, task.task_id, other_tech)
        assert False, "Access should have been denied for unauthorized technician!"
    except PermissionError as pe:
        print(f"5. Security Isolation Verified: Other technician blocked with: {pe}")

    # 6. Test Task Lifecycle: ACCEPT -> EN_ROUTE -> IN_PROGRESS
    task = svc.accept_task(db, task.task_id, assigned_tech)
    print(f"6a. Accepted Task: status={task.status}, accepted_at={task.accepted_at}")
    assert task.status == "ACCEPTED"

    task = svc.update_task_status(db, task.task_id, "EN_ROUTE", assigned_tech, "Traveling to Danapur tower site.")
    print(f"6b. En Route: status={task.status}")
    assert task.status == "EN_ROUTE"

    task = svc.update_task_status(db, task.task_id, "IN_PROGRESS", assigned_tech, "Commenced physical inspection.")
    print(f"6c. In Progress: status={task.status}, started_at={task.started_at}")
    assert task.status == "IN_PROGRESS"

    # 7. Test Submit Maintenance Report & Network Recovery Verification
    report_data = {
        "observations": "Coaxial jumper boot weatherproofing split. VSWR reading 1.72 before work.",
        "actions_performed": "Replaced jumper cable J-107 and resealed with cold-shrink mastic. Swept VSWR down to 1.14.",
        "replacement_parts": "1/2 inch Superflex RF Jumper Cable (2m), Cold-Shrink Weatherproofing Kit",
        "measurements_post_repair": {"signal_strength": -78.5, "latency": 32.0, "vswr": 1.14},
        "supporting_notes": "Grounding busbar cleaned and tightened."
    }
    task, report = svc.submit_maintenance_report(db, task.task_id, assigned_tech, report_data)
    print(f"7. Report Submitted: report_id={report.report_id}, task_status={task.status}")
    print(f"   Recovery Status: {task.recovery_status}")
    print(f"   Verification Notes: {task.recovery_verification_notes}")
    assert task.status == "COMPLETED"
    # Recovery should be pending verification if tower is still simulated in outage or verified if healthy
    assert task.recovery_status in ["PENDING_VERIFICATION", "VERIFIED_RECOVERED"]

    # 8. Test Location Sharing & Stale Warning
    loc_res = svc.update_technician_location(db, assigned_tech, 25.6150, 85.1410, True)
    print(f"8. Location Updated: lat={loc_res['latitude']}, lng={loc_res['longitude']}, is_stale={loc_res['is_stale']}")
    assert loc_res["latitude"] == 25.6150

    print("\n>>> ALL TECHNICIAN SERVICE TESTS PASSED SUCCESSFULLY! <<<")
    db.close()

if __name__ == "__main__":
    test_full_technician_backend_flow()

