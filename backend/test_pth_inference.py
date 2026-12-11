import os
import json
import joblib
import pandas as pd
import torch
import torch.nn as nn

# Reconstruct TelemetryPredictorMLP exactly from train.py
class TelemetryPredictorMLP(nn.Module):
    def __init__(self, input_dim=22):
        super(TelemetryPredictorMLP, self).__init__()
        self.shared = nn.Sequential(
            nn.Linear(input_dim, 128),
            nn.ReLU(),
            nn.Dropout(0.3),
            nn.Linear(128, 64),
            nn.ReLU(),
            nn.Dropout(0.3)
        )
        self.failure_head = nn.Sequential(
            nn.Linear(64, 32),
            nn.ReLU(),
            nn.Linear(32, 1),
            nn.Sigmoid()
        )
        self.anomaly_head = nn.Sequential(
            nn.Linear(64, 32),
            nn.ReLU(),
            nn.Linear(32, 1),
            nn.Sigmoid()
        )
        
    def forward(self, x):
        shared_features = self.shared(x)
        failure_prob = self.failure_head(shared_features)
        anomaly_prob = self.anomaly_head(shared_features)
        return torch.cat([failure_prob, anomaly_prob], dim=1)

def run_tests():
    print("=== TESTING telemetry_predictor_model.pth WITH VALID TELEMETRY ===")
    
    BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    model_path = os.path.join(BASE_DIR, "models", "telemetry_predictor_model.pth")
    feature_names_path = os.path.join(BASE_DIR, "models", "feature_names.json")
    scaler_path = os.path.join(BASE_DIR, "models", "scaler.joblib")
    csv_path = os.path.join(BASE_DIR, "data", "Dataset", "Rural_Telemetry_Comprehensive.csv")

    # 1. Check file existence
    print(f"Model path exists: {os.path.exists(model_path)} ({os.path.getsize(model_path)} bytes)")
    print(f"Feature names exists: {os.path.exists(feature_names_path)}")
    print(f"Scaler path exists: {os.path.exists(scaler_path)}")
    print(f"CSV dataset exists: {os.path.exists(csv_path)}")

    # 2. Load feature names & scaler
    with open(feature_names_path, "r") as f:
        feature_names = json.load(f)
    print(f"Expected features ({len(feature_names)}): {feature_names}")

    scaler = joblib.load(scaler_path)
    print(f"Loaded Scaler: n_features_in_ = {scaler.n_features_in_}")

    # 3. Load Model
    model = TelemetryPredictorMLP(input_dim=len(feature_names))
    state_dict = torch.load(model_path, map_location="cpu")
    model.load_state_dict(state_dict)
    model.eval()
    print("Loaded weights successfully into TelemetryPredictorMLP.")

    # 4. Test on actual rows from Rural_Telemetry_Comprehensive.csv
    df = pd.read_csv(csv_path)
    print(f"\nLoaded {len(df)} rows from Rural_Telemetry_Comprehensive.csv.")

    # Preprocess a sample of 5 rows
    sample_df = df.head(5).copy()
    
    # Process categorical one-hot encoding exactly as train.py
    drop_cols = ['Village_ID', 'Village_Name', 'District', 'State', 
                 'Latitude', 'Longitude', 'Tower_ID', 'Timestamp']
    target_cols = ['Failure_Label', 'Anomaly_Label']
    
    feat_df = sample_df.drop(columns=[c for c in drop_cols + target_cols if c in sample_df.columns])
    feat_df = pd.get_dummies(feat_df, columns=['Network_Type', 'Weather'], drop_first=False)
    
    # Reindex columns to match feature_names exactly (fill 0 for missing dummy categories)
    feat_df = feat_df.reindex(columns=feature_names, fill_value=0)
    
    X_scaled = scaler.transform(feat_df.values)
    X_tensor = torch.tensor(X_scaled, dtype=torch.float32)

    with torch.no_grad():
        preds = model(X_tensor)

    print("\n--- Inference Results on 5 Authentic Dataset Rows ---")
    for i in range(len(sample_df)):
        tower = sample_df.iloc[i].get('Tower_ID', f'Row-{i}')
        village = sample_df.iloc[i].get('Village_Name', 'Rural Locality')
        actual_failure = sample_df.iloc[i].get('Failure_Label', 'N/A')
        actual_anomaly = sample_df.iloc[i].get('Anomaly_Label', 'N/A')
        pred_failure_prob = preds[i, 0].item()
        pred_anomaly_prob = preds[i, 1].item()

        print(f"Row {i+1} [{tower} - {village}]:")
        print(f"  Predicted Failure Probability : {pred_failure_prob:.4f} (Actual: {actual_failure})")
        print(f"  Predicted Anomaly Probability : {pred_anomaly_prob:.4f} (Actual: {actual_anomaly})")

    print("\nInference test on valid telemetry succeeded!")

if __name__ == "__main__":
    run_tests()
