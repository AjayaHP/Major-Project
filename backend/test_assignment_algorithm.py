import os
import sys
import json
import time
import threading
import datetime
import traceback
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

# Ensure utf-8 encoding on standard output for Windows console
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding='utf-8')

from database import SessionLocal, UserRecord, MaintenanceTaskRecord, Alert, TowerRecord, get_current_time
from technician_service import TechnicianService, calculate_haversine_distance, is_location_stale
from genai_engine import GenAIEngine

def run_targeted_assignment_tests():
    print("=" * 75)
    print("AUTOMATIC TECHNICIAN ASSIGNMENT & CONCURRENCY VERIFICATION SUITE")
    print("=" * 75)

    genai = GenAIEngine()
    svc = TechnicianService(genai_engine=genai)
    test_results = {}

    # -------------------------------------------------------------------------
    # TEST 1: Unavailable Technicians
    # -------------------------------------------------------------------------
    print("\n[TEST 1] Testing Unavailable Technicians (Off-Duty / Leave)...")
    db1 = SessionLocal()
    try:
        # Mark all technicians as unavailable
        all_techs = db1.query(UserRecord).filter(UserRecord.role == "TECHNICIAN").all()
        saved_all = [(t.id, t.is_available, t.status) for t in all_techs]
        for t in all_techs:
            t.is_available = False
            t.status = "OFF_DUTY"
        db1.commit()

        ts = int(time.time() * 1000)
        test_tower_id = "TWR-100"
        # Close any prior active tasks on test tower to test fresh alert assignment
        db1.query(MaintenanceTaskRecord).filter(
            MaintenanceTaskRecord.tower_id == test_tower_id,
            MaintenanceTaskRecord.status != "COMPLETED"
        ).update({"status": "COMPLETED"})
        db1.commit()

        alert_unavail = Alert(
            incident_id=f"INC-TEST-UNAVAIL-{ts}",
            incident_key=f"TWR-100_unavail_{ts}",
            tower_id=test_tower_id,
            locality="Anandpuri",
            severity="CRITICAL",
            status="ACTIVE",
            message="[CRITICAL] Power supply failure and complete site outage",
            is_simulated=True
        )
        db1.add(alert_unavail)
        db1.commit()

        task = svc.auto_create_or_update_task_for_alert(db1, alert_unavail)

        assert task.status == "UNASSIGNED", f"Expected UNASSIGNED status, got {task.status}"
        assert task.assigned_technician_id is None, "Task should not have an assigned technician"
        assert task.admin_notification_raised == True, "Admin notification should be raised"
        assert "UNASSIGNED" in task.assignment_reason, "Assignment reason should specify unassigned queue"
        print(f"  [PASS] Task retained in unassigned queue: Status={task.status}")
        print(f"  [PASS] Admin Notification: {task.admin_notification_message[:80]}...")
        test_results["1. Unavailable Technicians Handled"] = "PASSED"

        # Restore
        for tid, avail, stat in saved_all:
            t_obj = db1.query(UserRecord).filter(UserRecord.id == tid).first()
            if t_obj:
                t_obj.is_available = avail
                t_obj.status = stat
        db1.commit()
    except Exception as e:
        traceback.print_exc()
        print(f"  [FAIL] Test 1 failed: {e}")
        test_results["1. Unavailable Technicians Handled"] = f"FAILED: {e}"
    finally:
        db1.close()

    # -------------------------------------------------------------------------
    # TEST 2: Workload Limits & Capacity Saturation
    # -------------------------------------------------------------------------
    print("\n[TEST 2] Testing Workload Limits (Capacity Enforced & Saturated)...")
    db2 = SessionLocal()
    try:
        # Close any existing active tasks on TWR-103 and TWR-104 for clean test
        db2.query(MaintenanceTaskRecord).filter(
            MaintenanceTaskRecord.tower_id.in_(["TWR-103", "TWR-104"]),
            MaintenanceTaskRecord.status != "COMPLETED"
        ).update({"status": "COMPLETED"})
        db2.commit()

        # Find tech1 and tech2
        tech1 = db2.query(UserRecord).filter(UserRecord.username == "tech_patna1").first()
        tech2 = db2.query(UserRecord).filter(UserRecord.username == "tech_patna2").first()
        orig_tech1_wl = (tech1.active_tasks_count, tech1.status)
        orig_tech2_wl = (tech2.active_tasks_count, tech2.status)

        # Saturate tech1 to maximum workload limit (3/3)
        tech1.active_tasks_count = tech1.max_workload # 3
        tech1.status = "BUSY"
        # tech2 has 0/3 capacity
        tech2.active_tasks_count = 0
        tech2.status = "AVAILABLE"
        tech2.is_available = True
        db2.commit()

        ts = int(time.time() * 1000)
        alert_wl = Alert(
            incident_id=f"INC-TEST-WORKLOAD-{ts}",
            incident_key=f"TWR-103_wl_{ts}",
            tower_id="TWR-103",
            locality="Bailey Road",
            severity="LOW",
            status="ACTIVE",
            message="[LOW] Microwave link jitter and packet attenuation",
            is_simulated=True
        )
        db2.add(alert_wl)
        db2.commit()

        task_wl = svc.auto_create_or_update_task_for_alert(db2, alert_wl)

        # tech1 was saturated at 3/3, so assignment must skip tech1 and route to tech2
        assert task_wl.assigned_technician_id == tech2.id, (
            f"Expected task assigned to tech2 ({tech2.username}), got {task_wl.assigned_technician_username}"
        )
        assert task_wl.status == "ASSIGNED"
        print(f"  [PASS] Saturated technician (tech_patna1 at {tech1.max_workload}/{tech1.max_workload}) safely bypassed.")
        print(f"  [PASS] Task routed to eligible technician with remaining capacity: {task_wl.assigned_technician_name}")
        print(f"  [PASS] Assignment reason: {task_wl.assignment_reason}")

        # Now saturate ALL technicians to test that whole system falls back to UNASSIGNED queue
        all_techs = db2.query(UserRecord).filter(UserRecord.role == "TECHNICIAN").all()
        saved_all_wl = [(t.id, t.active_tasks_count, t.status) for t in all_techs]
        for t in all_techs:
            t.active_tasks_count = t.max_workload
            t.status = "BUSY"
        db2.commit()

        ts2 = int(time.time() * 1000) + 1
        alert_all_busy = Alert(
            incident_id=f"INC-TEST-ALLBUSY-{ts2}",
            incident_key=f"TWR-104_busy_{ts2}",
            tower_id="TWR-104",
            locality="Bankipore",
            severity="CRITICAL",
            status="ACTIVE",
            message="[CRITICAL] Optical backhaul fiber severed",
            is_simulated=True
        )
        db2.add(alert_all_busy)
        db2.commit()

        task_all_busy = svc.auto_create_or_update_task_for_alert(db2, alert_all_busy)
        assert task_all_busy.status == "UNASSIGNED", f"Expected UNASSIGNED, got {task_all_busy.status}"
        assert task_all_busy.admin_notification_raised == True
        print(f"  [PASS] When all technicians reach capacity limit, task correctly placed in UNASSIGNED queue.")

        # Restore
        for tid, cnt, st in saved_all_wl:
            o_obj = db2.query(UserRecord).filter(UserRecord.id == tid).first()
            if o_obj:
                o_obj.active_tasks_count = cnt
                o_obj.status = st
        db2.commit()
        test_results["2. Workload Limits Enforced"] = "PASSED"
    except Exception as e:
        traceback.print_exc()
        print(f"  [FAIL] Test 2 failed: {e}")
        test_results["2. Workload Limits Enforced"] = f"FAILED: {e}"
    finally:
        db2.close()

    # -------------------------------------------------------------------------
    # TEST 3: Missing & Stale Coordinates (No Data Invention)
    # -------------------------------------------------------------------------
    print("\n[TEST 3] Testing Missing & Stale Coordinates (Data Integrity)...")
    db3 = SessionLocal()
    try:
        # A. None coordinates
        d_none1 = calculate_haversine_distance(None, 85.1, 25.6, 85.2)
        d_none2 = calculate_haversine_distance(25.6, None, 25.6, 85.2)
        d_none3 = calculate_haversine_distance(25.6, 85.1, None, None)
        assert d_none1 is None and d_none2 is None and d_none3 is None, "Missing coordinates must return None distance"
        print("  [PASS] calculate_haversine_distance strictly returns None when any coordinate is missing.")

        # B. Test location freshness check
        now = get_current_time()
        fresh_time = now - datetime.timedelta(minutes=2)
        stale_time = now - datetime.timedelta(minutes=10)
        assert is_location_stale(fresh_time) == False, "2-minute old location should not be stale"
        assert is_location_stale(stale_time) == True, "10-minute old location must be flagged as stale"
        assert is_location_stale(None) == True, "None timestamp must be considered stale"
        print("  [PASS] is_location_stale correctly enforces 5-minute freshness threshold.")

        # C. Assignment with technician having location sharing disabled or missing GPS
        # Close prior active tasks on TWR-106
        db3.query(MaintenanceTaskRecord).filter(
            MaintenanceTaskRecord.tower_id == "TWR-106",
            MaintenanceTaskRecord.status != "COMPLETED"
        ).update({"status": "COMPLETED"})
        db3.commit()

        # Temporarily disable location sharing on all technicians
        all_techs = db3.query(UserRecord).filter(UserRecord.role == "TECHNICIAN").all()
        orig_sharing = [(t.id, t.location_sharing_enabled, t.latitude, t.longitude) for t in all_techs]
        for t in all_techs:
            t.location_sharing_enabled = False
            t.latitude = None
            t.longitude = None
        db3.commit()

        ts3 = int(time.time() * 1000)
        alert_no_gps = Alert(
            incident_id=f"INC-TEST-NOGPS-{ts3}",
            incident_key=f"TWR-106_nogps_{ts3}",
            tower_id="TWR-106",
            locality="Boring Road",
            severity="LOW",
            status="ACTIVE",
            message="[LOW] Feeder attenuation drift",
            is_simulated=True
        )
        db3.add(alert_no_gps)
        db3.commit()

        task_no_gps = svc.auto_create_or_update_task_for_alert(db3, alert_no_gps)
        # Distance must be None because coordinates are not available
        assert task_no_gps.distance_km is None, f"Expected distance_km None, got {task_no_gps.distance_km}"
        # Reason should explicitly note fallback
        assert "fallback" in task_no_gps.assignment_reason.lower() or "unavailable" in task_no_gps.assignment_reason.lower()
        print(f"  [PASS] Missing GPS coordinates never invented (distance_km is None).")
        print(f"  [PASS] Fallback reason verified: {task_no_gps.assignment_reason}")

        # Restore
        for tid, sh, lt, lg in orig_sharing:
            t_obj = db3.query(UserRecord).filter(UserRecord.id == tid).first()
            if t_obj:
                t_obj.location_sharing_enabled = sh
                t_obj.latitude = lt
                t_obj.longitude = lg
        db3.commit()
        test_results["3. Missing/Stale Coordinates (No Invention)"] = "PASSED"
    except Exception as e:
        traceback.print_exc()
        print(f"  [FAIL] Test 3 failed: {e}")
        test_results["3. Missing/Stale Coordinates (No Invention)"] = f"FAILED: {e}"
    finally:
        db3.close()

    # -------------------------------------------------------------------------
    # TEST 4: Duplicate Incidents (Deduplication Safety)
    # -------------------------------------------------------------------------
    print("\n[TEST 4] Testing Duplicate Incidents (Deduplication)...")
    db4 = SessionLocal()
    try:
        # Close any prior tasks on TWR-108
        db4.query(MaintenanceTaskRecord).filter(
            MaintenanceTaskRecord.tower_id == "TWR-108",
            MaintenanceTaskRecord.status != "COMPLETED"
        ).update({"status": "COMPLETED"})
        db4.commit()

        ts4 = int(time.time() * 1000)
        inc_id = f"INC-TEST-DUP-{ts4}"
        alert_dup_original = Alert(
            incident_id=inc_id,
            incident_key=f"TWR-108_dup_{ts4}",
            tower_id="TWR-108",
            locality="Exhibition Road",
            severity="LOW",
            status="ACTIVE",
            message="[LOW] Jumper return loss degradation",
            is_simulated=True
        )
        db4.add(alert_dup_original)
        db4.commit()

        task1 = svc.auto_create_or_update_task_for_alert(db4, alert_dup_original)
        initial_assigned_tech = task1.assigned_technician_id

        # Simulate 3 identical subsequent alert pulses on the same ongoing incident
        for pulse in range(3):
            alert_pulse = Alert(
                incident_id=inc_id,
                incident_key=f"TWR-108_dup_{ts4}",
                tower_id="TWR-108",
                locality="Exhibition Road",
                severity="LOW",
                status="ACTIVE",
                message=f"[LOW] Jumper return loss degradation (Pulse {pulse+1})",
                is_simulated=True
            )
            task_repeat = svc.auto_create_or_update_task_for_alert(db4, alert_pulse)
            assert task_repeat.id == task1.id, "Duplicate task was created for ongoing incident!"
            assert task_repeat.assigned_technician_id == initial_assigned_tech, "Task was re-assigned to a different technician!"

        # Now simulate severity escalation on the same ongoing incident (LOW -> CRITICAL)
        alert_escalated = Alert(
            incident_id=inc_id,
            incident_key=f"TWR-108_dup_{ts4}",
            tower_id="TWR-108",
            locality="Exhibition Road",
            severity="CRITICAL",
            status="ACTIVE",
            message="[CRITICAL] Outage escalated: Total RF carrier loss",
            is_simulated=True
        )
        task_esc = svc.auto_create_or_update_task_for_alert(db4, alert_escalated)
        assert task_esc.id == task1.id, "Escalated incident created a duplicate task instead of updating in-place!"
        assert task_esc.severity == "CRITICAL", f"Expected severity CRITICAL, got {task_esc.severity}"
        assert task_esc.priority == "P1_CRITICAL", f"Expected priority P1_CRITICAL, got {task_esc.priority}"

        print("  [PASS] Duplicate pulses for ongoing incident safely suppressed.")
        print("  [PASS] Severity escalation updated existing task in-place to CRITICAL without duplicate creation.")
        test_results["4. Duplicate Incident Deduplication"] = "PASSED"
    except Exception as e:
        traceback.print_exc()
        print(f"  [FAIL] Test 4 failed: {e}")
        test_results["4. Duplicate Incident Deduplication"] = f"FAILED: {e}"
    finally:
        db4.close()

    # -------------------------------------------------------------------------
    # TEST 5: Simultaneous Assignment Requests (Concurrency Safety)
    # -------------------------------------------------------------------------
    print("\n[TEST 5] Testing Simultaneous Assignment Requests (Thread-Safety & Race Conditions)...")
    db5 = SessionLocal()
    try:
        # Reset technicians to clean baseline
        techs = db5.query(UserRecord).filter(UserRecord.role == "TECHNICIAN").all()
        for t in techs:
            t.active_tasks_count = 0
            t.status = "AVAILABLE"
            t.is_available = True
            t.max_workload = 3
        # Complete all previous active tasks for test towers 110-117
        db5.query(MaintenanceTaskRecord).filter(
            MaintenanceTaskRecord.tower_id.in_([f"TWR-{110+i}" for i in range(8)]),
            MaintenanceTaskRecord.status != "COMPLETED"
        ).update({"status": "COMPLETED"})
        db5.commit()

        threads = []
        created_tasks = []
        task_lock = threading.Lock()
        thread_errors = []

        def worker_assignment(worker_idx):
            worker_db = SessionLocal()
            try:
                t_idx = 110 + worker_idx
                t_id = f"TWR-{t_idx}"
                loc_names = ["Gandhi Maidan", "Gardanibagh", "Kankarbagh", "Kidwaipuri", "Kumhrar", "Pataliputra", "Patliputra Colony", "Phulwari Sharif"]
                loc = loc_names[worker_idx % len(loc_names)]
                ts_worker = int(time.time() * 1000) + worker_idx

                worker_alert = Alert(
                    incident_id=f"INC-CONCUR-{worker_idx}-{ts_worker}",
                    incident_key=f"{t_id}_concur_{worker_idx}",
                    tower_id=t_id,
                    locality=loc,
                    severity="CRITICAL" if worker_idx % 2 == 0 else "LOW",
                    status="ACTIVE",
                    message=f"Simultaneous load test incident #{worker_idx}",
                    is_simulated=True
                )
                worker_db.add(worker_alert)
                worker_db.commit()

                # Call auto assignment concurrently
                t_res = svc.auto_create_or_update_task_for_alert(worker_db, worker_alert)
                with task_lock:
                    created_tasks.append(t_res.task_id)
            except Exception as ex:
                with task_lock:
                    thread_errors.append(f"Worker {worker_idx} error: {ex}")
            finally:
                worker_db.close()

        # Launch 8 threads simultaneously
        for i in range(8):
            th = threading.Thread(target=worker_assignment, args=(i,))
            threads.append(th)

        for th in threads:
            th.start()

        for th in threads:
            th.join(timeout=15.0)

        assert len(thread_errors) == 0, f"Concurrent workers raised errors: {thread_errors}"
        assert len(created_tasks) == 8, f"Expected 8 created tasks, got {len(created_tasks)}"

        # Verify no technician was assigned beyond their max workload
        db5.expire_all()
        post_techs = db5.query(UserRecord).filter(UserRecord.role == "TECHNICIAN").all()
        for pt in post_techs:
            active_cnt = pt.active_tasks_count or 0
            max_wl = pt.max_workload or 3
            assert active_cnt <= max_wl, (
                f"CONCURRENCY BREACH: Technician {pt.username} active tasks ({active_cnt}) exceeded limit ({max_wl})!"
            )
            print(f"  [PASS] Tech {pt.username}: {active_cnt}/{max_wl} workload (Limit strictly respected)")

        print(f"  [PASS] 8 simultaneous assignment requests processed safely with zero race conditions.")
        test_results["5. Simultaneous Assignment Concurrency"] = "PASSED"
    except Exception as e:
        traceback.print_exc()
        print(f"  [FAIL] Test 5 failed: {e}")
        test_results["5. Simultaneous Assignment Concurrency"] = f"FAILED: {e}"
    finally:
        db5.close()

    # -------------------------------------------------------------------------
    # TEST SUMMARY
    # -------------------------------------------------------------------------
    print("\n" + "=" * 75)
    print("TARGETED TEST EXECUTION SUMMARY:")
    all_passed = True
    for test_name, status in test_results.items():
        print(f"  [{status}] {test_name}")
        if "PASSED" not in status:
            all_passed = False
    print("=" * 75)

    if all_passed:
        print("ALL 5 TARGETED ASSIGNMENT TESTS PASSED WITH 100% SUCCESS.")
    else:
        print("SOME TESTS FAILED.")
        sys.exit(1)

if __name__ == "__main__":
    run_targeted_assignment_tests()
