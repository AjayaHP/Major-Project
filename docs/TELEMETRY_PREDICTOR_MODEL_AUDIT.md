# Technical Audit & Compatibility Report: `telemetry_predictor_model.pth`

**Date of Audit**: October 21, 2026  
**Artifact Paths**: 
- `g:\Rural Connectivity\telemetry_predictor_model.pth` (67,139 bytes)
- `g:\Rural Connectivity\models\telemetry_predictor_model.pth` (67,139 bytes)

---

## 1. Executive Summary

| Audit Item | Result | Details |
| :--- | :--- | :--- |
| **Is it currently used in the active project?** | **No** | Neither `backend/ml_engine.py`, `backend/main.py`, nor `backend/simulation.py` loads or references it. |
| **Saved weights integrity** | **100% Match** | All 12 weight and bias tensors in the state dict match the `TelemetryPredictorMLP` class in `train.py`. |
| **Input Feature Requirement** | **22 Features** | Requires low-level radio metrics (`RSRP`, `RSRQ`, `RSSI`, `SNR`, `Download_Speed`, `Upload_Speed`, `Availability`, `Downtime`) plus 8 one-hot dummies. |
| **Training Objective** | **Dual Binary Classification** | Outputs `[Failure_Probability, Anomaly_Probability]` in range $[0.0, 1.0]$. Does NOT classify `Normal`, `Low`, `Critical`. |
| **Suitability for Active Pipeline** | **Incompatible** | Active pipeline uses 5 features and requires 3-tier condition classification (`Normal`, `Low`, `Critical`). |
| **Action Taken** | **Preserved Unchanged** | File preserved; `rf_classifier.joblib` and `isolation_forest.joblib` retained as the operational pipeline. |

---

## 2. Model Architecture & Layer Specifications

The model is defined in `train.py` (lines 67–100) as `TelemetryPredictorMLP`:

```python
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
```

### Weight & Tensor Inspection

Inspecting the PyTorch state dictionary using `torch.load(..., map_location='cpu')`:

| Layer Name | Tensor Shape | Parameters | Function |
| :--- | :--- | :--- | :--- |
| `shared.0.weight` | `[128, 22]` | 2,816 | Input projection (22 features $\to$ 128 hidden) |
| `shared.0.bias` | `[128]` | 128 | Bias for first hidden layer |
| `shared.3.weight` | `[64, 128]` | 8,192 | Hidden feature extraction (128 $\to$ 64) |
| `shared.3.bias` | `[64]` | 64 | Bias for second hidden layer |
| `failure_head.0.weight` | `[32, 64]` | 2,048 | Task 1: Failure intermediate projection |
| `failure_head.0.bias` | `[32]` | 32 | Bias for failure intermediate layer |
| `failure_head.2.weight` | `[1, 32]` | 32 | Task 1: Failure output logit |
| `failure_head.2.bias` | `[1]` | 1 | Bias for failure output |
| `anomaly_head.0.weight` | `[32, 64]` | 2,048 | Task 2: Anomaly intermediate projection |
| `anomaly_head.0.bias` | `[32]` | 32 | Bias for anomaly intermediate layer |
| `anomaly_head.2.weight` | `[1, 32]` | 32 | Task 2: Anomaly output logit |
| `anomaly_head.2.bias` | `[1]` | 1 | Bias for anomaly output |
| **Total Parameters** | — | **15,426** | **Float32 PyTorch Weights** |

---

## 3. Input Features & Preprocessing Requirements

The model requires 22 input features as stored in `models/feature_names.json`:

```json
[
  "Signal_Strength", "RSRP", "RSRQ", "RSSI", "SNR",
  "Latency", "Download_Speed", "Upload_Speed", "Throughput", "Packet_Loss",
  "Users_Connected", "Congestion", "Availability", "Downtime",
  "Network_Type_3G", "Network_Type_4G", "Network_Type_5G", "Network_Type_LTE",
  "Weather_Clear", "Weather_Cloudy", "Weather_Rain", "Weather_Storm"
]
```

### Required Preprocessing:
1. **Drop Metadata**: Columns `Village_ID`, `Village_Name`, `District`, `State`, `Latitude`, `Longitude`, `Tower_ID`, and `Timestamp` must be dropped.
2. **One-Hot Encoding**: `Network_Type` (3G, 4G, 5G, LTE) and `Weather` (Clear, Cloudy, Rain, Storm) must be one-hot encoded with `drop_first=False`.
3. **StandardScaler**: Must be normalized using `models/scaler.joblib` (`StandardScaler` fitted on 22 features, `n_features_in_ = 22`).

---

## 4. Codebase Reference Map

- **Where it is defined & trained**: `train.py` (lines 67–168).
- **Where its artifacts are saved**: `models/telemetry_predictor_model.pth` and `models/scaler.joblib`.
- **Where it is called in backend**: **Nowhere**. `backend/ml_engine.py` only imports `joblib` and loads `rf_classifier.joblib` and `isolation_forest.joblib`.

---

## 5. Verification: Inference Test with Authentic Telemetry

Tested via `backend/test_pth_inference.py` using authentic rows from `data/Dataset/Rural_Telemetry_Comprehensive.csv`:

```
--- Inference Results on 5 Authentic Dataset Rows ---
Row 1 [TWR-43 - Phulwari Sharif]:
  Predicted Failure Probability : 0.9582  (Actual Ground Truth Failure: 1)
  Predicted Anomaly Probability : 0.0263  (Actual Ground Truth Anomaly: 0)

Row 2 [TWR-11 - Anisabad]:
  Predicted Failure Probability : 0.9482  (Actual Ground Truth Failure: 1)
  Predicted Anomaly Probability : 0.0142  (Actual Ground Truth Anomaly: 0)

Row 3 [TWR-21 - Bankipore]:
  Predicted Failure Probability : 0.3144  (Actual Ground Truth Failure: 1)
  Predicted Anomaly Probability : 0.9220  (Actual Ground Truth Anomaly: 1)

Row 4 [TWR-33 - Phulwari Sharif]:
  Predicted Failure Probability : 0.9571  (Actual Ground Truth Failure: 1)
  Predicted Anomaly Probability : 0.9533  (Actual Ground Truth Anomaly: 1)

Row 5 [TWR-49 - Anisabad]:
  Predicted Failure Probability : 0.1111  (Actual Ground Truth Failure: 0)
  Predicted Anomaly Probability : 0.9535  (Actual Ground Truth Anomaly: 1)
```

Inference executed with 100% numerical stability and zero runtime errors.

---

## 6. Pipeline Incompatibility & Final Determination

| Dimension | Active Operational Pipeline | `telemetry_predictor_model.pth` |
| :--- | :--- | :--- |
| **Model Type** | Random Forest (`rf_classifier.joblib`) | PyTorch Multi-Task MLP (`.pth`) |
| **Input Shape** | 5 features (`Lat`, `Lng`, `Signal`, `Throughput`, `Latency`) | 22 features (`RSRP`, `RSRQ`, `RSSI`, `SNR`, speeds, downtime, etc.) |
| **Output Type** | 3 categorical tiers (`Normal`, `Low`, `Critical`) | 2 continuous probabilities (`Failure_Prob`, `Anomaly_Prob`) |
| **Scaler** | `preprocessor_pipeline.joblib` (5 features) | `models/scaler.joblib` (22 features) |
| **Live Stream Fit** | Fits 5-second simulated telemetry | Missing 17 required radio sub-metrics |

### Final Conclusion:
1. **Preserve `telemetry_predictor_model.pth`**: The model file and companion scaler `models/scaler.joblib` remain safely preserved.
2. **Do Not Replace Random Forest**: The active prediction pipeline requires 3-class condition classification (`Normal`, `Low`, `Critical`) from 5 core telemetry parameters. Substituting `telemetry_predictor_model.pth` would break the real-time simulation stream, dashboard status badges, and incident management SLAs.
