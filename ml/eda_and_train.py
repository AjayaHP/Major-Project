import pandas as pd
import numpy as np
import os
import json
import joblib
from datetime import datetime

from sklearn.model_selection import train_test_split
from sklearn.preprocessing import LabelEncoder, StandardScaler
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score, roc_auc_score, classification_report

from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from xgboost import XGBClassifier

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data", "Dataset")
SIGNAL_METRICS_PATH = os.path.join(DATA_DIR, "signal_metrics.csv")
RURAL_TELEMETRY_PATH = os.path.join(DATA_DIR, "Rural_Telemetry_Comprehensive.csv")
MODEL_DIR = os.path.join(BASE_DIR, "models")
os.makedirs(MODEL_DIR, exist_ok=True)

def load_combined_active_telemetry():
    """Load and unify all active in-use telemetry records from data/Dataset."""
    frames = []
    
    # 1. signal_metrics.csv
    if os.path.exists(SIGNAL_METRICS_PATH):
        df1 = pd.read_csv(SIGNAL_METRICS_PATH)
        df1_clean = pd.DataFrame({
            'Timestamp': df1['Timestamp'],
            'Locality': df1['Locality'],
            'Latitude': df1['Latitude'],
            'Longitude': df1['Longitude'],
            'Signal Strength (dBm)': df1['Signal Strength (dBm)'],
            'Signal Quality (%)': df1['Signal Quality (%)'],
            'Data Throughput (Mbps)': df1['Data Throughput (Mbps)'],
            'Latency (ms)': df1['Latency (ms)'],
            'Network Type': df1['Network Type']
        })
        frames.append(df1_clean)
        print(f"Loaded {len(df1_clean)} records from signal_metrics.csv")
        
    # 2. Rural_Telemetry_Comprehensive.csv
    if os.path.exists(RURAL_TELEMETRY_PATH):
        df2 = pd.read_csv(RURAL_TELEMETRY_PATH)
        # Approximate Signal Quality (%) from SNR/RSRQ if present, otherwise default to 70.0 median
        if 'SNR' in df2.columns:
            quality = np.clip((df2['SNR'] + 10) * 3.33, 0, 100).round(1)
        else:
            quality = 70.0
            
        df2_clean = pd.DataFrame({
            'Timestamp': df2['Timestamp'],
            'Locality': df2.get('Village_Name', df2.get('District', 'Rural Locality')),
            'Latitude': df2['Latitude'],
            'Longitude': df2['Longitude'],
            'Signal Strength (dBm)': df2['Signal_Strength'],
            'Signal Quality (%)': quality,
            'Data Throughput (Mbps)': df2['Throughput'],
            'Latency (ms)': df2['Latency'],
            'Network Type': df2.get('Network_Type', '4G')
        })
        frames.append(df2_clean)
        print(f"Loaded {len(df2_clean)} records from Rural_Telemetry_Comprehensive.csv")
        
    unified = pd.concat(frames, ignore_index=True)
    print(f"Total unified active dataset: {len(unified)} records")
    return unified

def perform_eda(df):
    print("=" * 60)
    print("1. EXPLORATORY DATA ANALYSIS & DATA HEALTH AUDIT")
    print("=" * 60)
    print(f"Total Rows: {df.shape[0]}")
    print(f"Total Columns: {df.shape[1]}\n")
    
    print("--- Columns & Data Types ---")
    print(df.dtypes)
    print("\n--- Missing Values Audit ---")
    missing = df.isnull().sum()
    print(missing[missing > 0] if missing.sum() > 0 else "Zero missing values detected.")
    
    print("\n--- Duplicate Rows Audit ---")
    duplicates = df.duplicated().sum()
    print(f"Duplicate Rows Count: {duplicates}")
    if duplicates > 0:
        df = df.drop_duplicates()
        print("Dropped duplicate rows.")
        
    print("\n--- Summary Statistics ---")
    print(df[['Signal Strength (dBm)', 'Signal Quality (%)', 'Data Throughput (Mbps)', 'Latency (ms)']].describe().round(2))
    
    return df

def derive_target_and_features(df):
    print("\n" + "=" * 60)
    print("2. TARGET DERIVATION & FEATURE ENGINEERING")
    print("=" * 60)
    
    # Derive Target: Network_Condition (0: Healthy, 1: Warning, 2: Critical)
    signal = df['Signal Strength (dBm)']
    latency = df['Latency (ms)']
    throughput = df['Data Throughput (Mbps)']
    
    conditions = [
        (signal < -95) | (latency > 120) | (throughput < 2.0),
        ((signal >= -95) & (signal < -88)) | ((latency >= 80) & (latency <= 120)) | ((throughput >= 2.0) & (throughput < 5.0))
    ]
    choices = [2, 1] # 2: Critical, 1: Warning, 0: Healthy
    df['Target_Class'] = np.select(conditions, choices, default=0)
    
    target_counts = df['Target_Class'].value_counts()
    class_map = {0: 'Healthy/Normal', 1: 'Warning', 2: 'Critical'}
    print("Target Distribution:")
    for k, v in target_counts.items():
        print(f" - Class {k} ({class_map[k]}): {v} records ({v/len(df)*100:.2f}%)")
        
    # Feature Engineering
    df['Timestamp'] = pd.to_datetime(df['Timestamp'])
    df['Hour'] = df['Timestamp'].dt.hour
    df['DayOfWeek'] = df['Timestamp'].dt.dayofweek
    
    # Categorical Encoders
    le_network = LabelEncoder()
    df['Network_Type_Encoded'] = le_network.fit_transform(df['Network Type'])
    
    le_locality = LabelEncoder()
    df['Locality_Encoded'] = le_locality.fit_transform(df['Locality'])
    
    feature_cols = [
        'Latitude', 'Longitude', 'Signal Strength (dBm)', 'Signal Quality (%)',
        'Data Throughput (Mbps)', 'Latency (ms)', 'Network_Type_Encoded',
        'Locality_Encoded', 'Hour', 'DayOfWeek'
    ]
    
    X = df[feature_cols]
    y = df['Target_Class']
    
    encoders = {
        'le_network': le_network,
        'le_locality': le_locality,
        'feature_cols': feature_cols
    }
    
    return X, y, encoders

def train_and_evaluate(X, y, encoders):
    print("\n" + "=" * 60)
    print("3. MODEL TRAINING & COMPARISON")
    print("=" * 60)
    
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.20, random_state=42, stratify=y)
    
    # Scaler
    scaler = StandardScaler()
    X_train_scaled = scaler.fit_transform(X_train)
    X_test_scaled = scaler.transform(X_test)
    
    models = {
        "Logistic Regression (Baseline)": LogisticRegression(max_iter=1000, random_state=42),
        "Random Forest Classifier": RandomForestClassifier(n_estimators=100, random_state=42),
        "XGBoost Classifier": XGBClassifier(n_estimators=100, learning_rate=0.1, random_state=42, eval_metric='mlogloss')
    }
    
    results = {}
    best_model_name = None
    best_f1 = -1.0
    best_model_obj = None
    
    for name, model in models.items():
        print(f"\nTraining {name}...")
        if name == "Logistic Regression (Baseline)":
            model.fit(X_train_scaled, y_train)
            y_pred = model.predict(X_test_scaled)
            y_prob = model.predict_proba(X_test_scaled)
        else:
            model.fit(X_train, y_train)
            y_pred = model.predict(X_test)
            y_prob = model.predict_proba(X_test)
            
        acc = accuracy_score(y_test, y_pred)
        prec = precision_score(y_test, y_pred, average='weighted')
        rec = recall_score(y_test, y_pred, average='weighted')
        f1 = f1_score(y_test, y_pred, average='weighted')
        auc = roc_auc_score(y_test, y_prob, multi_class='ovr')
        
        results[name] = {
            "Accuracy": round(acc, 4),
            "Precision": round(prec, 4),
            "Recall": round(rec, 4),
            "F1-Score": round(f1, 4),
            "ROC-AUC": round(auc, 4)
        }
        
        print(f"Metrics -> Acc: {acc:.4f} | Prec: {prec:.4f} | Rec: {rec:.4f} | F1: {f1:.4f} | ROC-AUC: {auc:.4f}")
        
        if f1 > best_f1:
            best_f1 = f1
            best_model_name = name
            best_model_obj = model
            
    print("\n" + "=" * 60)
    print("4. MODEL COMPARISON SUMMARY")
    print("=" * 60)
    comparison_df = pd.DataFrame(results).T
    print(comparison_df)
    
    print(f"\nBest Model Selected: {best_model_name} (F1-Score: {best_f1:.4f})")
    
    # Save Pipeline & Best Model
    pipeline_data = {
        'scaler': scaler,
        'encoders': encoders,
        'best_model_name': best_model_name,
        'metrics': results
    }
    
    joblib.dump(best_model_obj, os.path.join(MODEL_DIR, "best_model.joblib"))
    joblib.dump(pipeline_data, os.path.join(MODEL_DIR, "preprocessor_pipeline.joblib"))
    
    with open(os.path.join(MODEL_DIR, "model_evaluation_report.json"), "w") as f:
        json.dump(results, f, indent=4)
        
    print(f"Successfully saved trained model and pipeline artifacts in '{MODEL_DIR}'")

if __name__ == "__main__":
    df = load_combined_active_telemetry()
    df_clean = perform_eda(df)
    X, y, encoders = derive_target_and_features(df_clean)
    train_and_evaluate(X, y, encoders)
