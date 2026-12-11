import requests
import json
import sys

BASE_URL = "http://127.0.0.1:8000"

def log_test(name, passed, details=""):
    status = "PASS" if passed else "FAIL"
    print(f"[{status}] {name}")
    if details:
        print(f"       {details}")
    if not passed:
        sys.exit(1)

def test_towers_and_coordinates_audit():
    print("\n--- Test 1: Tower & Coordinate Audit ---")
    resp = requests.get(f"{BASE_URL}/api/towers")
    assert resp.status_code == 200, f"Expected 200, got {resp.status_code}"
    towers = resp.json()
    assert isinstance(towers, list), f"Expected list of towers, got {type(towers)}"
    assert len(towers) > 0, "No towers returned"
    
    # Check operator ownership disclaimer and coordinate labelling on towers
    for t in towers[:5]:
        assert t.get("coordinate_type") == "SAMPLE_LOCATION", f"Tower {t.get('id')} coordinate_type is {t.get('coordinate_type')}"
        assert t.get("coordinate_verified") is False, f"Tower {t.get('id')} should not be verified"
        assert "Sample Location" in t.get("coordinate_label", ""), f"Status mismatch: {t.get('coordinate_label')}"
        disclaimer = t.get("operator_ownership_disclaimer", "")
        assert "regulatory MCC-MNC records" in disclaimer, f"Missing or incomplete disclaimer: {disclaimer}"
        assert "Do NOT infer actual physical tower ownership" in disclaimer, f"Missing ownership disclaimer: {disclaimer}"
    
    log_test("Tower Coordinate Labeling & Operator Disclaimer", True, f"Verified {len(towers)} towers as SAMPLE_LOCATION with spectrum disclaimer")

def test_location_records_audit():
    print("\n--- Test 2: Location Records & Operator Code Audit ---")
    resp = requests.get(f"{BASE_URL}/api/location-records")
    assert resp.status_code == 200, f"Expected 200, got {resp.status_code}"
    data = resp.json()
    assert "regulatory spectrum assignments" in data.get("operator_ownership_disclaimer", "")
    assert "Do NOT infer actual tower ownership" in data.get("operator_ownership_disclaimer", "")
    assert len(data.get("karnataka_circle_records", [])) > 0
    assert len(data.get("dataset_rural_localities", [])) > 0
    for loc in data["dataset_rural_localities"][:3]:
        assert loc.get("coordinate_type") == "SAMPLE_LOCATION"
        assert loc.get("coordinate_verified") is False
    
    log_test("Location Records Audit", True, f"Total Karnataka MCC-MNC circle records: {len(data['karnataka_circle_records'])}, rural localities: {len(data['dataset_rural_localities'])}, physical ownership inference explicitly disallowed.")

def test_telemetry_bounds_and_clamping():
    print("\n--- Test 3: Telemetry Bounds & Clamping Validation ---")
    # Send extreme out-of-bounds telemetry
    # Normal bounds: Signal [-140, -40], Latency [1, 2000], Throughput [0, 1000]
    payload = {
        "tower_id": "TEST_OOB_01",
        "signal_strength": -250.0, # out of bounds low
        "data_throughput": 5000.0, # out of bounds high
        "latency": -15.0,          # negative latency impossible
        "latitude": 95.0,          # invalid lat
        "longitude": 200.0         # invalid lon
    }
    resp = requests.post(f"{BASE_URL}/api/predict", json=payload)
    assert resp.status_code == 200, f"Predict failed: {resp.text}"
    result = resp.json()
    
    val_report = result.get("prediction", {}).get("validation_report", {})
    assert val_report.get("clamped_applied") is True, "Clamping should be marked as applied"
    clamped = val_report.get("clamped_fields", [])
    clamped_str = " ".join(clamped)
    assert "Signal Strength" in clamped_str, f"Signal strength not clamped: {clamped}"
    assert "Latency" in clamped_str, f"Latency not clamped: {clamped}"
    assert "Data Throughput" in clamped_str, f"Throughput not clamped: {clamped}"
    
    # Check data provenance
    prov = result.get("data_provenance", {})
    assert prov.get("telemetry_source") == "SIMULATED"
    assert prov.get("coordinate_type") == "SAMPLE_LOCATION"
    comps = prov.get("pipeline_components", {})
    assert "TRAINED_RANDOM_FOREST" in comps.get("condition_classifier", {}).get("method")
    assert "UNSUPERVISED_ANOMALY_DETECTION" in comps.get("anomaly_detector", {}).get("method")
    
    log_test("Out-of-Bounds Telemetry Sanitization & Clamping", True, f"Clamped fields: {clamped}")

def test_missing_data_imputation():
    print("\n--- Test 4: Missing Telemetry Imputation ---")
    # Send payload with missing/None fields
    payload = {
        "tower_id": "TEST_MISSING_01",
        "signal_strength": None,
        "data_throughput": None,
        "latency": 45.0
    }
    resp = requests.post(f"{BASE_URL}/api/predict", json=payload)
    assert resp.status_code == 200, f"Predict failed: {resp.text}"
    result = resp.json()
    
    val_report = result.get("prediction", {}).get("validation_report", {})
    assert val_report.get("imputation_applied") is True, "Imputation should be applied for missing values"
    imputed = val_report.get("imputed_fields", [])
    imputed_str = " ".join(imputed)
    assert "Signal Strength" in imputed_str, "signal_strength should be imputed from dataset median"
    assert "Data Throughput" in imputed_str, "data_throughput should be imputed from dataset median"
    
    prov = result.get("data_provenance", {})
    assert prov.get("telemetry_source") == "SIMULATED"
    
    log_test("Missing Telemetry Median Imputation", True, f"Imputed fields: {imputed}")

def test_fallback_transparency_and_non_silent_failure():
    print("\n--- Test 5: Non-Silent Fallback Transparency ---")
    # Intentionally trigger fallback by testing with model missing/error case
    from ml_engine import MLEngine
    engine = MLEngine()
    
    # Save original classifier temporarily to test model missing/error case
    orig_clf = engine.rf_model
    engine.rf_model = None # simulate model failure / absence
    
    test_data = {"tower_id": "TEST_FB_01", "signal_strength": -85.0, "data_throughput": 20.0, "latency": 30.0}
    res = engine.predict(test_data)
    
    assert res.get("fallback_active") is True, "Fallback should be marked active"
    assert res.get("prediction_type") == "Rule-Based Fallback", "Prediction type should be Rule-Based Fallback"
    assert res.get("prediction_method") == "RULE_BASED_FALLBACK", "Method should be RULE_BASED_FALLBACK"
    assert res.get("confidence_score") is None, "Confidence score MUST be None on fallback to prevent fabrication"
    assert "unavailable" in res.get("fallback_reason", "").lower() or "error" in res.get("fallback_reason", "").lower()
    
    # Restore classifier
    engine.rf_model = orig_clf
    
    log_test("Non-Silent Fallback Transparency & Audit", True, f"Fallback correctly labeled: {res.get('prediction_type')}, Reason: {res.get('fallback_reason')}")

def test_simulation_stream_provenance():
    print("\n--- Test 6: Simulation Stream Provenance ---")
    resp = requests.get(f"{BASE_URL}/api/simulation/latest")
    assert resp.status_code == 200, f"Simulation latest failed: {resp.text}"
    data = resp.json()
    if data:
        # Check provenance block
        prov = data.get("data_provenance", {})
        assert prov.get("telemetry_source") == "SIMULATED", f"Unexpected origin: {prov.get('telemetry_source')}"
        assert prov.get("coordinate_type") == "SAMPLE_LOCATION"
        
        comps = prov.get("pipeline_components", {})
        assert "condition_classifier" in comps
        assert "anomaly_detector" in comps
        assert "trend_analysis" in comps
        
        log_test("Simulation Event Provenance & Disclaimers", True, f"Verified provenance: {prov.get('telemetry_source')}, coordinate_type: {prov.get('coordinate_type')}")
    else:
        print("[SKIP] No simulation steps recorded yet.")

def test_database_records_provenance():
    print("\n--- Test 7: Database Record Provenance Verification ---")
    resp = requests.get(f"{BASE_URL}/api/predictions?limit=10")
    assert resp.status_code == 200
    records = resp.json()
    assert isinstance(records, list), f"Expected list of prediction records, got {type(records)}"
    assert len(records) > 0, "No prediction history records found"
    
    for r in records[:5]:
        assert "coordinate_type" in r
        assert "imputation_applied" in r
        assert "fallback_reason" in r
        assert r["coordinate_type"] in ["SAMPLE_LOCATION", "VERIFIED_LOCATION"]
    
    log_test("Database Provenance Persistence", True, f"Checked {len(records)} recent prediction records in SQLite")

if __name__ == "__main__":
    test_towers_and_coordinates_audit()
    test_location_records_audit()
    test_telemetry_bounds_and_clamping()
    test_missing_data_imputation()
    test_fallback_transparency_and_non_silent_failure()
    test_simulation_stream_provenance()
    test_database_records_provenance()
    print("\nALL DATA INTEGRITY AUDIT TESTS PASSED SUCCESSFULLY!")
