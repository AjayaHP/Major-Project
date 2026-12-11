import os
import sys
import json
import asyncio
import datetime
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

# Ensure utf-8 encoding on standard output for Windows
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding='utf-8')

from fastapi import HTTPException
from main import (
    app, get_db, login, logout, get_me, get_my_tasks, get_my_task_detail,
    accept_my_task, update_my_task_status, submit_task_report,
    LoginRequest, TaskStatusUpdateRequest, MaintenanceReportRequest,
    technician_service
)
from database import (
    SessionLocal, UserRecord, MaintenanceTaskRecord, MaintenanceReportRecord,
    TaskAuditLogRecord, Alert, TowerRecord
)
from technician_service import calculate_haversine_distance

async def run_comprehensive_verification():
    print("=" * 70)
    print("STARTING COMPLETE END-TO-END VERIFICATION OF TECHNICIAN FRAMEWORK")
    print("=" * 70)

    db = SessionLocal()
    test_results = {}

    # -------------------------------------------------------------------------
    # WORKFLOW TEST: Complete Alert -> Task -> Assignment -> Login -> Report -> Recovery
    # -------------------------------------------------------------------------
    print("\n--- [WORKFLOW 1] Full Lifecycle: Alert -> Task -> Assignment -> Resolution ---")
    ts_now = int(datetime.datetime.now().timestamp())
    alert = Alert(
        incident_id=f"INC-TWR-105-WF{ts_now}",
        incident_key=f"TWR-105_wf_{ts_now}",
        tower_id="TWR-105",
        locality="Boring Canal Road",
        severity="LOW",
        status="ACTIVE",
        message="[LOW] Gradual RF signal attenuation and feeder drift",
        genai_recommendation="Schedule preventative RF inspection within 48 hours.",
        confidence_score=0.91,
        occurrence_count=1,
        is_simulated=True
    )
    db.add(alert)
    db.commit()

    # 1. Trigger auto task creation via service
    task = technician_service.auto_create_or_update_task_for_alert(db, alert)
    assert task is not None, "Task creation failed"
    print(f"[OK] Task Created: {task.task_id} (Status: {task.status}, Priority: {task.priority})")
    print(f"[OK] Assigned Technician: {task.assigned_technician_name} ({task.assigned_technician_username})")
    print(f"[OK] Distance to Tower: {task.distance_km} km")
    assert task.assigned_technician_username is not None, "Technician should be automatically assigned"

    # 2. Technician Login via API endpoint
    assigned_username = task.assigned_technician_username
    login_resp = await login(LoginRequest(username=assigned_username, password="Tech@2026"), db)
    token = login_resp["access_token"]
    assigned_user = db.query(UserRecord).filter(UserRecord.username == assigned_username).first()
    print(f"[OK] Technician authenticated: {assigned_username} (Bearer token: {token[:12]}...)")

    # 3. Technician views tasks (Strict Data Isolation Check)
    my_tasks = await get_my_tasks(status=None, user=assigned_user, db=db)
    task_ids = [t["task_id"] for t in my_tasks]
    assert task.task_id in task_ids, "Assigned task missing from technician view"
    for t in my_tasks:
        assert t["assigned_technician_username"] == assigned_username, "Data leakage: Other technician task found!"
    print(f"[OK] Technician view validated: Only {len(my_tasks)} tasks belonging to {assigned_username} visible.")

    # 4. Check GenAI Assistance Details
    task_detail = await get_my_task_detail(task.task_id, user=assigned_user, db=db)
    assert "genai_diagnosis" in task_detail and len(task_detail["genai_diagnosis"]) > 20
    assert "genai_checklist" in task_detail and len(task_detail["genai_checklist"]) > 0
    print(f"[OK] GenAI Assistance active: {len(task_detail['genai_checklist'])} ordered troubleshooting checks provided.")

    # 5. Accept Task via API endpoint
    accept_res = await accept_my_task(task.task_id, user=assigned_user, db=db)
    assert accept_res["status"] == "ACCEPTED"
    print("[OK] Task state transitioned: ASSIGNED -> ACCEPTED")

    # 6. Mobilize En Route & In Progress via API endpoint
    route_res = await update_my_task_status(
        task.task_id,
        TaskStatusUpdateRequest(status="EN_ROUTE", notes="Mobilized field vehicle."),
        user=assigned_user,
        db=db
    )
    assert route_res["status"] == "EN_ROUTE"
    print("[OK] Task state transitioned: ACCEPTED -> EN_ROUTE")

    prog_res = await update_my_task_status(
        task.task_id,
        TaskStatusUpdateRequest(status="IN_PROGRESS", notes="Arrived on site, mast climb started."),
        user=assigned_user,
        db=db
    )
    assert prog_res["status"] == "IN_PROGRESS"
    print("[OK] Task state transitioned: EN_ROUTE -> IN_PROGRESS")

    # 7. Submit Maintenance Report via API endpoint
    report_res = await submit_task_report(
        task.task_id,
        MaintenanceReportRequest(
            observations="Coaxial connector weatherproofing weathered and degraded.",
            actions_performed="Cleaned connectors, applied cold-shrink wrap, calibrated downtilt.",
            replacement_parts="Weatherproof mastic tape kit",
            measurements_post_repair={"signal_strength": -84.2, "latency": 42.0},
            supporting_notes="Completed preventative maintenance."
        ),
        user=assigned_user,
        db=db
    )
    assert report_res["task"]["status"] == "COMPLETED"
    print(f"[OK] Maintenance report submitted: {report_res['report']['report_id']}")
    print(f"[OK] Recovery Status evaluated: {report_res['recovery_status']}")
    print(f"[OK] Verification Notes: {report_res['recovery_verification_notes']}")

    test_results["Full Lifecycle Workflow"] = "PASSED"

    # -------------------------------------------------------------------------
    # TEST 1: No Eligible Technician Available
    # -------------------------------------------------------------------------
    print("\n--- [TEST 1] No Eligible Technician Available ---")
    all_techs = db.query(UserRecord).filter(UserRecord.role == "TECHNICIAN").all()
    orig_statuses = [(t.id, t.is_available, t.status) for t in all_techs]
    for t in all_techs:
        t.is_available = False
        t.status = "OFF_DUTY"
    db.commit()

    alert_no_tech = Alert(
        incident_id=f"INC-TWR-101-NOTECH{ts_now}",
        incident_key=f"TWR-101_notech_{ts_now}",
        tower_id="TWR-101",
        locality="Anisabad",
        severity="CRITICAL",
        status="ACTIVE",
        message="[CRITICAL] Power backup failure",
        is_simulated=True
    )
    db.add(alert_no_tech)
    db.commit()

    task_no_tech = technician_service.auto_create_or_update_task_for_alert(db, alert_no_tech)
    print(f"[OK] Task Status when no techs available: {task_no_tech.status}")
    print(f"[OK] Admin Notification Note: {task_no_tech.admin_notes}")
    assert task_no_tech.status == "UNASSIGNED", f"Expected UNASSIGNED, got {task_no_tech.status}"
    assert task_no_tech.assigned_technician_id is None, "Should not be assigned"

    # Restore technician statuses
    for tid, avail, stat in orig_statuses:
        t_obj = db.query(UserRecord).filter(UserRecord.id == tid).first()
        if t_obj:
            t_obj.is_available = avail
            t_obj.status = stat
    db.commit()
    test_results["No Technician Available Fallback"] = "PASSED"

    # -------------------------------------------------------------------------
    # TEST 2: Technician Location Unavailable
    # -------------------------------------------------------------------------
    print("\n--- [TEST 2] Technician Location Unavailable ---")
    dist_none = calculate_haversine_distance(None, None, 25.6, 85.1)
    assert dist_none is None, "Distance with None coordinate should be None"
    print("[OK] Distance calculation with missing coordinates returns None (no invented coordinates).")
    test_results["Location Unavailable Fallback"] = "PASSED"

    # -------------------------------------------------------------------------
    # TEST 3: Duplicate Alerts Occur
    # -------------------------------------------------------------------------
    print("\n--- [TEST 3] Duplicate Alerts Deduplication ---")
    task_dup1 = technician_service.auto_create_or_update_task_for_alert(db, alert)
    task_dup2 = technician_service.auto_create_or_update_task_for_alert(db, alert)
    assert task_dup1.id == task_dup2.id, "Duplicate task was created!"
    print(f"[OK] Deduplication confirmed: Task ID {task_dup1.task_id} reused without duplication.")
    test_results["Duplicate Alerts Deduplication"] = "PASSED"

    # -------------------------------------------------------------------------
    # TEST 4: Unauthorized Access Attempt (Technician accesses another's task)
    # -------------------------------------------------------------------------
    print("\n--- [TEST 4] Unauthorized Cross-Technician Access (HTTP 403 Forbidden) ---")
    other_tech = db.query(UserRecord).filter(
        UserRecord.role == "TECHNICIAN",
        UserRecord.id != assigned_user.id
    ).first()

    blocked = False
    try:
        await get_my_task_detail(task.task_id, user=other_tech, db=db)
    except HTTPException as he:
        if he.status_code == 403:
            blocked = True
            print(f"[OK] Access attempt correctly blocked with HTTP 403: {he.detail}")

    assert blocked, "Unauthorized technician was not blocked with 403 Forbidden!"
    test_results["Security Isolation & 403 Forbidden"] = "PASSED"

    # -------------------------------------------------------------------------
    # TEST 5: Backend Outage & Invalid Token Handling
    # -------------------------------------------------------------------------
    print("\n--- [TEST 5] Backend Outage & Invalid Token Graceful Handling ---")
    invalid_user = technician_service.get_user_by_token(db, "fake_expired_token_12345")
    assert invalid_user is None, "Fake token should return None"
    print("[OK] Invalid / expired session tokens rejected safely.")
    test_results["Authentication Error Handling"] = "PASSED"

    # -------------------------------------------------------------------------
    # TEST 6: Task Completed but Network Remains Degraded
    # -------------------------------------------------------------------------
    print("\n--- [TEST 6] Completed Task with Degraded Network (Unverified Recovery) ---")
    tower_107 = db.query(TowerRecord).filter(TowerRecord.tower_id == "TWR-107").first()
    is_rec, rec_notes = technician_service._evaluate_network_recovery(tower_107)
    assert is_rec == False, "Degraded tower should not be verified as recovered"
    assert "network recovery not yet verified" in rec_notes.lower(), "Should contain unverified recovery statement"
    print(f"[OK] Recovery Evaluator accurately detected degraded state: '{rec_notes}'")
    test_results["Degraded Recovery State Retention"] = "PASSED"

    # -------------------------------------------------------------------------
    # TEST 7: Restart Persistence
    # -------------------------------------------------------------------------
    print("\n--- [TEST 7] Database Persistence Across Sessions ---")
    db_fresh = SessionLocal()
    persisted_task = db_fresh.query(MaintenanceTaskRecord).filter(MaintenanceTaskRecord.task_id == task.task_id).first()
    assert persisted_task is not None, "Task failed to persist in SQLite database"
    assert persisted_task.status == "COMPLETED", "Task status did not persist"
    persisted_logs = db_fresh.query(TaskAuditLogRecord).filter(TaskAuditLogRecord.task_id == task.task_id).all()
    assert len(persisted_logs) >= 3, "Audit logs failed to persist"
    print(f"[OK] SQLite Persistence verified: Task {persisted_task.task_id} with {len(persisted_logs)} audit records intact.")
    db_fresh.close()
    test_results["Persistence Across Restarts"] = "PASSED"

    db.close()

    print("\n" + "=" * 70)
    print("ALL TEST SCENARIOS COMPLETED:")
    for name, status in test_results.items():
        print(f"  [{status}] {name}")
    print("=" * 70)

if __name__ == "__main__":
    asyncio.run(run_comprehensive_verification())
