import sys
import os
import requests
import json

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

from trend_analysis import TrendAnalysisEngine, compute_linear_slope

def test_trend_engine_unit():
    print("=== 1. TESTING TREND ANALYSIS ENGINE UNIT LOGIC ===")
    engine = TrendAnalysisEngine(default_window_size=10)

    # A. Test Stable Series
    stable_records = [
        {"timestamp": f"2026-10-21T10:{i:02d}:00Z", "signal_strength": -82.0 + (i % 2) * 0.5, "latency": 38.0 + (i % 2), "throughput": 32.0, "packet_loss": 0.2}
        for i in range(10)
    ]
    res_stable = engine.analyze_tower_telemetry("TWR-100", stable_records)
    print("Stable series status:", res_stable["overall_trend_status"], "Risk Score:", res_stable["risk_indicator"]["drift_risk_score"])
    assert res_stable["overall_trend_status"] == "Stable"
    assert res_stable["is_persistent_degradation"] is False
    assert res_stable["preventive_maintenance"]["recommended"] is False

    # B. Test Gradual Deterioration (Signal decreasing gradually, latency creeping up, before condition becomes critical)
    # Telemetry starts normal (-78 dBm, 32 ms) and drifts to (-88 dBm, 65 ms) - still within normal/low RF territory
    gradual_records = [
        {"timestamp": f"2026-10-21T10:{i:02d}:00Z", "signal_strength": round(-78.0 - (i * 1.1), 2), "latency": round(32.0 + (i * 3.5), 2), "throughput": round(35.0 - (i * 1.5), 2), "packet_loss": round(0.2 + (i * 0.1), 2)}
        for i in range(10)
    ]
    res_gradual = engine.analyze_tower_telemetry("TWR-101", gradual_records)
    print("\nGradual deterioration status:", res_gradual["overall_trend_status"])
    print("Degrading metrics:", res_gradual["degrading_metrics"])
    print("Signal Delta:", res_gradual["metrics"]["signal_strength"]["delta"], "dBm | Slope:", res_gradual["metrics"]["signal_strength"]["slope_per_step"])
    print("Latency Delta:", res_gradual["metrics"]["latency"]["delta"], "ms | Slope:", res_gradual["metrics"]["latency"]["slope_per_step"])
    print("Risk Score:", res_gradual["risk_indicator"]["drift_risk_score"], f"({res_gradual['risk_indicator']['risk_band']})")
    print("Preventive Maintenance Recommended:", res_gradual["preventive_maintenance"]["recommended"])
    print("Recommendation Summary:", res_gradual["preventive_maintenance"]["summary"])
    print("Checklist Actions:", len(res_gradual["preventive_maintenance"]["action_items"]))

    assert res_gradual["has_gradual_deterioration"] is True
    assert res_gradual["is_persistent_degradation"] is True
    assert "Signal Strength (dBm)" in res_gradual["degrading_metrics"]
    assert "Latency (ms)" in res_gradual["degrading_metrics"]
    assert res_gradual["risk_indicator"]["drift_risk_score"] >= 50
    assert res_gradual["preventive_maintenance"]["recommended"] is True
    assert len(res_gradual["preventive_maintenance"]["action_items"]) >= 2
    assert res_gradual["risk_indicator"]["is_separate_from_rf"] is True
    assert "does not claim to predict" in res_gradual["risk_indicator"]["disclaimer"]

    print("\n=== Unit tests passed successfully! ===")

def test_api_endpoints():
    print("\n=== 2. TESTING TREND ANALYSIS API ENDPOINTS ===")
    base_url = "http://localhost:8000"

    # A. Test /api/trends (All towers summary)
    r = requests.get(f"{base_url}/api/trends?window=15", timeout=10)
    assert r.status_code == 200, f"/api/trends failed: {r.status_code}"
    data = r.json()
    print("Total towers analyzed:", data["total_towers_analyzed"])
    print("Trend summary:", data["summary"])
    assert data["total_towers_analyzed"] == 20
    assert "persistent_degradation_count" in data["summary"]
    assert "towers" in data and len(data["towers"]) == 20

    # B. Test /api/trends/{tower_id} (Specific tower deep dive)
    r = requests.get(f"{base_url}/api/trends/TWR-100?window=20", timeout=10)
    assert r.status_code == 200, f"/api/trends/TWR-100 failed: {r.status_code}"
    tower_trend = r.json()
    print("\nTWR-100 Trend Status:", tower_trend["overall_trend_status"])
    print("TWR-100 Drift Risk Score:", tower_trend["risk_indicator"]["drift_risk_score"])
    print("TWR-100 Chart Series Points:", len(tower_trend["chart_series"]))
    assert len(tower_trend["chart_series"]) > 0
    assert "metrics" in tower_trend
    assert "preventive_maintenance" in tower_trend

    # C. Test /api/towers includes trend columns
    r = requests.get(f"{base_url}/api/towers", timeout=10)
    assert r.status_code == 200
    towers = r.json()
    t0 = towers[0]
    print("\nTower 0 Trend fields:", {
        "id": t0["id"],
        "trend_status": t0.get("trend_status"),
        "trend_risk_score": t0.get("trend_risk_score"),
        "preventive_inspection_recommended": t0.get("preventive_inspection_recommended")
    })
    assert "trend_status" in t0
    assert "trend_risk_score" in t0
    assert "preventive_inspection_recommended" in t0

    # D. Test /api/simulation/step returns trend_analysis
    r = requests.post(f"{base_url}/api/simulation/step", timeout=10)
    assert r.status_code == 200
    step = r.json().get("step", {})
    trend_in_step = step.get("trend_analysis")
    print("\nSimulation Step Trend Analysis Block:", trend_in_step)
    assert trend_in_step is not None
    assert "overall_trend_status" in trend_in_step
    assert "drift_risk_score" in trend_in_step
    assert "preventive_inspection_recommended" in trend_in_step

    print("\n=== ALL HISTORICAL TREND ANALYSIS TESTS PASSED! ===")

if __name__ == "__main__":
    test_trend_engine_unit()
    if len(sys.argv) > 1 and sys.argv[1] == "--api":
        test_api_endpoints()
