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

def test_four_scenarios():
    print("=== TESTING FOUR SELECTABLE SIMULATION SCENARIOS ===")

    # 1. Check Scenario Query Endpoint
    r = requests.get(f"{BASE_URL}/api/simulation/scenario", timeout=5)
    assert r.status_code == 200
    sc_data = r.json()
    print("Initial Scenario Data:", sc_data)
    expected_scenarios = ["Normal Operation", "Gradual Degradation", "Sudden Network Outage", "Recovery"]
    assert set(expected_scenarios) == set(sc_data["selectable_scenarios"])
    assert sc_data["is_simulated"] is True
    assert sc_data["data_source"] == "SIMULATED"
    assert "disclaimer" in sc_data

    # 2. Test Pause Control
    print("\n--- Testing Pause Control ---")
    r = requests.post(f"{BASE_URL}/api/simulation/pause", timeout=5)
    assert r.status_code == 200
    status_paused = requests.get(f"{BASE_URL}/api/simulation/status", timeout=5).json()
    print("Paused status:", status_paused["is_running"])
    assert status_paused["is_running"] is False

    # 3. Test Scenario 1: Normal Operation
    print("\n--- Testing Scenario 1: Normal Operation ---")
    r = requests.post(f"{BASE_URL}/api/simulation/scenario", json={"scenario": "Normal Operation"}, timeout=5)
    assert r.status_code == 200
    assert r.json()["active_scenario"] == "Normal Operation"

    # Execute manual step
    r = requests.post(f"{BASE_URL}/api/simulation/step", timeout=5)
    assert r.status_code == 200
    step1 = r.json()["step"]
    t1 = step1["telemetry"]
    pred1 = step1["prediction"]
    meta1 = step1["simulation_meta"]
    print(f"Normal Operation: Tower {step1['tower_id']} | Sig: {t1['signal_strength']} dBm, Lat: {t1['latency']} ms, Tput: {t1['throughput']} Mbps, Loss: {t1['packet_loss']}%")
    print(f"ML Output: Condition: '{pred1['predicted_condition']}', Conf: {pred1['confidence_display']}, Type: '{pred1['prediction_type']}'")
    print(f"Meta: Scenario: '{meta1['simulation_scenario']}', Simulated: {meta1['is_simulated']}, Source: '{meta1['data_source']}'")

    assert meta1["simulation_scenario"] == "Normal Operation"
    assert meta1["is_simulated"] is True
    assert meta1["data_source"] == "SIMULATED"
    assert "SIMULATED TELEMETRY" in meta1["disclaimer"]
    # Telemetry should be in nominal ranges
    assert -90.0 <= t1["signal_strength"] <= -70.0
    assert 20.0 <= t1["latency"] <= 60.0
    assert 18.0 <= t1["throughput"] <= 55.0
    assert t1["packet_loss"] <= 1.0

    # 4. Test Scenario 2: Gradual Degradation (Evolving multi-step degradation)
    print("\n--- Testing Scenario 2: Gradual Degradation ---")
    r = requests.post(f"{BASE_URL}/api/simulation/scenario", json={"scenario": "Gradual Degradation"}, timeout=5)
    assert r.status_code == 200
    assert r.json()["active_scenario"] == "Gradual Degradation"

    # Pulse 4 steps to observe evolving degradation trajectory
    degradation_trace = []
    for step_num in range(4):
        r = requests.post(f"{BASE_URL}/api/simulation/step", timeout=5)
        step_data = r.json()["step"]
        degradation_trace.append(step_data)
        t = step_data["telemetry"]
        p = step_data["prediction"]
        print(f"  Step {step_num+1} ({step_data['tower_id']}): Sig: {t['signal_strength']} dBm, Lat: {t['latency']} ms, Tput: {t['throughput']} Mbps, Loss: {t['packet_loss']}% | ML: {p['predicted_condition']} ({p['confidence_display']})")

    # Verify scenario label is stored and is_simulated remains true
    last_deg = degradation_trace[-1]
    assert last_deg["simulation_meta"]["simulation_scenario"] == "Gradual Degradation"
    assert last_deg["simulation_meta"]["is_simulated"] is True

    # 5. Test Scenario 3: Sudden Network Outage
    print("\n--- Testing Scenario 3: Sudden Network Outage ---")
    r = requests.post(f"{BASE_URL}/api/simulation/scenario", json={"scenario": "Sudden Network Outage"}, timeout=5)
    assert r.status_code == 200
    assert r.json()["active_scenario"] == "Sudden Network Outage"

    r = requests.post(f"{BASE_URL}/api/simulation/step", timeout=5)
    step3 = r.json()["step"]
    t3 = step3["telemetry"]
    pred3 = step3["prediction"]
    print(f"Sudden Outage ({step3['tower_id']}): Sig: {t3['signal_strength']} dBm, Lat: {t3['latency']} ms, Tput: {t3['throughput']} Mbps, Loss: {t3['packet_loss']}%")
    print(f"ML Output: Condition: '{pred3['predicted_condition']}', Conf: {pred3['confidence_display']}")
    assert step3["simulation_meta"]["simulation_scenario"] == "Sudden Network Outage"
    # Severe catastrophic dropouts
    assert t3["signal_strength"] <= -100.0
    assert t3["latency"] >= 180.0
    assert t3["throughput"] <= 2.0
    assert t3["packet_loss"] >= 5.0
    # Random Forest correctly evaluates catastrophic metrics as Critical
    assert pred3["predicted_condition"] == "Critical"

    # 6. Test Scenario 4: Recovery
    print("\n--- Testing Scenario 4: Recovery ---")
    r = requests.post(f"{BASE_URL}/api/simulation/scenario", json={"scenario": "Recovery"}, timeout=5)
    assert r.status_code == 200
    assert r.json()["active_scenario"] == "Recovery"

    # Pulse 3 steps to observe recovery
    for step_num in range(3):
        r = requests.post(f"{BASE_URL}/api/simulation/step", timeout=5)
        step_data = r.json()["step"]
        t = step_data["telemetry"]
        p = step_data["prediction"]
        print(f"  Recovery Step {step_num+1} ({step_data['tower_id']}): Sig: {t['signal_strength']} dBm, Lat: {t['latency']} ms, Tput: {t['throughput']} Mbps, Loss: {t['packet_loss']}% | ML: {p['predicted_condition']}")

    # 7. Test Resume Control
    print("\n--- Testing Resume Control ---")
    r = requests.post(f"{BASE_URL}/api/simulation/resume", timeout=5)
    assert r.status_code == 200
    status_resumed = requests.get(f"{BASE_URL}/api/simulation/status", timeout=5).json()
    print("Resumed status:", status_resumed["is_running"])
    assert status_resumed["is_running"] is True

    # 8. Test Database Storage Verification
    print("\n--- Testing Database Storage Verification ---")
    r = requests.get(f"{BASE_URL}/api/predictions?limit=5", timeout=5)
    preds = r.json()
    print(f"Stored prediction count: {len(preds)}")
    assert len(preds) > 0
    p0 = preds[0]
    print("Latest DB record:")
    print(f"  Tower ID: {p0['tower_id']}")
    print(f"  Timestamp: {p0['timestamp']}")
    print(f"  Scenario: '{p0['simulation_scenario']}'")
    print(f"  ML Condition: '{p0['predicted_condition']}'")
    print(f"  Simulated: {p0['is_simulated']}")
    print(f"  Data Source: {p0['data_source']}")
    assert p0["simulation_scenario"] in expected_scenarios
    assert p0["is_simulated"] is True
    assert p0["data_source"] == "SIMULATED"

    # 9. Test Invalid Scenario Handling
    print("\n--- Testing Invalid Scenario Handling ---")
    r = requests.post(f"{BASE_URL}/api/simulation/scenario", json={"scenario": "NonExistentScenario"}, timeout=5)
    print("Invalid scenario response code:", r.status_code)
    assert r.status_code == 400

    print("\n=== ALL FOUR SCENARIO TESTS PASSED SUCCESSFULLY! ===")

if __name__ == "__main__":
    test_four_scenarios()
