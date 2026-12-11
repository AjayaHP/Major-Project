import pandas as pd
import torch
import torch.nn as nn
import torch.optim as optim
from torch.utils.data import Dataset, DataLoader
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
import os
import joblib
import json

# ==========================================
# 1. Load and Preprocess the Dataset
# ==========================================
class TelemetryDataset(Dataset):
    def __init__(self, X, y):
        self.X = torch.tensor(X, dtype=torch.float32)
        # y contains both Failure_Label and Anomaly_Label
        self.y = torch.tensor(y, dtype=torch.float32)
        
    def __len__(self):
        return len(self.X)
    
    def __getitem__(self, idx):
        return self.X[idx], self.y[idx]

def load_and_preprocess_data(csv_path):
    print(f"Loading dataset from {csv_path}...")
    df = pd.read_csv(csv_path)
    
    # Target columns
    target_cols = ['Failure_Label', 'Anomaly_Label']
    
    # Features to drop (identifiers or non-predictive features)
    drop_cols = ['Village_ID', 'Village_Name', 'District', 'State', 
                 'Latitude', 'Longitude', 'Tower_ID', 'Timestamp']
    
    df_features = df.drop(columns=drop_cols + target_cols)
    
    # One-Hot Encoding for categorical features without dropping the first column
    df_features = pd.get_dummies(df_features, columns=['Network_Type', 'Weather'], drop_first=False)
    
    X = df_features.values
    y = df[target_cols].values
    
    # Use the full dataset for training (no train-validation split)
    
    # Standardize features
    scaler = StandardScaler()
    X_train = scaler.fit_transform(X)
    
    # Save the expected feature names for future inference
    feature_names = list(df_features.columns)
    
    os.makedirs('models', exist_ok=True)
    joblib.dump(scaler, 'models/scaler.joblib')
    with open('models/feature_names.json', 'w') as f:
        json.dump(feature_names, f)
        
    print(f"Features used for training: {len(feature_names)}")
    
    return X_train, y, feature_names

# ==========================================
# 2. Define the PyTorch Multi-Task Model
# ==========================================
class TelemetryPredictorMLP(nn.Module):
    def __init__(self, input_dim):
        super(TelemetryPredictorMLP, self).__init__()
        # Shared hidden layers
        self.shared = nn.Sequential(
            nn.Linear(input_dim, 128),
            nn.ReLU(),
            nn.Dropout(0.3),
            nn.Linear(128, 64),
            nn.ReLU(),
            nn.Dropout(0.3)
        )
        # Output head 1: Failure_Label
        self.failure_head = nn.Sequential(
            nn.Linear(64, 32),
            nn.ReLU(),
            nn.Linear(32, 1),
            nn.Sigmoid()
        )
        # Output head 2: Anomaly_Label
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
        # Concatenate outputs: [batch_size, 2]
        return torch.cat([failure_prob, anomaly_prob], dim=1)

# ==========================================
# 3. Training Loop Configured for Local GPU
# ==========================================
def train():
    # Hardware Configuration
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"--- Hardware ---")
    print(f"Using device: {device}")
    if torch.cuda.is_available():
        print(f"GPU Name: {torch.cuda.get_device_name(0)}\n")

    # Paths and Hyperparameters
    csv_path = os.path.join('data', 'Dataset', 'Rural_Telemetry_Comprehensive.csv')
    if not os.path.exists(csv_path):
        print(f"Error: {csv_path} not found. Please run the generation script first.")
        return
        
    batch_size = 64
    learning_rate = 0.001
    epochs = 15
    
    # Prepare Data
    X_train, y_train, feature_names = load_and_preprocess_data(csv_path)
    input_dim = X_train.shape[1]
    
    train_loader = DataLoader(TelemetryDataset(X_train, y_train), batch_size=batch_size, shuffle=True)
    
    # Initialize Model, Loss, and Optimizer
    model = TelemetryPredictorMLP(input_dim).to(device)
    criterion = nn.BCELoss() # Binary Cross Entropy since both targets are binary
    optimizer = optim.Adam(model.parameters(), lr=learning_rate)
    
    print("Starting full dataset training...")
    for epoch in range(epochs):
        model.train()
        train_loss = 0.0
        correct_failure = 0
        correct_anomaly = 0
        total = 0
        
        for batch_X, batch_y in train_loader:
            batch_X, batch_y = batch_X.to(device), batch_y.to(device)
            
            optimizer.zero_grad()
            outputs = model(batch_X)
            loss = criterion(outputs, batch_y)
            loss.backward()
            optimizer.step()
            
            train_loss += loss.item()
            
            # Calculate accuracy on the training batch
            predictions = (outputs >= 0.5).float()
            correct_failure += (predictions[:, 0] == batch_y[:, 0]).sum().item()
            correct_anomaly += (predictions[:, 1] == batch_y[:, 1]).sum().item()
            total += batch_y.size(0)
                
        avg_train_loss = train_loss / len(train_loader)
        acc_failure = correct_failure / total
        acc_anomaly = correct_anomaly / total
        
        print(f"Epoch [{epoch+1}/{epochs}] | Train Loss: {avg_train_loss:.4f} "
              f"| Failure Acc: {acc_failure:.4f} | Anomaly Acc: {acc_anomaly:.4f}")

    print("Training complete!")
    os.makedirs('models', exist_ok=True)
    torch.save(model.state_dict(), "models/telemetry_predictor_model.pth")
    print("Model saved to models/telemetry_predictor_model.pth")

if __name__ == '__main__':
    train()
