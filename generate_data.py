import pandas as pd
import numpy as np
import os

def generate_comprehensive_dataset(output_path):
    print("Generating comprehensive dataset with requested schema...")
    np.random.seed(42)
    
    # Let's create 10,000 realistic rows
    num_records = 10000
    
    # Village & Location
    villages = ['Anisabad', 'Fraser Road', 'Boring Canal Road', 'Danapur', 'Phulwari Sharif', 'Bankipore', 'Kidwaipuri', 'Gardanibagh']
    districts = ['Patna', 'Gaya', 'Bhojpur', 'Nalanda']
    
    data = {
        'Village_ID': np.random.randint(1000, 9999, num_records),
        'Village_Name': np.random.choice(villages, num_records),
        'District': np.random.choice(districts, num_records),
        'State': ['Bihar'] * num_records,
        'Timestamp': pd.to_datetime(np.random.uniform(pd.Timestamp('2023-05-01').timestamp(), pd.Timestamp('2024-05-18').timestamp(), num_records), unit='s'),
        'Latitude': np.random.uniform(24.5, 26.5, num_records),
        'Longitude': np.random.uniform(84.0, 86.0, num_records),
        'Tower_ID': np.random.randint(1, 50, num_records).astype(str),
        'Network_Type': np.random.choice(['3G', '4G', 'LTE', '5G'], num_records, p=[0.1, 0.3, 0.4, 0.2]),
        'Signal_Strength': np.random.uniform(-110, -60, num_records), # dBm
        'RSRP': np.random.uniform(-120, -70, num_records),
        'RSRQ': np.random.uniform(-20, -3, num_records),
        'RSSI': np.random.uniform(-90, -50, num_records),
        'SNR': np.random.uniform(-5, 30, num_records),
        'Latency': np.random.uniform(20, 200, num_records), # ms
        'Download_Speed': np.random.uniform(1.0, 100.0, num_records), # Mbps
        'Upload_Speed': np.random.uniform(0.5, 40.0, num_records), # Mbps
        'Throughput': np.random.uniform(1.0, 150.0, num_records),
        'Packet_Loss': np.random.uniform(0.0, 5.0, num_records), # %
        'Users_Connected': np.random.randint(10, 500, num_records),
        'Congestion': np.random.uniform(0.0, 100.0, num_records), # %
        'Availability': np.random.uniform(90.0, 100.0, num_records), # %
        'Downtime': np.random.uniform(0.0, 10.0, num_records), # hours
        'Weather': np.random.choice(['Clear', 'Rain', 'Storm', 'Cloudy'], num_records, p=[0.6, 0.2, 0.05, 0.15])
    }
    
    df = pd.DataFrame(data)
    
    # Generate labels based on some logic to make model training meaningful
    # Anomalous if latency is high, signal is poor, or packet loss is high
    anomaly_condition = (df['Latency'] > 150) | (df['Signal_Strength'] < -95) | (df['Packet_Loss'] > 3.0)
    failure_condition = (df['Downtime'] > 5.0) | (df['Availability'] < 95.0) | (df['Congestion'] > 90)
    
    df['Anomaly_Label'] = np.where(anomaly_condition, 1, 0)
    df['Failure_Label'] = np.where(failure_condition, 1, 0)
    
    # Introduce some noise
    flip_anomaly = np.random.choice([True, False], num_records, p=[0.05, 0.95])
    df['Anomaly_Label'] = np.where(flip_anomaly, 1 - df['Anomaly_Label'], df['Anomaly_Label'])
    
    flip_failure = np.random.choice([True, False], num_records, p=[0.05, 0.95])
    df['Failure_Label'] = np.where(flip_failure, 1 - df['Failure_Label'], df['Failure_Label'])
    
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    df.to_csv(output_path, index=False)
    print(f"Dataset successfully generated and saved to {output_path}")

if __name__ == '__main__':
    generate_comprehensive_dataset(r'g:\Rural Connectivity\data\Dataset\Rural_Telemetry_Comprehensive.csv')
