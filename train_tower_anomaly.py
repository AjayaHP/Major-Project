import pandas as pd
import numpy as np
import torch
import torch.nn as nn
import torch.optim as optim
from torch.utils.data import Dataset, DataLoader
from sklearn.preprocessing import StandardScaler
import os

# ==========================================
# 1. Load and Preprocess the Huge Datasets
# ==========================================
class TowerDataset(Dataset):
    def __init__(self, X):
        self.X = torch.tensor(X, dtype=torch.float32)
        
    def __len__(self):
        return len(self.X)
    
    def __getitem__(self, idx):
        return self.X[idx]

def load_and_preprocess_massive_data(file_paths):
    print("Loading huge datasets completely (no subsampling)...")
    dfs = []
    for path in file_paths:
        print(f"Reading {path}...")
        # Read the full dataset
        df = pd.read_csv(path)
        dfs.append(df)
        
    combined_df = pd.concat(dfs, ignore_index=True)
    print(f"Total records loaded: {len(combined_df)}")
    
    # Feature Engineering for Tower Anomaly Detection
    # Using 'radio', 'mcc', 'mnc', 'lac', 'range', 'sample', 'avgsignal'
    
    # Handle missing values if any
    combined_df.fillna(0, inplace=True)
    
    # Select useful features
    features = combined_df[['radio', 'mnc', 'range', 'sample', 'avgsignal']].copy()
    
    # One-Hot Encode categorical 'radio'
    features = pd.get_dummies(features, columns=['radio'], drop_first=False)
    
    X = features.values
    
    # Standardize the features
    print("Standardizing features across the entire dataset...")
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)
    
    print(f"Final feature shape: {X_scaled.shape}")
    return X_scaled, list(features.columns)

# ==========================================
# 2. Define the PyTorch Autoencoder
# ==========================================
class TowerAutoencoder(nn.Module):
    def __init__(self, input_dim):
        super(TowerAutoencoder, self).__init__()
        # Encoder
        self.encoder = nn.Sequential(
            nn.Linear(input_dim, 32),
            nn.ReLU(),
            nn.Linear(32, 16),
            nn.ReLU(),
            nn.Linear(16, 8) # Latent representation
        )
        # Decoder
        self.decoder = nn.Sequential(
            nn.Linear(8, 16),
            nn.ReLU(),
            nn.Linear(16, 32),
            nn.ReLU(),
            nn.Linear(32, input_dim)
        )
        
    def forward(self, x):
        encoded = self.encoder(x)
        decoded = self.decoder(encoded)
        return decoded

# ==========================================
# 3. Training Loop for Unsupervised Anomaly Detection
# ==========================================
def train():
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"--- Hardware ---")
    print(f"Using device: {device}")

    # Paths to the 404 and 405 datasets
    paths = [
        os.path.join('data', 'Dataset', '404.csv'),
        os.path.join('data', 'Dataset', '405.csv')
    ]
    
    batch_size = 512  # Larger batch size for huge datasets
    learning_rate = 0.001
    epochs = 10
    
    # Prepare Data
    X_train, feature_names = load_and_preprocess_massive_data(paths)
    input_dim = X_train.shape[1]
    
    # Create DataLoader processing the FULL dataset
    train_loader = DataLoader(TowerDataset(X_train), batch_size=batch_size, shuffle=True)
    
    model = TowerAutoencoder(input_dim).to(device)
    criterion = nn.MSELoss() # Reconstruction loss
    optimizer = optim.Adam(model.parameters(), lr=learning_rate)
    
    print("Starting full training on 404.csv and 405.csv...")
    for epoch in range(epochs):
        model.train()
        train_loss = 0.0
        
        for batch_X in train_loader:
            batch_X = batch_X.to(device)
            
            optimizer.zero_grad()
            reconstructed = model(batch_X)
            loss = criterion(reconstructed, batch_X)
            loss.backward()
            optimizer.step()
            
            train_loss += loss.item()
            
        avg_train_loss = train_loss / len(train_loader)
        
        print(f"Epoch [{epoch+1}/{epochs}] | Reconstruction Loss: {avg_train_loss:.6f}")

    print("Training complete! Model learned baseline representations of all towers.")
    torch.save(model.state_dict(), "tower_autoencoder_anomaly_model.pth")
    print("Model saved to tower_autoencoder_anomaly_model.pth")

if __name__ == '__main__':
    train()
