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

DATA_PATH = r"g:\Rural Connectivity\data\Dataset\Telecom_Network_Data.csv"
MODEL_DIR = r"g:\Rural Connectivity\models"
os.makedirs(MODEL_DIR, exist_ok=True)

def perform_eda(df):
    print("=" * 60)
    print("1. EXPLORATORY DATA ANALYSIS & DATA HEALTH AUDIT (Telecom)")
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
    print(df[['users_connected', 'download_speed', 'upload_speed', 'latency']].describe().round(2))
    
    return df

def feature_engineering(df):
    print("\n" + "=" * 60)
    print("2. TARGET & FEATURE ENGINEERING")
    print("=" * 60)
    
    # Target: 'congestion'
    y = df['congestion']
    
    target_counts = y.value_counts()
    print("Target (Congestion) Distribution:")
    for k, v in target_counts.items():
        print(f" - Class {k}: {v} records ({v/len(df)*100:.2f}%)")
        
    # Feature Engineering
    df['timestamp'] = pd.to_datetime(df['timestamp'])
    df['hour'] = df['timestamp'].dt.hour
    df['day_of_week'] = df['timestamp'].dt.dayofweek
    
    # Categorical Encoders
    le_weather = LabelEncoder()
    df['weather_encoded'] = le_weather.fit_transform(df['weather'])
    
    feature_cols = [
        'tower_id', 'users_connected', 'download_speed', 'upload_speed',
        'latency', 'weather_encoded', 'hour', 'day_of_week'
    ]
    
    X = df[feature_cols]
    
    encoders = {
        'le_weather': le_weather,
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
        "XGBoost Classifier": XGBClassifier(n_estimators=100, learning_rate=0.1, random_state=42, eval_metric='logloss')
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
            y_prob = model.predict_proba(X_test_scaled)[:, 1]
        else:
            model.fit(X_train, y_train)
            y_pred = model.predict(X_test)
            y_prob = model.predict_proba(X_test)[:, 1]
            
        acc = accuracy_score(y_test, y_pred)
        prec = precision_score(y_test, y_pred)
        rec = recall_score(y_test, y_pred)
        f1 = f1_score(y_test, y_pred)
        auc = roc_auc_score(y_test, y_prob)
        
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
    
    joblib.dump(best_model_obj, os.path.join(MODEL_DIR, "best_telecom_model.joblib"))
    joblib.dump(pipeline_data, os.path.join(MODEL_DIR, "telecom_preprocessor.joblib"))
    
    with open(os.path.join(MODEL_DIR, "telecom_evaluation_report.json"), "w") as f:
        json.dump(results, f, indent=4)
        
    print(f"Successfully saved trained model and pipeline artifacts in '{MODEL_DIR}'")

if __name__ == "__main__":
    df = pd.read_csv(DATA_PATH)
    df_clean = perform_eda(df)
    X, y, encoders = feature_engineering(df_clean)
    train_and_evaluate(X, y, encoders)
