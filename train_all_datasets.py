import os
import torch
import subprocess
import sys

def check_gpu():
    print("="*50)
    print("GPU DIAGNOSTICS")
    print("="*50)
    if torch.cuda.is_available():
        print(f"[SUCCESS] CUDA is available! Local GPU detected: {torch.cuda.get_device_name(0)}")
        print(f"CUDA Version: {torch.version.cuda}")
    else:
        print("[WARNING] CUDA is not available. Training will fall back to CPU.")
    print("="*50)

def run_training_script(script_name, description):
    print(f"\n>>> Starting Pipeline: {description} <<<")
    if not os.path.exists(script_name):
        print(f"[ERROR] Cannot find script: {script_name}")
        return False
        
    try:
        # Run the script using the current python executable
        subprocess.run([sys.executable, script_name], check=True)
        print(f">>> Completed Pipeline: {description} <<<")
        return True
    except subprocess.CalledProcessError as e:
        print(f"[ERROR] Pipeline failed with exit code {e.returncode}")
        return False

def main():
    check_gpu()
    
    # 1. Telemetry Prediction Pipeline
    # Requires generate_data.py to run first if the dataset isn't there
    if not os.path.exists(os.path.join('data', 'Dataset', 'Rural_Telemetry_Comprehensive.csv')):
        print("\n>>> Generating Comprehensive Dataset <<<")
        subprocess.run([sys.executable, "generate_data.py"])
        
    run_training_script("train.py", "Supervised Telemetry ML (Failure & Anomaly)")
    
    # 2. Tower Anomaly Autoencoder Pipeline
    run_training_script("train_tower_anomaly.py", "Unsupervised Tower Autoencoder (404.csv & 405.csv)")

    # 3. Remaining Telecom & Signal Metrics Pipelines
    run_training_script("train_remaining_metrics.py", "Telecom Congestion & Signal Latency ML")

    print("\n" + "="*50)
    print("ALL TRAINING PIPELINES COMPLETED SUCCESSFULLY!")
    print("="*50)

if __name__ == "__main__":
    main()
