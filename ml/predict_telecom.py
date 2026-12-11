import joblib
import pandas as pd
import numpy as np
import os
import json

MODEL_DIR = r"g:\Rural Connectivity\models"
MODEL_PATH = os.path.join(MODEL_DIR, "best_telecom_model.joblib")
PIPELINE_PATH = os.path.join(MODEL_DIR, "telecom_preprocessor.joblib")

class TelecomPredictiveEngine:
    def __init__(self):
        if not os.path.exists(MODEL_PATH) or not os.path.exists(PIPELINE_PATH):
            raise FileNotFoundError("Trained telecom model or pipeline not found. Run eda_and_train_telecom.py first.")
            
        self.model = joblib.load(MODEL_PATH)
        self.pipeline = joblib.load(PIPELINE_PATH)
        self.scaler = self.pipeline['scaler']
        self.encoders = self.pipeline['encoders']
        self.model_name = self.pipeline['best_model_name']
        self.feature_cols = self.encoders['feature_cols']

    def predict(self, sample_data: dict) -> dict:
        """
        Input sample_data format:
        {
            "tower_id": 1,
            "users_connected": 850,
            "download_speed": 12.5,
            "upload_speed": 45.2,
            "latency": 185.0,
            "weather": "Rain",
            "hour": 14,
            "day_of_week": 2
        }
        """
        try:
            weather_enc = self.encoders['le_weather'].transform([sample_data.get('weather', 'Clear')])[0]
        except Exception:
            weather_enc = 0
            
        feature_df = pd.DataFrame([{
            'tower_id': sample_data.get('tower_id', 1),
            'users_connected': sample_data.get('users_connected', 100),
            'download_speed': sample_data.get('download_speed', 50.0),
            'upload_speed': sample_data.get('upload_speed', 20.0),
            'latency': sample_data.get('latency', 40.0),
            'weather_encoded': weather_enc,
            'hour': sample_data.get('hour', 12),
            'day_of_week': sample_data.get('day_of_week', 1)
        }])[self.feature_cols]
        
        if "Logistic Regression" in self.model_name:
            feature_scaled = self.scaler.transform(feature_df)
            pred_class = self.model.predict(feature_scaled)[0]
            probability = self.model.predict_proba(feature_scaled)[0][1]
        else:
            pred_class = self.model.predict(feature_df)[0]
            probability = self.model.predict_proba(feature_df)[0][1]
            
        predicted_condition = "Congested/Critical" if pred_class == 1 else "Normal"
        
        return {
            "tower_id": sample_data.get('tower_id', 1),
            "predicted_condition": predicted_condition,
            "congestion_probability": round(float(probability), 4),
            "best_model_used": self.model_name
        }

if __name__ == "__main__":
    print("Testing Telecom Predictive Engine on sample metric...")
    engine = TelecomPredictiveEngine()
    
    test_sample = {
        "tower_id": 1,
        "users_connected": 890,
        "download_speed": 11.17,
        "upload_speed": 47.49,
        "latency": 193.47,
        "weather": "Rain",
        "hour": 7,
        "day_of_week": 2
    }
    
    res = engine.predict(test_sample)
    print("\nInference Output:")
    print(json.dumps(res, indent=4))
