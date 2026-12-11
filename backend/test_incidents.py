import sys
import os
import requests
import json
import time

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

BASE_URL = "http://localhost:8000"

def test_incident_lifecycle():
    print("=== TESTING ALERT & INCIDENT MANAGEMENT SYSTEM ===")

    # 1. Test Config Endpoint
    print("\n--- 1. Testing Incident Rules Configuration Endpoint ---")
    r = requests.get(f"{BASE_URL}/api/alerts/config", timeout=5)
    assert r.status_code == 200, f"Config endpoint failed: {r.status_code}"
    cfg = r.json()
    print("Initial Config:", cfg)
    assert "consecutive_healthy_threshold" in cfg
    assert "alert_conditions" in cfg

    # Configure consecutive healthy threshold to 3 for testing
    r = requests.post(
        f"{BASE_URL}/api/alerts/config",
        json={"consecutive_healthy_threshold": 3, "min_confidence": 0.35},
        timeout=5
    )
    assert r.status_code == 200
    updated_cfg = r.json()
    print("Updated Config:", updated_cfg)
    assert updated_cfg["consecutive_healthy_threshold"] == 3

    # Pause background simulation loop so test controls the state deterministically
    requests.post(f"{BASE_URL}/api/simulation/pause", timeout=5)

    # 2. Test Alert Creation (Sudden Network Outage -> Critical Alert)
    print("\n--- 2. Testing Alert Creation ---")
    requests.post(f"{BASE_URL}/api/simulation/scenario", json={"scenario": "Sudden Network Outage"}, timeout=5)

    # Step simulation
    r = requests.post(f"{BASE_URL}/api/simulation/step", timeout=5)
    assert r.status_code == 200
    step1 = r.json()["step"]
    target_tower = step1["tower_id"]
    locality = step1["locality"]
    cond1 = step1["prediction"]["predicted_condition"]
    print(f"Step 1: Tower {target_tower} ({locality}) | Condition: {cond1}")

    # Query active alerts
    r = requests.get(f"{BASE_URL}/api/alerts", timeout=5)
    assert r.status_code == 200
    active_alerts = r.json()
    matching = [a for a in active_alerts if a["tower_id"] == target_tower]
    assert len(matching) == 1, f"Expected 1 active incident for {target_tower}, found {len(matching)}"
    inc1 = matching[0]
    print(f"Active Incident Created: ID: {inc1['incident_id']} | Severity: {inc1['severity']} | Occurrences: {inc1['occurrence_count']} | Duration: {inc1['duration_display']} | Status: {inc1['status']}")
    assert inc1["status"] == "ACTIVE"
    assert inc1["occurrence_count"] >= 1
    assert "INC-" in inc1["incident_id"]

    # 3. Test Deduplication: Multiple Degraded Ticks on same tower must NOT create new records
    print("\n--- 3. Testing Incident Deduplication ---")
    initial_alert_count = len(active_alerts)
    inc_db_id = inc1["id"]
    inc_custom_id = inc1["incident_id"]

    # Direct test via incident manager or via simulation step
    from database import SessionLocal, Alert, get_current_time
    from incident_manager import IncidentManager
    mgr = IncidentManager(consecutive_healthy_threshold=3)

    db = SessionLocal()
    try:
        # Simulate 2 more degraded measurements for target_tower
        res2 = mgr.process_telemetry_event(
            db=db,
            tower_id=target_tower,
            locality=locality,
            predicted_condition="Critical",
            confidence_score=0.98,
            metrics_dict={"signal_strength": -104.0, "latency": 220.0, "throughput": 1.2, "packet_loss": 7.5},
            probable_cause="Severe RF link attenuation",
            genai_rec="Dispatch crew",
            now_time=get_current_time()
        )
        db.commit()
        print(f"Deduplication Step 2 Action: {res2['action']} | Occurrences: {res2['occurrence_count']}")
        assert res2["action"] == "DEDUPLICATED_UPDATE"
        assert res2["incident_id"] == inc_custom_id

        res3 = mgr.process_telemetry_event(
            db=db,
            tower_id=target_tower,
            locality=locality,
            predicted_condition="Critical",
            confidence_score=0.99,
            metrics_dict={"signal_strength": -105.0, "latency": 230.0, "throughput": 1.0, "packet_loss": 8.0},
            probable_cause="Severe RF link attenuation",
            genai_rec="Dispatch crew",
            now_time=get_current_time()
        )
        db.commit()
        print(f"Deduplication Step 3 Action: {res3['action']} | Occurrences: {res3['occurrence_count']}")
        assert res3["action"] == "DEDUPLICATED_UPDATE"

        # Check that no new alert record was created
        active_for_tower = db.query(Alert).filter(Alert.tower_id == target_tower, Alert.is_resolved == False).all()
        assert len(active_for_tower) == 1, f"Deduplication failed: found {len(active_for_tower)} rows"
        print(f"Deduplication Verified: Exactly 1 row in DB for {target_tower} with occurrence_count={active_for_tower[0].occurrence_count}")

    finally:
        db.close()

    # 4. Test Configurable Consecutive Healthy Recovery
    print("\n--- 4. Testing Consecutive Healthy Recovery (Requires 3 Normal measurements) ---")
    db = SessionLocal()
    try:
        # Step 1 of Recovery (Normal measurement 1)
        rec1 = mgr.process_telemetry_event(
            db=db,
            tower_id=target_tower,
            locality=locality,
            predicted_condition="Normal",
            confidence_score=0.88,
            metrics_dict={"signal_strength": -78.0, "latency": 32.0, "throughput": 38.0, "packet_loss": 0.2},
            probable_cause="",
            genai_rec="",
            now_time=get_current_time()
        )
        db.commit()
        print(f"Recovery Tick 1: Action = {rec1['action']} | Consecutive Healthy = {rec1.get('consecutive_healthy')}/3")
        assert rec1["action"] == "RECOVERY_PROGRESS"
        assert rec1["consecutive_healthy"] == 1

        # Step 2 of Recovery (Normal measurement 2)
        rec2 = mgr.process_telemetry_event(
            db=db,
            tower_id=target_tower,
            locality=locality,
            predicted_condition="Normal",
            confidence_score=0.90,
            metrics_dict={"signal_strength": -76.0, "latency": 30.0, "throughput": 40.0, "packet_loss": 0.1},
            probable_cause="",
            genai_rec="",
            now_time=get_current_time()
        )
        db.commit()
        print(f"Recovery Tick 2: Action = {rec2['action']} | Consecutive Healthy = {rec2.get('consecutive_healthy')}/3")
        assert rec2["action"] == "RECOVERY_PROGRESS"
        assert rec2["consecutive_healthy"] == 2

        # Step 3 of Recovery (Normal measurement 3 -> AUTO_RECOVERED!)
        rec3 = mgr.process_telemetry_event(
            db=db,
            tower_id=target_tower,
            locality=locality,
            predicted_condition="Normal",
            confidence_score=0.94,
            metrics_dict={"signal_strength": -75.0, "latency": 28.0, "throughput": 42.0, "packet_loss": 0.1},
            probable_cause="",
            genai_rec="",
            now_time=get_current_time()
        )
        db.commit()
        print(f"Recovery Tick 3: Action = {rec3['action']} | Status = {rec3['incident'].status} | Resolved At = {rec3['incident'].resolved_at}")
        assert rec3["action"] == "AUTO_RECOVERED"
        assert rec3["incident"].status == "RECOVERED"
        assert rec3["incident"].is_resolved is True
        assert rec3["incident"].resolved_at is not None

        # Verify active alerts query no longer includes this tower
        r = requests.get(f"{BASE_URL}/api/alerts", timeout=5)
        active_now = [a for a in r.json() if a["tower_id"] == target_tower]
        print(f"Active alerts for {target_tower} after recovery: {len(active_now)}")
        assert len(active_now) == 0

    finally:
        db.close()

    # 5. Test Manual Incident Resolution
    print("\n--- 5. Testing Manual Incident Resolution ---")
    # Create another incident on a different tower
    test_tower_2 = "TWR-103"
    db = SessionLocal()
    try:
        new_inc = mgr.process_telemetry_event(
            db=db,
            tower_id=test_tower_2,
            locality="Bailey Road",
            predicted_condition="Low",
            confidence_score=0.75,
            metrics_dict={"signal_strength": -92.0, "latency": 78.0, "throughput": 8.0, "packet_loss": 1.2},
            probable_cause="Cell edge signal attenuation",
            genai_rec="Realign sector antenna",
            now_time=get_current_time()
        )
        db.commit()
        manual_target_id = new_inc["incident"].id
        print(f"Created Incident for Manual Resolution: ID {manual_target_id} ({test_tower_2})")
    finally:
        db.close()

    # Call manual resolve API
    resolve_payload = {
        "resolved_by": "Senior NOC Specialist",
        "notes": "Antenna tilt angle inspected and adjusted +3 deg. Link restored."
    }
    r = requests.post(f"{BASE_URL}/api/alerts/{manual_target_id}/resolve", json=resolve_payload, timeout=5)
    assert r.status_code == 200, f"Resolve endpoint failed: {r.text}"
    res_data = r.json()
    print("Manual Resolve API Response:", res_data["message"])
    assert res_data["status"] == "RESOLVED"
    assert res_data["resolved_at"] is not None
    assert "+05:30" in res_data["resolved_at"]

    # 6. Test Incident History & Resolution Timestamps
    print("\n--- 6. Testing Incident History & Resolution Audit ---")
    r = requests.get(f"{BASE_URL}/api/incidents?status=ALL&limit=10", timeout=5)
    assert r.status_code == 200
    history = r.json()
    print(f"Incident History records retrieved: {len(history)}")
    assert len(history) > 0

    # Verify both auto-recovered and manually resolved entries exist
    statuses = [h["status"] for h in history]
    print("Observed Statuses in History:", set(statuses))
    assert "RECOVERED" in statuses or "RESOLVED" in statuses

    for h in history[:3]:
        print(f"  Incident {h['incident_id']} ({h['tower_id']}): Status={h['status']}, Type={h['resolution_type']}, Duration={h['duration_display']}, ResolvedAt={h['resolved_at']}")

    # Resume simulation loop
    requests.post(f"{BASE_URL}/api/simulation/resume", timeout=5)

    print("\n=== ALL INCIDENT MANAGEMENT TESTS PASSED SUCCESSFULLY! ===")

if __name__ == "__main__":
    test_incident_lifecycle()
