# GenAI-Enabled Predictive Monitoring and Maintenance Framework for Rural Digital Connectivity Networks

An end-to-end operational Network Operations Center (NOC) and predictive maintenance platform designed for rural cellular and backhaul infrastructure. The system features a **real-time 5-second simulation pipeline**, **multi-task machine learning inference**, **GenAI diagnostic assistant**, **deduplicated alerting**, **continuous prediction history persistence**, and an **interactive React dashboard**.

---

## 1. System Architecture

```mermaid
flowchart TD
    A["Historical Datasets<br/>signal_metrics.csv & Rural_Telemetry_Comprehensive.csv"] --> B["5-Second Simulation Pipeline<br/>(Realistic Distributions & Patterns)"]
    B -->|Labeled as SIMULATED| C["ML Preprocessing & Inference Engine<br/>(Random Forest + Isolation Forest + PyTorch MLP)"]
    C -->|Normal / Low / Critical & Confidence Score| D["GenAI Diagnostic Assistant<br/>(LLM API / Local Model / Deterministic Rule Fallback)"]
    D --> E["Alert Generation & Deduplication Engine"]
    E -->|Suppress Duplicates & Track Ongoing Ticks| F["SQLite Database<br/>towers, alerts, prediction_history"]
    D --> F
    F --> G["FastAPI NOC Backend<br/>(http://localhost:8000)"]
    G -->|Auto-Poll Every 5s| H["React Vite Dashboard<br/>(http://localhost:5173)"]
```

---

## 2. Key Framework Features

### A. Real-Time 5-Second Simulation Pipeline
- **Continuous Generation:** Produces a new synthetic network telemetry measurement every 5 seconds.
- **Dataset-Derived Distributions:** Calibrated directly against `signal_metrics.csv` and `Rural_Telemetry_Comprehensive.csv` parameters:
  - *Normal Operation (68%):* Signal Strength: -75 to -88 dBm, Latency: 25 to 55 ms, Throughput: 18 to 48 Mbps, Packet Loss: 0.1 to 0.8%.
  - *Low Condition / Stress (22%):* Signal Strength: -89 to -94 dBm, Latency: 75 to 110 ms, Throughput: 5 to 14 Mbps, Packet Loss: 1.2 to 2.8%.
  - *Critical Incidents (10%):* Signal Strength: -96 to -108 dBm, Latency: 125 to 185 ms, Throughput: 0.5 to 2.2 Mbps, Packet Loss: 3.2 to 6.5%.
- **Simulation Transparency:** Every generated measurement explicitly carries:
  - `is_simulated: true`
  - `data_source: "SIMULATED TELEMETRY PIPELINE (Dataset-derived synthetic stream)"`
  - `disclaimer: "Simulated condition for monitoring evaluation; not an actual live network outage."`

### B. Machine Learning Preprocessing & Prediction
- **Trained Model Execution:** Each measurement is preprocessed and evaluated through the trained `RandomForestClassifier` (`rf_classifier.joblib`) combined with `IsolationForest` (`isolation_forest.joblib`) and `TelemetryPredictorMLP` (`telemetry_predictor_model.pth`).
- **Standardized Outputs:** Predicts condition as strictly `Normal`, `Low`, or `Critical`.
- **Model Confidence Scores:** Directly derived from `predict_proba()` (e.g., `96.5%`) and displayed only when supported by the model.
- **Fail-Safe Fallback:** If model artifacts fail to load or feature schemas mismatch, the system logs the issue and engages a 3GPP standards-calibrated fallback engine.

### C. GenAI Diagnostic Assistant
- **Multi-Tiered Routing:**
  1. *OpenAI API:* Uses `OPENAI_API_KEY` (e.g. `gpt-4o-mini`) if set in environment.
  2. *Google Gemini API:* Uses `GEMINI_API_KEY` if set.
  3. *Local LLM:* Queries local Ollama or LM Studio endpoint (`http://localhost:11434/v1` or `http://localhost:1234/v1`) if reachable.
  4. *Rule-Based Expert Fallback:* Uses a clearly labeled deterministic NOC expert system fallback (`[GenAI Rule-Based Fallback]`) when no external API is configured.
- **Structured Explanations:**
  - *Condition Summary:* Operational analysis of why the tower was classified as `Normal`, `Low`, or `Critical`.
  - *Measurement Evidence:* Specific telemetry causes (RF attenuation, microwave link jitter, sector PRB exhaustion, weather attenuation).
  - *Maintenance Recommendations:* Prioritized, actionable checklists for dispatching field technicians.

### D. Incident Deduplication & Alert Management
- **Duplicate Suppression:** For ongoing `Low` and `Critical` conditions on the same tower, duplicate alert rows are suppressed.
- **Ongoing Cycle Tracking:** Increments `occurrence_count`, tracks `first_detected` and `last_updated`, and updates telemetry snapshots.
- **Severity Escalation:** Automatically escalates incident severity from `LOW` to `CRITICAL` if degradation worsens.
- **Prediction History:** Stores complete telemetry snapshots, predictions, confidence scores, and GenAI explanations in SQLite table `prediction_history`.

### E. Location Records & Strict Data Integrity
- **Authentic Dataset Records:** Tower IDs and locality names are strictly derived from project datasets (e.g. `TWR-100` to `TWR-119` in Patna/Bihar region).
- **Karnataka Telecom Circles:** Verified Karnataka circle operator data (Airtel, Jio, BSNL, Vodafone Idea) is loaded from `MCC-MNC India.csv`.
- **Integrity Guarantee:** In accordance with strict data integrity rules, unrecorded Karnataka villages or live telecom readings are **never fabricated**. All live telemetry is clearly tagged as simulated.

---

## 3. Installation & Quick Startup

### Prerequisites
- Python 3.11+
- Node.js 18+ and npm

### Step 1: Start Backend (FastAPI NOC API)
Open a PowerShell terminal and run:
```powershell
cd "G:\Rural Connectivity\backend"

# Activate the virtual environment
.\venv\Scripts\activate

# Install requirements (if needed)
pip install -r requirements.txt

# Start the FastAPI server
uvicorn main:app --host 0.0.0.0 --port 8000
```
*The API server will start at `http://localhost:8000`. The 5-second simulation pipeline automatically starts on startup.*

### Step 2: Start Frontend (React Vite Dashboard)
Open a second PowerShell terminal and run:
```powershell
cd "G:\Rural Connectivity\frontend"

# Start the Vite development server
npm run dev -- --host 0.0.0.0 --port 5173
```
*The dashboard will be available at `http://localhost:5173`.*

### Step 3: Start Technician Portal (Separate Frontend Website)
Open a third PowerShell terminal and run:
```powershell
cd "G:\Rural Connectivity\frontend-technician"

# Start the Technician Portal Vite server (Port 5174)
npm run dev -- --host 0.0.0.0 --port 5174
```
*The Technician Portal will be available at `http://localhost:5174`.*

**Registered Technician Accounts:**
- `tech_patna1` (Rajesh Kumar) / Password: `Tech@2026` (Patna Division - RF / 5G)
- `tech_patna2` (Priya Sharma) / Password: `Tech@2026` (Patna Division - Microwave Backhaul)
- `tech_bhojpur1` (Amit Singh) / Password: `Tech@2026` (Bhojpur Division - Power / RF)
- `tech_gaya1` (Vikram Verma) / Password: `Tech@2026` (Gaya Division - Fiber / Microwave)
- `admin` (NOC Lead Administrator) / Password: `Admin@2026`

---

## 4. Key Endpoints Reference

| Endpoint | Method | Description |
| :--- | :--- | :--- |
| `GET /` | GET | NOC health status, ML model status, simulation state |
| `POST /api/auth/login` | POST | Technician & Admin authentication (PBKDF2-SHA256, returns Bearer token) |
| `GET /api/technicians/my-tasks` | GET | Strict tenant-isolated tasks assigned to authenticated technician |
| `GET /api/technicians/tasks/{id}` | GET | Technician task detail with GenAI checklist (403 if unauthorized) |
| `POST /api/technicians/tasks/{id}/accept` | POST | Technician accepts assigned work order |
| `POST /api/technicians/tasks/{id}/status` | POST | Technician updates status to `EN_ROUTE` or `IN_PROGRESS` |
| `POST /api/technicians/tasks/{id}/report` | POST | Submits maintenance report and evaluates empirical 3GPP recovery |
| `POST /api/technicians/my-location` | POST | Updates live permitted coordinates via Geolocation API |
| `GET /api/tasks` | GET | Admin view of all maintenance tasks with filters |
| `POST /api/tasks/{id}/assign` | POST | Admin assigns/reassigns task to eligible technician |
| `POST /api/tasks/{id}/verify-recovery` | POST | Ad-hoc recovery check against current live telemetry |
| `GET /api/technicians` | GET | Technician operational roster, availability, workload, and location |
| `GET /api/events` | GET | Server-Sent Events (SSE) real-time stream synchronizing both frontends |
| `GET /api/simulation/latest` | GET | Most recent 5-second simulated telemetry event with predictions and GenAI diagnosis |
| `GET /api/simulation/history` | GET | Stream of recent 5-second simulated telemetry measurements |
| `GET /api/simulation/status` | GET | Simulation state (`running`/`paused`), intervals (5s), total ticks |
| `POST /api/simulation/toggle` | POST | Pause / resume the 5-second simulation pipeline |
| `POST /api/simulation/step` | POST | Manually trigger a single simulation step on demand |
| `GET /api/towers` | GET | Real-time status, condition, confidence, and telemetry of all 20 monitored nodes |
| `GET /api/alerts` | GET | Active alerts with deduplication counters and ongoing cycle tracking |
| `POST /api/alerts/{id}/resolve`| POST | Mark an active alert incident as resolved |
| `GET /api/predictions` | GET | Persisted prediction history records from SQLite |
| `POST /api/predict` | POST | Interactive ML inference and GenAI evaluation for custom metrics |
| `GET /api/location-records` | GET | Authentic dataset locality records and Karnataka circle documentation |

---

## 5. How to Demonstrate the Framework

1. **Observe the Real-Time 5-Second Simulation:**
   - Open `http://localhost:5173` in your browser.
   - Watch the top simulation banner update every 5 seconds with a pulsing green indicator.
   - Note the clear `SIMULATED DATA` badge, node ID, telemetry readings, predicted condition (`Normal` / `Low` / `Critical`), model confidence score, and GenAI summary.
2. **Interact with Simulation Controls:**
   - Click the **Pause Stream** / **Resume Stream** button to halt and restart the background pipeline.
   - Click **Step** to manually pulse an immediate synthetic telemetry measurement.
3. **Inspect the Village Connectivity Map:**
   - Navigate to the **Village Map** tab.
   - Click any tower marker (Green for Normal, Yellow for Low, Red for Critical) to inspect its live signal, latency, throughput, confidence score, and full GenAI maintenance diagnosis.
4. **Demonstrate Incident Deduplication in Alerts:**
   - Go to the **Alerts** tab.
   - Observe how ongoing incidents display `Deduplicated: X ticks (Xs ongoing)` instead of flooding the operator with duplicate rows.
   - Click **Resolve Incident** to clear an alert in real time.
5. **Test the Interactive AI Prediction Sandbox:**
   - Go to the **AI Predictions** tab.
   - View the live prediction history table continuously updated from the 5-second pipeline.
   - In the **Interactive Sandbox**, enter custom degraded values (e.g. Signal: `-102 dBm`, Latency: `160 ms`, Throughput: `1.2 Mbps`, Weather: `Storm`).
   - Click **Run ML & GenAI Analysis** to see immediate `Critical` classification, model confidence, and GenAI remediation advice.


**To run all three Admin Protal,Technician Portal and Backend**

1. Open your terminal in the project root:
   cd "D:\Maintain\Rural Connectivity"
2. Run the cleanup script first to clear any stuck ports:
   .\stop_all.bat
3. Run the automated starter:
   .\start_all.bat
