import joblib
import pandas as pd
import numpy as np
import os
import json

MODEL_DIR = r"g:\Rural Connectivity\models"
MODEL_PATH = os.path.join(MODEL_DIR, "best_model.joblib")
PIPELINE_PATH = os.path.join(MODEL_DIR, "preprocessor_pipeline.joblib")

class PredictiveNetworkEngine:
    def __init__(self):
        if not os.path.exists(MODEL_PATH) or not os.path.exists(PIPELINE_PATH):
            raise FileNotFoundError("Trained model or preprocessor pipeline not found. Run eda_and_train.py first.")
            
        self.model = joblib.load(MODEL_PATH)
        self.pipeline = joblib.load(PIPELINE_PATH)
        self.scaler = self.pipeline['scaler']
        self.encoders = self.pipeline['encoders']
        self.model_name = self.pipeline['best_model_name']
        self.feature_cols = self.encoders['feature_cols']
        self.class_map = {0: 'Healthy/Normal', 1: 'Warning', 2: 'Critical'}

    def predict(self, sample_data: dict) -> dict:
        """
        Input sample_data format:
        {
            "locality": "Anisabad",
            "latitude": 25.5991,
            "longitude": 85.1373,
            "signal_strength": -96.5,
            "signal_quality": 0.0,
            "throughput": 1.5,
            "latency": 135.0,
            "network_type": "4G",
            "hour": 14,
            "day_of_week": 2
        }
        """
        try:
            locality_enc = self.encoders['le_locality'].transform([sample_data.get('locality', 'Anisabad')])[0]
        except Exception:
            locality_enc = 0
            
        try:
            network_enc = self.encoders['le_network'].transform([sample_data.get('network_type', '4G')])[0]
        except Exception:
            network_enc = 0
            
        feature_df = pd.DataFrame([{
            'Latitude': sample_data.get('latitude', 25.5),
            'Longitude': sample_data.get('longitude', 85.1),
            'Signal Strength (dBm)': sample_data.get('signal_strength', -85.0),
            'Signal Quality (%)': sample_data.get('signal_quality', 0.0),
            'Data Throughput (Mbps)': sample_data.get('throughput', 10.0),
            'Latency (ms)': sample_data.get('latency', 45.0),
            'Network_Type_Encoded': network_enc,
            'Locality_Encoded': locality_enc,
            'Hour': sample_data.get('hour', 12),
            'DayOfWeek': sample_data.get('day_of_week', 1)
        }])[self.feature_cols]
        
        if "Logistic Regression" in self.model_name:
            feature_scaled = self.scaler.transform(feature_df)
            pred_class = self.model.predict(feature_scaled)[0]
            probabilities = self.model.predict_proba(feature_scaled)[0]
        else:
            pred_class = self.model.predict(feature_df)[0]
            probabilities = self.model.predict_proba(feature_df)[0]
            
        predicted_condition = self.class_map[pred_class]
        failure_prob = float(probabilities[2]) # Probability of Critical class
        
        signal = sample_data.get('signal_strength', -85.0)
        latency = sample_data.get('latency', 45.0)
        throughput = sample_data.get('throughput', 10.0)
        
        sig_risk = min(max((-signal - 70) * 1.0, 0), 40)
        lat_risk = min(max((latency - 20) * 0.16, 0), 30)
        tp_risk = min(max((50 - throughput) * 0.6, 0), 30)
        
        risk_score = int(np.clip(sig_risk + lat_risk + tp_risk, 0, 100))
        
        if risk_score <= 30:
            risk_level = "Low"
        elif risk_score <= 65:
            risk_level = "Medium"
        elif risk_score <= 85:
            risk_level = "High"
        else:
            risk_level = "Critical"
            
        return {
            "locality": sample_data.get('locality', 'Unknown'),
            "predicted_network_condition": predicted_condition,
            "failure_probability": round(failure_prob, 4),
            "risk_score": risk_score,
            "risk_level": risk_level,
            "class_probabilities": {
                "Healthy": round(float(probabilities[0]), 4),
                "Warning": round(float(probabilities[1]), 4),
                "Critical": round(float(probabilities[2]), 4)
            },
            "best_model_used": self.model_name
        }

if __name__ == "__main__":
    print("Testing Predictive Network Engine on sample metric...")
    engine = PredictiveNetworkEngine()
    
    test_sample = {
        "locality": "Anisabad",
        "latitude": 25.5991,
        "longitude": 85.1373,
        "signal_strength": -98.2,
        "signal_quality": 0.0,
        "throughput": 1.2,
        "latency": 145.0,
        "network_type": "4G",
        "hour": 14,
        "day_of_week": 2
    }
    
    res = engine.predict(test_sample)
    print("\nInference Output:")
    print(json.dumps(res, indent=4))
