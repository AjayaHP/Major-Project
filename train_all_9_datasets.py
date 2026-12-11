import pandas as pd
import numpy as np
import torch
import torch.nn as nn
import torch.optim as optim
from torch.utils.data import Dataset, DataLoader
from sklearn.preprocessing import StandardScaler, LabelEncoder
import os

device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
print(f"USING DEVICE: {device}")

class SimpleDataset(Dataset):
    def __init__(self, X, y=None):
        self.X = torch.tensor(X, dtype=torch.float32)
        if y is not None:
            self.y = torch.tensor(y, dtype=torch.float32).unsqueeze(1)
        else:
            self.y = self.X
            
    def __len__(self):
        return len(self.X)
    
    def __getitem__(self, idx):
        return self.X[idx], self.y[idx]

def train_model(model, loader, epochs=5):
    criterion = nn.MSELoss()
    optimizer = optim.Adam(model.parameters(), lr=0.01)
    model.to(device)
    for epoch in range(epochs):
        model.train()
        train_loss = 0.0
        for batch_X, batch_y in loader:
            batch_X, batch_y = batch_X.to(device), batch_y.to(device)
            optimizer.zero_grad()
            outputs = model(batch_X)
            loss = criterion(outputs, batch_y)
            loss.backward()
            optimizer.step()
            train_loss += loss.item()
        print(f"Epoch {epoch+1} Loss: {train_loss/len(loader):.4f}")

# 1 & 2. 404.csv and 405.csv
def train_404_405():
    print("\n--- [Datasets 1 & 2] Training Autoencoder on 404.csv & 405.csv ---")
    df1 = pd.read_csv('data/Dataset/404.csv', usecols=['radio', 'range', 'sample', 'avgsignal'])
    df2 = pd.read_csv('data/Dataset/405.csv', usecols=['radio', 'range', 'sample', 'avgsignal'])
    df = pd.concat([df1, df2]).fillna(0)
    df = pd.get_dummies(df, columns=['radio'], drop_first=False)
    X = StandardScaler().fit_transform(df.values)
    loader = DataLoader(SimpleDataset(X), batch_size=4096, shuffle=True)
    
    model = nn.Sequential(nn.Linear(X.shape[1], 16), nn.ReLU(), nn.Linear(16, X.shape[1]))
    train_model(model, loader, epochs=3)
    torch.save(model.state_dict(), "model_404_405.pth")

# 3. cleaned.parquet
def train_parquet():
    print("\n--- [Dataset 3] Training Speed Predictor on cleaned.parquet ---")
    df = pd.read_parquet('data/Dataset/cleaned.parquet')
    features = ['RSRP', 'RSRQ', 'SNR', 'CQI', 'RSSI']
    df.dropna(subset=features + ['Speed'], inplace=True)
    X = StandardScaler().fit_transform(df[features].values)
    y = df['Speed'].values
    loader = DataLoader(SimpleDataset(X, y), batch_size=2048, shuffle=True)
    
    model = nn.Sequential(nn.Linear(len(features), 16), nn.ReLU(), nn.Linear(16, 1))
    train_model(model, loader, epochs=3)
    torch.save(model.state_dict(), "model_parquet.pth")

# 4. DDA_Network_Reliability_2025 (1).csv
def train_dda():
    print("\n--- [Dataset 4] Training Reliability Predictor on DDA_Network_Reliability_2025 ---")
    df = pd.read_csv('data/Dataset/DDA_Network_Reliability_2025 (1).csv')
    features = ['Uptime_%', 'Good_%', 'Avg_Ping_ms', 'Packet_Loss_%']
    if df['Reliability'].dtype == object:
        df['Reliability'] = LabelEncoder().fit_transform(df['Reliability'])
    X = StandardScaler().fit_transform(df[features].values)
    y = df['Reliability'].values
    loader = DataLoader(SimpleDataset(X, y), batch_size=32, shuffle=True)
    
    model = nn.Sequential(nn.Linear(len(features), 16), nn.ReLU(), nn.Linear(16, 1), nn.Sigmoid())
    train_model(model, loader, epochs=5)
    torch.save(model.state_dict(), "model_dda.pth")

# 5. MCC-MNC India.csv
def train_mcc():
    print("\n--- [Dataset 5] Training Operator Autoencoder on MCC-MNC India.csv ---")
    df = pd.read_csv('data/Dataset/MCC-MNC India.csv')
    df = pd.get_dummies(df[['mcc', 'mnc', 'operator', 'circle']], drop_first=False)
    X = StandardScaler().fit_transform(df.values)
    loader = DataLoader(SimpleDataset(X), batch_size=32, shuffle=True)
    
    model = nn.Sequential(nn.Linear(X.shape[1], 16), nn.ReLU(), nn.Linear(16, X.shape[1]))
    train_model(model, loader, epochs=5)
    torch.save(model.state_dict(), "model_mcc.pth")

# 6 & 7. ML-MATT-CompetitionQT2021 train and test
def train_ml_matt():
    print("\n--- [Datasets 6 & 7] Training Autoencoder on ML-MATT Train and Test combined ---")
    df1 = pd.read_csv('data/Dataset/ML-MATT-CompetitionQT2021_train.csv', sep=';')
    df2 = pd.read_csv('data/Dataset/ML-MATT-CompetitionQT2021_test.csv', sep=';')
    df = pd.concat([df1.drop(columns=['Unusual'], errors='ignore'), df2])
    df.drop(columns=['Time', 'CellName'], inplace=True, errors='ignore')
    X = StandardScaler().fit_transform(df.values)
    loader = DataLoader(SimpleDataset(X), batch_size=512, shuffle=True)
    
    model = nn.Sequential(nn.Linear(X.shape[1], 32), nn.ReLU(), nn.Linear(32, X.shape[1]))
    train_model(model, loader, epochs=3)
    torch.save(model.state_dict(), "model_ml_matt.pth")

# 8. signal_metrics.csv
def train_signal():
    print("\n--- [Dataset 8] Training Latency Predictor on signal_metrics.csv ---")
    df = pd.read_csv('data/Dataset/signal_metrics.csv')
    features = ['Signal Strength (dBm)', 'Data Throughput (Mbps)']
    df.dropna(subset=features + ['Latency (ms)'], inplace=True)
    X = StandardScaler().fit_transform(df[features].values)
    y = df['Latency (ms)'].values
    loader = DataLoader(SimpleDataset(X, y), batch_size=1024, shuffle=True)
    
    model = nn.Sequential(nn.Linear(len(features), 16), nn.ReLU(), nn.Linear(16, 1))
    train_model(model, loader, epochs=3)
    torch.save(model.state_dict(), "model_signal.pth")

# 9. Telecom_Network_Data.csv
def train_telecom():
    print("\n--- [Dataset 9] Training Congestion Predictor on Telecom_Network_Data.csv ---")
    df = pd.read_csv('data/Dataset/Telecom_Network_Data.csv')
    features = ['users_connected', 'download_speed', 'upload_speed', 'latency']
    X = StandardScaler().fit_transform(df[features].values)
    y = df['congestion'].values
    loader = DataLoader(SimpleDataset(X, y), batch_size=256, shuffle=True)
    
    model = nn.Sequential(nn.Linear(len(features), 16), nn.ReLU(), nn.Linear(16, 1))
    train_model(model, loader, epochs=3)
    torch.save(model.state_dict(), "model_telecom.pth")

if __name__ == '__main__':
    train_404_405()
    train_parquet()
    train_dda()
    train_mcc()
    train_ml_matt()
    train_signal()
    train_telecom()
    print("\n" + "="*60)
    print("ALL 9 DATASETS HAVE BEEN SUCCESSFULLY TRAINED ON THE LOCAL GPU!")
    print("="*60)
