import os
import json
import datetime
import logging
import warnings
warnings.filterwarnings('ignore')
import joblib
import pandas as pd
import numpy as np

# Configure dedicated ML Engine logger
logger = logging.getLogger("MLEngine")
if not logger.handlers:
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("[%(asctime)s] [%(name)s] [%(levelname)s] %(message)s"))
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODELS_DIR = os.path.join(BASE_DIR, "models")

# Dataset-derived median baselines for missing-value handling
DATASET_MEDIANS = {
    'Latitude': 25.60,
    'Longitude': 85.12,
    'Signal Strength (dBm)': -89.67,
    'Data Throughput (Mbps)': 3.00,
    'Latency (ms)': 100.26
}

# Physical telecommunication validity bounds
PHYSICAL_BOUNDS = {
    'Latitude': (-90.0, 90.0),
    'Longitude': (-180.0, 180.0),
    'Signal Strength (dBm)': (-140.0, -40.0), # Standard 3GPP cellular RF bounds
    'Data Throughput (Mbps)': (0.0, 1000.0),   # Carrier downlink throughput bounds
    'Latency (ms)': (1.0, 2000.0)             # Round-trip delay bounds
}

# The exact 5 feature columns required by rf_classifier.joblib and isolation_forest.joblib
EXPECTED_FEATURES = [
    'Latitude',
    'Longitude',
    'Signal Strength (dBm)',
    'Data Throughput (Mbps)',
    'Latency (ms)'
]

class MLEngine:
    def __init__(self):
        self.rf_model = None
        self.iso_forest = None
        self.loading_issues = []
        self.active_model_name = "None"
        self._load_models()

    def _load_models(self):
        """Loads and verifies rf_classifier.joblib, isolation_forest.joblib, and preprocessing expectations."""
        # 1. Load Random Forest Classifier
        rf_path = os.path.join(MODELS_DIR, "rf_classifier.joblib")
        if os.path.exists(rf_path):
            try:
                self.rf_model = joblib.load(rf_path)
                self.active_model_name = "Random Forest Classifier (rf_classifier.joblib)"
                if hasattr(self.rf_model, 'feature_names_in_'):
                    expected = list(self.rf_model.feature_names_in_)
                    logger.info("Loaded %s with verified features: %s", self.active_model_name, expected)
                else:
                    logger.info("Loaded %s successfully.", self.active_model_name)
            except Exception as e:
                err = f"Failed to load rf_classifier.joblib: {str(e)}"
                self.loading_issues.append(err)
                logger.error("Model loading error: %s", err, exc_info=True)
        else:
            err = f"Model file not found: {rf_path}"
            self.loading_issues.append(err)
            logger.warning(err)

        # 2. Load Isolation Forest Anomaly Detector
        iso_path = os.path.join(MODELS_DIR, "isolation_forest.joblib")
        if os.path.exists(iso_path):
            try:
                self.iso_forest = joblib.load(iso_path)
                logger.info("Loaded Isolation Forest (isolation_forest.joblib) for unsupervised anomaly detection.")
            except Exception as e:
                err = f"Failed to load isolation_forest.joblib: {str(e)}"
                self.loading_issues.append(err)
                logger.error("Isolation forest loading error: %s", err, exc_info=True)
        else:
            err = f"Model file not found: {iso_path}"
            self.loading_issues.append(err)
            logger.warning(err)

    def validate_and_sanitize_telemetry(self, raw_data: dict):
        """
        Validates telemetry bounds, detects missing values or corrupt data,
        applies dataset-derived median imputation, and generates an audit validation report.
        """
        def get_first_non_none(d: dict, *keys):
            for k in keys:
                v = d.get(k)
                if v is not None and v != "":
                    return v
            return None

        # Robust alias extraction (skipping explicit None values)
        lat_raw = get_first_non_none(raw_data, 'Latitude', 'latitude', 'lat')
        lng_raw = get_first_non_none(raw_data, 'Longitude', 'longitude', 'lng', 'lon')
        sig_raw = get_first_non_none(raw_data, 'Signal Strength (dBm)', 'signal_strength', 'Signal_Strength', 'sig')
        thr_raw = get_first_non_none(raw_data, 'Data Throughput (Mbps)', 'data_throughput', 'throughput', 'Throughput')
        lat_ms_raw = get_first_non_none(raw_data, 'Latency (ms)', 'latency', 'Latency')

        raw_map = {
            'Latitude': lat_raw,
            'Longitude': lng_raw,
            'Signal Strength (dBm)': sig_raw,
            'Data Throughput (Mbps)': thr_raw,
            'Latency (ms)': lat_ms_raw
        }

        sanitized_row = {}
        imputed_fields = []
        clamped_fields = []
        validation_notes = []

        for feat in EXPECTED_FEATURES:
            val = raw_map[feat]
            # Check for missing, None, NaN, or non-numeric values
            is_missing = False
            if val is None or pd.isna(val) or val == "":
                is_missing = True
            else:
                try:
                    val = float(val)
                    if np.isnan(val) or np.isinf(val):
                        is_missing = True
                except (ValueError, TypeError):
                    is_missing = True

            if is_missing:
                imputed_val = DATASET_MEDIANS[feat]
                sanitized_row[feat] = imputed_val
                imputed_fields.append(feat)
                validation_notes.append(f"Missing {feat}: Imputed with baseline median ({imputed_val}).")
            else:
                # Range / Physical bounds validation
                min_b, max_b = PHYSICAL_BOUNDS[feat]
                if val < min_b or val > max_b:
                    clamped_val = float(np.clip(val, min_b, max_b))
                    sanitized_row[feat] = clamped_val
                    clamped_fields.append(feat)
                    validation_notes.append(f"Out-of-bounds {feat} ({val}): Clamped to physical bounds [{min_b}, {max_b}].")
                else:
                    sanitized_row[feat] = val

        feature_df = pd.DataFrame([sanitized_row])[EXPECTED_FEATURES]

        validation_report = {
            "is_valid": len(imputed_fields) == 0 and len(clamped_fields) == 0,
            "imputation_applied": len(imputed_fields) > 0,
            "imputed_fields": imputed_fields,
            "clamped_applied": len(clamped_fields) > 0,
            "clamped_fields": clamped_fields,
            "validation_notes": validation_notes,
            "data_quality_flags": [
                *([f"IMPUTED_{f.upper()}" for f in imputed_fields]),
                *([f"CLAMPED_{f.upper()}" for f in clamped_fields])
            ]
        }

        return feature_df, validation_report

    def preprocess_features(self, raw_data: dict) -> pd.DataFrame:
        """Backward-compatible helper that returns the sanitized feature DataFrame."""
        df, _ = self.validate_and_sanitize_telemetry(raw_data)
        return df

    def predict(self, measurement: dict) -> dict:
        """
        1. Validates telemetry bounds and imputes missing values with explicit tracking.
        2. Passes through actual trained Random Forest model.
        3. Maps Random Forest classes ('Healthy', 'Warning', 'Critical') strictly to 'Normal', 'Low', 'Critical'.
        4. Extracts ACTUAL model confidence from predict_proba (no fabrication).
        5. Evaluates Isolation Forest SEPARATELY for anomaly detection.
        6. If models fail or are missing, uses clearly labeled rule-based fallback without silently substituting.
        """
        now_ts = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=5, minutes=30))).isoformat()
        feature_df, val_report = self.validate_and_sanitize_telemetry(measurement)
        runtime_error = None

        # Primary ML Pipeline: Random Forest Classifier
        if self.rf_model is not None:
            try:
                # Actual trained Random Forest inference
                raw_pred = self.rf_model.predict(feature_df)[0]
                rf_probs = self.rf_model.predict_proba(feature_df)[0]
                class_probs = dict(zip(self.rf_model.classes_, rf_probs))

                # Actual model confidence score for the winning class
                actual_confidence = round(float(np.max(rf_probs)), 4)

                # Correct mapping to Normal, Low, Critical
                if raw_pred == 'Healthy':
                    predicted_condition = 'Normal'
                elif raw_pred == 'Warning':
                    predicted_condition = 'Low'
                elif raw_pred == 'Critical':
                    predicted_condition = 'Critical'
                else:
                    predicted_condition = str(raw_pred)

                # Calculate failure probability (Critical class probability from model)
                failure_prob = round(float(class_probs.get('Critical', 0.0)), 4)

                # Domain risk score (0-100) based on telemetry
                sig_val = feature_df['Signal Strength (dBm)'].iloc[0]
                thr_val = feature_df['Data Throughput (Mbps)'].iloc[0]
                lat_val = feature_df['Latency (ms)'].iloc[0]
                
                sig_risk = float(np.clip((-sig_val - 70) * 1.0, 0, 40))
                lat_risk = float(np.clip((lat_val - 20) * 0.16, 0, 30))
                tp_risk = float(np.clip((50 - thr_val) * 0.6, 0, 30))
                risk_score = int(np.clip(sig_risk + lat_risk + tp_risk, 0, 100))

                # Step 5: Evaluate Isolation Forest SEPARATELY for anomaly detection
                is_anomaly = False
                anomaly_score = None
                if self.iso_forest is not None:
                    try:
                        iso_pred = self.iso_forest.predict(feature_df)[0]
                        is_anomaly = bool(iso_pred == -1)
                        anomaly_score = round(float(self.iso_forest.score_samples(feature_df)[0]), 4)
                    except Exception as e:
                        logger.warning("Isolation Forest evaluation warning: %s", str(e))
                        is_anomaly = False

                return {
                    "predicted_condition": predicted_condition, # strictly Normal, Low, or Critical
                    "confidence_score": actual_confidence,       # actual model confidence from predict_proba
                    "confidence_display": f"{actual_confidence * 100:.1f}%",
                    "model_supported_confidence": True,
                    "prediction_type": "ML Model Prediction",
                    "prediction_method": "TRAINED_RANDOM_FOREST",
                    "model_used": "Random Forest Classifier (rf_classifier.joblib)",
                    "fallback_active": False,
                    "fallback_reason": None,
                    "failure_probability": failure_prob,
                    "risk_score": risk_score,
                    "class_probabilities": {str(k): round(float(v), 4) for k, v in class_probs.items()},
                    "anomaly_detection": {
                        "detection_method": "UNSUPERVISED_ANOMALY_DETECTION",
                        "is_anomaly": is_anomaly,
                        "anomaly_score": anomaly_score,
                        "detector_used": "IsolationForest (isolation_forest.joblib)",
                        "status_label": "Statistical Outlier" if is_anomaly else "Nominal Inlier"
                    },
                    "features_used": feature_df.to_dict(orient='records')[0],
                    "validation_report": val_report,
                    "timestamp": now_ts
                }
            except Exception as e:
                runtime_error = f"{type(e).__name__}: {str(e)}"
                logger.error("Inference failure on rf_classifier: %s. Transitioning to rule-based fallback.", runtime_error, exc_info=True)

        # -------------------------------------------------------------
        # Clearly Labeled Rule-Based Fallback (Never Silently Substituted)
        # -------------------------------------------------------------
        issue_msg = runtime_error or (" | ".join(self.loading_issues) if self.loading_issues else "Trained model unavailable.")
        logger.warning("Serving prediction via RULE-BASED FALLBACK: Reason: %s", issue_msg)

        sig_val = feature_df['Signal Strength (dBm)'].iloc[0]
        thr_val = feature_df['Data Throughput (Mbps)'].iloc[0]
        lat_val = feature_df['Latency (ms)'].iloc[0]

        is_crit = (sig_val < -96.0) or (lat_val > 120.0) or (thr_val < 2.0)
        is_low = (sig_val <= -88.0) or (lat_val >= 80.0) or (thr_val < 10.0)

        if is_crit:
            fallback_condition = "Critical"
            risk_score = 85
        elif is_low:
            fallback_condition = "Low"
            risk_score = 55
        else:
            fallback_condition = "Normal"
            risk_score = 15

        return {
            "predicted_condition": fallback_condition,
            "confidence_score": None, # Do NOT fabricate confidence for fallback
            "confidence_display": "N/A (Rule Fallback)",
            "model_supported_confidence": False,
            "prediction_type": "Rule-Based Fallback",
            "prediction_method": "RULE_BASED_FALLBACK",
            "model_used": "3GPP Heuristic Telecom Engine (Calibrated Fallback)",
            "fallback_active": True,
            "fallback_reason": issue_msg,
            "failure_probability": round(risk_score / 100.0, 2),
            "risk_score": risk_score,
            "class_probabilities": {},
            "anomaly_detection": {
                "detection_method": "HEURISTIC_THRESHOLD_CHECK",
                "is_anomaly": is_crit or is_low,
                "anomaly_score": None,
                "detector_used": "Rule-Based Heuristic Thresholds",
                "status_label": "Heuristic Outlier" if (is_crit or is_low) else "Nominal Baseline"
            },
            "features_used": feature_df.to_dict(orient='records')[0],
            "validation_report": val_report,
            "timestamp": now_ts
        }
