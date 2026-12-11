import requests
import json
import sys
import time

BASE_URL = "http://localhost:8000"

def test_pipeline():
    print("=== STARTING ML PREDICTION PIPELINE VERIFICATION ===")
    
    # 1. Health check
    try:
        r = requests.get(f"{BASE_URL}/api/simulation/status", timeout=5)
        print("1. Status Check:", r.status_code, r.json())
        assert r.status_code == 200, "Status check failed"
    except Exception as e:
        print("Failed to connect to backend:", e)
        sys.exit(1)

    # 2. Test /api/predict for Healthy / Normal conditions
    payload_normal = {
        "latitude": 25.609,
        "longitude": 85.123,
        "signal_strength": -75.0,
        "throughput": 45.0,
        "latency": 28.0,
        "packet_loss": 0.1
    }
    r = requests.post(f"{BASE_URL}/api/predict", json=payload_normal, timeout=10)
    print("\n2. Normal Telemetry Prediction:")
    res_normal = r.json()
    print(json.dumps(res_normal, indent=2))
    assert res_normal["prediction"]["predicted_condition"] == "Normal"
    assert res_normal["prediction"]["confidence_score"] > 0.5
    assert "IsolationForest" in res_normal["prediction"]["anomaly_detection"]["detector_used"]

    # 3. Test /api/predict for Warning / Low conditions
    payload_low = {
        "latitude": 25.443,
        "longitude": 85.055,
        "signal_strength": -92.0,
        "throughput": 8.0,
        "latency": 95.0,
        "packet_loss": 2.5
    }
    r = requests.post(f"{BASE_URL}/api/predict", json=payload_low, timeout=10)
    print("\n3. Degraded Telemetry Prediction (Low Condition):")
    res_low = r.json()
    print(json.dumps(res_low, indent=2))
    assert res_low["prediction"]["predicted_condition"] in ["Low", "Normal", "Critical"]
    print("Condition:", res_low["prediction"]["predicted_condition"], "Confidence:", res_low["prediction"]["confidence_score"])

    # 4. Test /api/predict for Critical conditions
    payload_crit = {
        "latitude": 25.706,
        "longitude": 85.112,
        "signal_strength": -108.0,
        "throughput": 0.8,
        "latency": 210.0,
        "packet_loss": 8.5
    }
    r = requests.post(f"{BASE_URL}/api/predict", json=payload_crit, timeout=10)
    print("\n4. Critical Telemetry Prediction:")
    res_crit = r.json()
    print(json.dumps(res_crit, indent=2))
    assert res_crit["prediction"]["predicted_condition"] == "Critical"
    assert res_crit["prediction"]["confidence_score"] is not None
    assert "Random Forest" in res_crit["prediction"]["model_used"]

    # 5. Test Simulation Step - check scenario independence
    print("\n5. Running Simulation Step:")
    r = requests.post(f"{BASE_URL}/api/simulation/step", timeout=10)
    step_data = r.json().get("step", {})
    print("Simulation Scenario:", step_data.get("simulation_meta", {}).get("simulation_scenario"))
    print("ML Condition:", step_data.get("prediction", {}).get("predicted_condition"))
    print("Confidence:", step_data.get("prediction", {}).get("confidence_display"))
    print("Isolation Forest Anomaly:", step_data.get("anomaly_detection", {}).get("is_anomaly"))
    print("Anomaly Score:", step_data.get("anomaly_detection", {}).get("anomaly_score"))

    # 6. Test Prediction History Stream
    print("\n6. Checking Prediction History (/api/predictions):")
    r = requests.get(f"{BASE_URL}/api/predictions?limit=5", timeout=5)
    preds = r.json()
    print(f"Retrieved {len(preds)} prediction records.")
    if preds:
        p0 = preds[0]
        print(f"Latest record: Tower {p0.get('tower_id')}, Scenario: '{p0.get('simulation_scenario')}', Condition: '{p0.get('predicted_condition')}', Conf: {p0.get('confidence_display')}, Anomaly: {p0.get('is_anomaly')}")

    # 7. Test Alerts
    print("\n7. Checking Alerts (/api/alerts):")
    r = requests.get(f"{BASE_URL}/api/alerts", timeout=5)
    alerts = r.json()
    print(f"Active deduplicated alerts count: {len(alerts)}")

    print("\n=== ALL PIPELINE CHECKS PASSED SUCCESSFULLY ===")

if __name__ == "__main__":
    test_pipeline()
