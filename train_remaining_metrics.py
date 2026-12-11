import pandas as pd
import numpy as np
import torch
import torch.nn as nn
import torch.optim as optim
from torch.utils.data import Dataset, DataLoader
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import train_test_split
import os

# ==========================================
# 1. Network Latency & Congestion Model (Telecom_Network_Data.csv)
# ==========================================
class TelecomDataset(Dataset):
    def __init__(self, X, y):
        self.X = torch.tensor(X, dtype=torch.float32)
        self.y = torch.tensor(y, dtype=torch.float32).unsqueeze(1)
        
    def __len__(self):
        return len(self.X)
    
    def __getitem__(self, idx):
        return self.X[idx], self.y[idx]

def train_telecom_model(device):
    print("\n" + "-"*40)
    print("Training Telecom Congestion Predictor")
    print("-"*40)
    path = os.path.join('data', 'Dataset', 'Telecom_Network_Data.csv')
    df = pd.read_csv(path)
    
    # Predict Congestion based on speed and users
    features = ['users_connected', 'download_speed', 'upload_speed', 'latency']
    X = df[features].values
    y = df['congestion'].values
    
    scaler = StandardScaler()
    X = scaler.fit_transform(X)
    
    train_loader = DataLoader(TelecomDataset(X, y), batch_size=128, shuffle=True)
    
    model = nn.Sequential(
        nn.Linear(len(features), 32),
        nn.ReLU(),
        nn.Linear(32, 16),
        nn.ReLU(),
        nn.Linear(16, 1)
    ).to(device)
    
    criterion = nn.MSELoss()
    optimizer = optim.Adam(model.parameters(), lr=0.01)
    
    for epoch in range(5):
        model.train()
        train_loss = 0.0
        for batch_X, batch_y in train_loader:
            batch_X, batch_y = batch_X.to(device), batch_y.to(device)
            optimizer.zero_grad()
            outputs = model(batch_X)
            loss = criterion(outputs, batch_y)
            loss.backward()
            optimizer.step()
            train_loss += loss.item()
        print(f"Epoch [{epoch+1}/5] | Telecom Congestion MSE Loss: {train_loss/len(train_loader):.4f}")
        
    torch.save(model.state_dict(), "telecom_congestion_model.pth")
    print("Saved telecom_congestion_model.pth")

# ==========================================
# 2. Signal Metrics Model (signal_metrics.csv)
# ==========================================
def train_signal_model(device):
    print("\n" + "-"*40)
    print("Training Signal Quality Predictor")
    print("-"*40)
    path = os.path.join('data', 'Dataset', 'signal_metrics.csv')
    df = pd.read_csv(path)
    
    # Predict Latency based on Signal Strength and Throughput
    features = ['Signal Strength (dBm)', 'Data Throughput (Mbps)']
    df.dropna(subset=features + ['Latency (ms)'], inplace=True)
    
    X = df[features].values
    y = df['Latency (ms)'].values
    
    scaler = StandardScaler()
    X = scaler.fit_transform(X)
    
    train_loader = DataLoader(TelecomDataset(X, y), batch_size=256, shuffle=True)
    
    model = nn.Sequential(
        nn.Linear(len(features), 32),
        nn.ReLU(),
        nn.Linear(32, 1)
    ).to(device)
    
    criterion = nn.MSELoss()
    optimizer = optim.Adam(model.parameters(), lr=0.01)
    
    for epoch in range(5):
        model.train()
        train_loss = 0.0
        for batch_X, batch_y in train_loader:
            batch_X, batch_y = batch_X.to(device), batch_y.to(device)
            optimizer.zero_grad()
            outputs = model(batch_X)
            loss = criterion(outputs, batch_y)
            loss.backward()
            optimizer.step()
            train_loss += loss.item()
        print(f"Epoch [{epoch+1}/5] | Signal Latency MSE Loss: {train_loss/len(train_loader):.4f}")
        
    torch.save(model.state_dict(), "signal_latency_model.pth")
    print("Saved signal_latency_model.pth")

def main():
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"Using device: {device}")
    train_telecom_model(device)
    train_signal_model(device)

if __name__ == "__main__":
    main()
