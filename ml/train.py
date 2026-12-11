import pandas as pd
import numpy as np
import os
import joblib
from sklearn.ensemble import RandomForestClassifier, IsolationForest
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score, classification_report, f1_score

# Paths
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data", "Dataset")
SIGNAL_METRICS_PATH = os.path.join(DATA_DIR, "signal_metrics.csv")
RURAL_TELEMETRY_PATH = os.path.join(DATA_DIR, "Rural_Telemetry_Comprehensive.csv")
MODEL_DIR = os.path.join(BASE_DIR, "models")
os.makedirs(MODEL_DIR, exist_ok=True)

def load_all_active_telemetry():
    """Load and unify all active telemetry datasets currently in use from data/Dataset directory.
    - signal_metrics.csv (16,829 authentic locality telemetry measurements)
    - Rural_Telemetry_Comprehensive.csv (10,000 rural village telemetry records)
    """
    records = []
    
    # 1. Primary Signal Metrics dataset
    if os.path.exists(SIGNAL_METRICS_PATH):
        df_sig = pd.read_csv(SIGNAL_METRICS_PATH)
        df_sig_norm = pd.DataFrame({
            'Latitude': df_sig['Latitude'],
            'Longitude': df_sig['Longitude'],
            'Signal Strength (dBm)': df_sig['Signal Strength (dBm)'],
            'Data Throughput (Mbps)': df_sig['Data Throughput (Mbps)'],
            'Latency (ms)': df_sig['Latency (ms)'],
            'Locality': df_sig.get('Locality', 'Unknown Locality'),
            'Network Type': df_sig.get('Network Type', '4G'),
            'Source_Dataset': 'signal_metrics.csv'
        })
        records.append(df_sig_norm)
        print(f"Loaded {len(df_sig_norm)} records from signal_metrics.csv")
    else:
        print(f"Warning: {SIGNAL_METRICS_PATH} not found.")

    # 2. Rural Telemetry Comprehensive dataset
    if os.path.exists(RURAL_TELEMETRY_PATH):
        df_rur = pd.read_csv(RURAL_TELEMETRY_PATH)
        df_rur_norm = pd.DataFrame({
            'Latitude': df_rur['Latitude'],
            'Longitude': df_rur['Longitude'],
            'Signal Strength (dBm)': df_rur['Signal_Strength'],
            'Data Throughput (Mbps)': df_rur['Throughput'],
            'Latency (ms)': df_rur['Latency'],
            'Locality': df_rur.get('Village_Name', df_rur.get('District', 'Rural Village')),
            'Network Type': df_rur.get('Network_Type', '4G'),
            'Source_Dataset': 'Rural_Telemetry_Comprehensive.csv'
        })
        records.append(df_rur_norm)
        print(f"Loaded {len(df_rur_norm)} records from Rural_Telemetry_Comprehensive.csv")
    else:
        print(f"Warning: {RURAL_TELEMETRY_PATH} not found.")

    if not records:
        raise FileNotFoundError("No active telemetry datasets found in data/Dataset.")

    combined = pd.concat(records, ignore_index=True)
    print(f"Total unified active telemetry records: {len(combined)}")
    return combined

def preprocess_and_engineer(df):
    """Clean data, engineer risk labels, anomalies, and maintenance recommendations."""
    df = df.copy()
    
    # Fill missing values if any
    df['Signal Strength (dBm)'] = df['Signal Strength (dBm)'].fillna(df['Signal Strength (dBm)'].median())
    df['Data Throughput (Mbps)'] = df['Data Throughput (Mbps)'].fillna(df['Data Throughput (Mbps)'].median())
    df['Latency (ms)'] = df['Latency (ms)'].fillna(df['Latency (ms)'].median())
    
    # Calculate Risk Score (0 - 100)
    # Signal Strength: -70 (good, 0 risk) to -110 (poor, 40 risk)
    signal_risk = np.clip((-df['Signal Strength (dBm)'] - 70) * 1.0, 0, 40)
    
    # Latency: 20ms (good, 0 risk) to 200ms (poor, 30 risk)
    latency_risk = np.clip((df['Latency (ms)'] - 20) * 0.16, 0, 30)
    
    # Throughput: >50Mbps (good, 0 risk) to <1Mbps (poor, 30 risk)
    throughput_risk = np.clip((50 - df['Data Throughput (Mbps)']) * 0.6, 0, 30)
    
    df['Risk_Score'] = (signal_risk + latency_risk + throughput_risk).round().astype(int)
    df['Risk_Score'] = np.clip(df['Risk_Score'], 0, 100)
    
    # Define Target Status based on Risk Score
    # 0-30: Normal, 31-65: Warning, 66-100: Critical
    conditions = [
        (df['Risk_Score'] <= 30),
        (df['Risk_Score'] > 30) & (df['Risk_Score'] <= 65),
        (df['Risk_Score'] > 65)
    ]
    choices = ['Healthy', 'Warning', 'Critical']
    df['Status'] = np.select(conditions, choices, default='Healthy')
    
    return df

def generate_genai_recommendation(row):
    """Rule-guided Generative AI reasoning module for maintenance."""
    status = row['Status']
    signal = row['Signal Strength (dBm)']
    latency = row['Latency (ms)']
    tp = row['Data Throughput (Mbps)']
    tech = row['Network Type']
    locality = row['Locality']
    
    if status == 'Critical':
        reasons = []
        if signal < -95:
            reasons.append(f"Severe RF attenuation detected ({signal:.1f} dBm). Inspect antenna orientation & feeder cables.")
        if latency > 120:
            reasons.append(f"High backhaul congestion/latency ({latency:.1f} ms). Check microwave link alignment or fiber link.")
        if tp < 2.0:
            reasons.append(f"Severely degraded throughput ({tp:.2f} Mbps). Check sector carrier congestion or hardware alarm.")
        
        reason_str = " | ".join(reasons) if reasons else "Multiple network telemetry anomalies."
        return f"🚨 [CRITICAL RISK] GenAI Action Required for Locality '{locality}' ({tech}): {reason_str} Immediate dispatch of tier-2 field technician recommended."
        
    elif status == 'Warning':
        reasons = []
        if signal < -88:
            reasons.append(f"Moderate signal degradation ({signal:.1f} dBm).")
        if latency > 80:
            reasons.append(f"Elevated response latency ({latency:.1f} ms).")
            
        reason_str = " ".join(reasons) if reasons else "Minor performance fluctuation."
        return f"⚠️ [WARNING] GenAI Recommendation for Locality '{locality}': {reason_str} Schedule routine maintenance check within 48 hours."
    else:
        return f"✅ [NORMAL] Network performance in '{locality}' ({tech}) is optimal. Signal: {signal:.1f} dBm, Latency: {latency:.1f} ms. No action required."

def train_pipeline():
    print("=" * 60)
    print("TRAINING ML PIPELINE ON ALL ACTIVE IN-USE DATASETS")
    print("=" * 60)
    
    df = load_all_active_telemetry()
    
    # Preprocess and engineer risk scores
    df_processed = preprocess_and_engineer(df)
    
    print("\nTarget Class Distribution:")
    print(df_processed['Status'].value_counts())
    
    # Feature columns for ML (exact 5 features required by backend ml_engine)
    feature_cols = ['Latitude', 'Longitude', 'Signal Strength (dBm)', 'Data Throughput (Mbps)', 'Latency (ms)']
    X = df_processed[feature_cols]
    y = df_processed['Status']
    
    # Train / Test split (80/20 stratified)
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42, stratify=y)
    
    # 1. Random Forest Classifier for Failure Status
    print(f"\nTraining Random Forest Classifier on {len(X_train)} samples...")
    rf_clf = RandomForestClassifier(n_estimators=100, random_state=42)
    rf_clf.fit(X_train, y_train)
    y_pred = rf_clf.predict(X_test)
    
    acc = accuracy_score(y_test, y_pred)
    f1 = f1_score(y_test, y_pred, average='weighted')
    print(f"Model Classes: {rf_clf.classes_}")
    print(f"Model Accuracy: {acc:.4f}, Weighted F1-Score: {f1:.4f}")
    print("\nClassification Report:\n", classification_report(y_test, y_pred))
    
    # 2. Isolation Forest for Anomaly Detection
    print(f"Training Isolation Forest Anomaly Detector on all {len(X)} samples...")
    iso_forest = IsolationForest(contamination=0.05, random_state=42)
    iso_forest.fit(X)
    
    # Save Models
    rf_model_path = os.path.join(MODEL_DIR, "rf_classifier.joblib")
    iso_model_path = os.path.join(MODEL_DIR, "isolation_forest.joblib")
    
    joblib.dump(rf_clf, rf_model_path)
    joblib.dump(iso_forest, iso_model_path)
    print(f"\nModels successfully saved to {MODEL_DIR}")
    
    # Generate predictions & GenAI recommendations on entire dataset
    df_processed['Anomaly'] = iso_forest.predict(X) # -1 for anomaly, 1 for normal
    df_processed['GenAI_Recommendation'] = df_processed.apply(generate_genai_recommendation, axis=1)
    
    # Save processed summary JSON for backend fast loading
    processed_summary_path = os.path.join(MODEL_DIR, "processed_towers.json")
    
    # Group by Locality to create aggregated Tower entities
    locality_towers = []
    grouped = df_processed.groupby('Locality')
    
    for idx, (locality, group) in enumerate(grouped):
        latest = group.iloc[-1]
        avg_signal = group['Signal Strength (dBm)'].mean()
        avg_latency = group['Latency (ms)'].mean()
        avg_tp = group['Data Throughput (Mbps)'].mean()
        max_risk = group['Risk_Score'].max()
        
        # Calculate status based on max risk or last status
        if max_risk > 65:
            status = 'Critical'
        elif max_risk > 30:
            status = 'Warning'
        else:
            status = 'Healthy'
            
        rec = generate_genai_recommendation({
            'Status': status,
            'Signal Strength (dBm)': avg_signal,
            'Latency (ms)': avg_latency,
            'Data Throughput (Mbps)': avg_tp,
            'Network Type': latest['Network Type'],
            'Locality': locality
        })
        
        locality_towers.append({
            "id": f"TWR-{100 + idx}",
            "locality": locality,
            "lat": float(latest['Latitude']),
            "lng": float(latest['Longitude']),
            "operator": "BSNL / Digital India",
            "technology": str(latest['Network Type']),
            "signal_strength": round(float(avg_signal), 2),
            "latency": round(float(avg_latency), 2),
            "throughput": round(float(avg_tp), 2),
            "status": status,
            "risk_score": int(max_risk),
            "failure_probability": round(min(max_risk / 100.0, 0.99), 2),
            "genai_recommendation": rec,
            "measurement_count": len(group)
        })
        
    pd.DataFrame(locality_towers).to_json(processed_summary_path, orient='records', indent=2)
    print(f"Processed {len(locality_towers)} locality towers saved to {processed_summary_path}")

if __name__ == "__main__":
    train_pipeline()
