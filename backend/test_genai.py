import sys
import os
import requests
import json
import datetime

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

from genai_engine import GenAIEngine

BASE_URL = "http://localhost:8000"

def test_genai_unit():
    print("=== 1. TESTING GENAI ENGINE STRUCTURED OUTPUT & FALLBACK ===")
    engine = GenAIEngine()
    print("Detected Provider:", engine.active_provider)

    sample_measurement = {
        "tower_id": "TWR-107",
        "locality": "Danapur",
        "district": "Patna",
        "state": "Bihar",
        "circle": "Bihar/Jharkhand",
        "technology": "LTE",
        "latitude": 25.70673,
        "longitude": 85.11221,
        "signal_strength": -99.5,
        "latency": 142.0,
        "throughput": 1.4,
        "packet_loss": 4.5,
        "users_connected": 280,
        "congestion": 82.0,
        "weather": "Rain",
        "is_simulated": True
    }

    sample_ml_res = {
        "predicted_condition": "Critical",
        "confidence_score": 0.99,
        "confidence_display": "99.0%",
        "model_used": "Random Forest Classifier (rf_classifier.joblib)",
        "prediction_type": "ML Model Prediction"
    }

    sample_history = [
        {"signal_strength": -85.0, "latency": 45.0, "throughput": 25.0, "packet_loss": 0.3},
        {"signal_strength": -91.0, "latency": 85.0, "throughput": 12.0, "packet_loss": 1.5},
        {"signal_strength": -99.5, "latency": 142.0, "throughput": 1.4, "packet_loss": 4.5}
    ]

    sample_anomaly = {
        "is_anomaly": True,
        "anomaly_score": -0.584,
        "detector_used": "IsolationForest"
    }

    sample_incidents = [
        {
            "severity": "CRITICAL",
            "occurrence_count": 3,
            "first_detected": "2026-10-21T21:00:00+05:30",
            "message": "[CRITICAL] High latency and severe RF path loss"
        }
    ]

    sample_trend = {
        "overall_trend_status": "Persistent Degradation",
        "drift_risk_score": 85,
        "is_persistent_degradation": True
    }

    res = engine.explain(
        measurement=sample_measurement,
        prediction_result=sample_ml_res,
        recent_history=sample_history,
        anomaly_result=sample_anomaly,
        active_incidents=sample_incidents,
        trend_analysis=sample_trend
    )

    print("\nProvider used:", res["provider"])
    print("Is fallback:", res["is_fallback"])
    print("\n1. Condition Analysis:\n ", res["current_condition_analysis"])
    
    print("\n2. Supporting Telemetry Evidence:")
    for ev in res["supporting_telemetry_evidence"]:
        print("  •", ev)
    assert len(res["supporting_telemetry_evidence"]) >= 3

    print("\n3. Possible Root Causes (Distinguishing Confirmed vs Hypotheses):")
    for cause in res["possible_root_causes"]:
        print(f"  [{cause['category']}] {cause['subsystem']}: {cause['cause']}")
        print(f"   ↳ Verification: {cause['verification_required']}")
    assert len(res["possible_root_causes"]) >= 2
    # Check distinction
    categories = [c["category"] for c in res["possible_root_causes"]]
    assert any("Confirmed" in c for c in categories), "Missing Confirmed Metric Degradation"
    assert any("Hypothesis" in c or "Potential" in c for c in categories), "Missing Potential Root Cause / Hypothesis"

    print("\n4. Prioritized Recommendations:")
    for r in res["prioritized_maintenance_recommendations"]:
        print(f"  [{r['priority']}] {r['subsystem']}: {r['recommendation']} (SLA: {r['sla_window']})")
    assert len(res["prioritized_maintenance_recommendations"]) >= 1

    print("\n5. Technician Checklist:")
    for chk in res["technician_inspection_checklist"]:
        print("  ✓", chk)
    assert len(res["technician_inspection_checklist"]) >= 3

    print("\n6. Uncertainty & Limitations:")
    print(" ", res["uncertainty_and_limitations"])
    assert "data_limitations" in res["uncertainty_and_limitations"]
    assert "distinction_note" in res["uncertainty_and_limitations"]

    print("\n=== Unit GenAI Test Passed! ===")

def test_api_and_timestamps():
    print("\n=== 2. TESTING API ENDPOINTS & TIMESTAMPS ===")
    
    # 1. Test /api/predict (Passing custom telemetry)
    payload = {
        "locality": "Danapur",
        "technology": "LTE",
        "latitude": 25.706,
        "longitude": 85.112,
        "signal_strength": -102.0,
        "latency": 160.0,
        "throughput": 1.2,
        "packet_loss": 5.0
    }
    r = requests.post(f"{BASE_URL}/api/predict", json=payload, timeout=10)
    assert r.status_code == 200, f"/api/predict failed: {r.status_code}"
    data = r.json()
    genai_diag = data["genai_diagnosis"]
    print("API GenAI Provider:", genai_diag["provider"])
    print("API Structured Causes count:", len(genai_diag["possible_root_causes"]))
    print("API Recommendations count:", len(genai_diag["prioritized_maintenance_recommendations"]))
    assert "current_condition_analysis" in genai_diag
    assert "supporting_telemetry_evidence" in genai_diag
    assert "possible_root_causes" in genai_diag
    assert "prioritized_maintenance_recommendations" in genai_diag
    assert "technician_inspection_checklist" in genai_diag
    assert "uncertainty_and_limitations" in genai_diag

    # 2. Test Simulation Step & Timestamp Verification
    r = requests.post(f"{BASE_URL}/api/simulation/step", timeout=10)
    assert r.status_code == 200
    step = r.json()["step"]
    ts = step.get("timestamp") or step["simulation_meta"]["timestamp"]
    print("\nSimulation Step Timestamp:", ts)
    # Check that timestamp has timezone info (+05:30)
    assert "+05:30" in ts
    
    # Check prediction history timestamp
    r = requests.get(f"{BASE_URL}/api/predictions?limit=3", timeout=5)
    preds = r.json()
    assert len(preds) > 0
    p0 = preds[0]
    print(f"Latest DB Prediction Timestamp: {p0['timestamp']} (Tower: {p0['tower_id']})")
    assert "+05:30" in p0["timestamp"]

    # Check towers last_updated timestamp
    r = requests.get(f"{BASE_URL}/api/towers", timeout=5)
    towers = r.json()
    t0 = towers[0]
    print(f"Latest Tower Record Timestamp: {t0['last_updated']} (Tower: {t0['id']})")
    assert "+05:30" in t0["last_updated"]

    print("\n=== ALL GENAI AND TIMESTAMP TESTS PASSED! ===")

if __name__ == "__main__":
    test_genai_unit()
    test_api_and_timestamps()
