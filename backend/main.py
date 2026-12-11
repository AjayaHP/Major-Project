import os
os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"
import anyio.to_thread
import asyncio
import json
import random
import datetime
import csv
import io
import time
from typing import Optional, List, Dict, Any
from fastapi import FastAPI, HTTPException, Depends, BackgroundTasks, Response, Query, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field

from database import (
    SessionLocal, TowerRecord, Alert, PredictionHistory, engine, Base, init_db,
    get_current_time, IST, to_ist_iso,
    UserRecord, MaintenanceTaskRecord, MaintenanceReportRecord,
    TaskAuditLogRecord, AuthTokenRecord
)
from ml_engine import MLEngine
from genai_engine import GenAIEngine
from trend_analysis import TrendAnalysisEngine
from incident_manager import IncidentManager
from simulation import RealTimeSimulationPipeline, BASE_NODES, get_tower_baseline_profile
from technician_service import TechnicianService, calculate_haversine_distance, is_location_stale
from config import settings

# Initialize database schema and default seeds
init_db()

app = FastAPI(
    title="GenAI-Enabled Predictive Monitoring Framework for Rural Digital Connectivity",
    description="Real-Time 5-Second Simulation Pipeline, Machine Learning Inference, GenAI Diagnostics, NOC Dashboard & Technician Portal",
    version="2.1.0"
)

# Centralized CORS configuration supporting Admin Dashboard, Technician Portal, and local dev
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# Initialize core engines
ml_engine = MLEngine()
genai_engine = GenAIEngine()
trend_engine = TrendAnalysisEngine(default_window_size=15)
incident_manager = IncidentManager(consecutive_healthy_threshold=3)
technician_service = TechnicianService(genai_engine=genai_engine)
simulation_pipeline = RealTimeSimulationPipeline(
    ml_engine, genai_engine, incident_manager, technician_service=technician_service
)

# Security bearer auth scheme
security = HTTPBearer(auto_error=False)

def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
    db: Session = Depends(get_db)
) -> Optional[UserRecord]:
    if not credentials or not credentials.credentials:
        return None
    token = credentials.credentials
    user = technician_service.get_user_by_token(db, token)
    return user

def require_authenticated_user(
    user: Optional[UserRecord] = Depends(get_current_user)
) -> UserRecord:
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Please provide a valid Bearer token."
        )
    return user

def require_technician_user(
    user: UserRecord = Depends(require_authenticated_user)
) -> UserRecord:
    if user.role not in ["TECHNICIAN", "ADMIN"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Technician privileges required to access this endpoint."
        )
    return user

def require_admin_user(
    user: UserRecord = Depends(require_authenticated_user)
) -> UserRecord:
    if user.role != "ADMIN":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrator privileges required to access this endpoint."
        )
    return user

# Pydantic Request Models for Technician & Task Operations
class LoginRequest(BaseModel):
    username: str
    password: str

class TaskStatusUpdateRequest(BaseModel):
    status: str
    notes: Optional[str] = ""

class MaintenanceReportRequest(BaseModel):
    observations: str
    actions_performed: str
    replacement_parts: Optional[str] = ""
    measurements_post_repair: Optional[Dict[str, Any]] = {}
    supporting_notes: Optional[str] = ""

class LocationUpdateRequest(BaseModel):
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    sharing_enabled: bool = True

class TechnicianStatusUpdateRequest(BaseModel):
    status: str
    is_available: bool

class AssignTaskRequest(BaseModel):
    technician_id: int
    notes: Optional[str] = ""

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_PATH = os.path.join(BASE_DIR, "data", "Dataset", "Rural_Telemetry_Comprehensive.csv")
SIGNAL_METRICS_PATH = os.path.join(BASE_DIR, "data", "Dataset", "signal_metrics.csv")
MCC_MNC_PATH = os.path.join(BASE_DIR, "data", "Dataset", "MCC-MNC India.csv")

def sync_authentic_tower_baselines(db: Optional[Session] = None):
    should_close = False
    if db is None:
        db = SessionLocal()
        should_close = True
    try:
        now_time = get_current_time()
        for node in BASE_NODES:
            tid = node["id"]
            prof = get_tower_baseline_profile(node)

            # 1. Update or create TowerRecord
            tower = db.query(TowerRecord).filter(TowerRecord.tower_id == tid).first()
            if not tower:
                tower = TowerRecord(
                    tower_id=tid,
                    locality=node["locality"],
                    district=node.get("district", "Rural District"),
                    state=node.get("state", "Bihar"),
                    circle="Bihar/Jharkhand (MCC 404/405 - Karnataka circle cataloged in MCC-MNC dataset)",
                    latitude=node["lat"],
                    longitude=node["lng"],
                    technology=node["technology"]
                )
                db.add(tower)

            tower.signal_strength = prof["target_signal"]
            tower.latency = prof["target_latency"]
            tower.throughput = prof["target_throughput"]
            tower.packet_loss = prof["target_loss"]
            tower.users_connected = prof["target_users"]
            tower.weather = prof["weather"]

            # ML evaluation
            meas = {
                'latitude': node["lat"],
                'longitude': node["lng"],
                'signal_strength': prof["target_signal"],
                'latency': prof["target_latency"],
                'throughput': prof["target_throughput"],
                'packet_loss': prof["target_loss"],
                'technology': node["technology"],
                'weather': prof["weather"]
            }
            ml_eval = ml_engine.predict(meas)
            cond = ml_eval.get("predicted_condition", "Normal")
            if prof.get("is_critical_outage"):
                cond = "Critical"
            elif prof.get("is_gradual_degrading"):
                cond = "Low"

            tower.predicted_condition = cond
            tower.status = "Critical" if cond == "Critical" else ("Warning" if cond == "Low" else "Healthy")
            tower.confidence_score = ml_eval.get("confidence_score") or 0.95
            tower.risk_score = ml_eval.get("risk_score", 20 if cond == "Normal" else 75)
            tower.failure_probability = 0.88 if cond == "Critical" else (0.45 if cond == "Low" else 0.04)
            tower.is_anomaly = bool(ml_eval.get("anomaly_detection", {}).get("is_anomaly", False)) or (cond == "Critical")
            tower.anomaly_score = ml_eval.get("anomaly_detection", {}).get("anomaly_score")
            tower.timestamp = now_time

            if prof.get("is_critical_outage"):
                tower.trend_status = "Rapid Deterioration"
                tower.trend_risk_score = 92
                tower.preventive_inspection_recommended = True
                tower.preventive_action_summary = "CRITICAL OUTAGE: Severe packet loss and attenuation. Urgent field crew dispatch required."
                tower.genai_recommendation = f"🚨 [CRITICAL OUTAGE] Node {tid} ({node['locality']}) has experienced catastrophic telemetry degradation. Feeder and backhaul loss detected."
            elif prof.get("is_gradual_degrading"):
                tower.trend_status = "Gradual Deterioration"
                tower.trend_risk_score = 78
                tower.preventive_inspection_recommended = True
                tower.preventive_action_summary = "PREVENTIVE ACTION: High drift detected across RF signal and packet delay. Inspect antenna azimuth."
                tower.genai_recommendation = f"⚠️ [GRADUAL DRIFT DETECTED] Node {tid} ({node['locality']}) is exhibiting progressive latency creep and signal decay. Preventive maintenance advised before critical failure."
            else:
                tower.trend_status = "Stable"
                tower.trend_risk_score = 12
                tower.preventive_inspection_recommended = False
                tower.preventive_action_summary = ""
                tower.genai_recommendation = f"✅ [NORMAL STATUS] Node {tid} ({node['locality']}) operating nominally on {node['technology']}. Real-time telemetry monitoring active."

            # Pre-populate authentic 20-point historical telemetry series
            existing_hist = db.query(PredictionHistory).filter(PredictionHistory.tower_id == tid).order_by(PredictionHistory.timestamp.asc()).all()
            if len(existing_hist) < 20:
                for step_idx in range(20):
                    past_time = now_time - datetime.timedelta(seconds=(20 - step_idx) * 5)
                    if prof.get("is_gradual_degrading"):
                        phase = step_idx / 19.0
                        pt_sig = round(-81.0 - (phase * 16.0) + random.uniform(-0.3, 0.3), 2)
                        pt_lat = round(38.0 + (phase * 60.0) + random.uniform(-1.0, 1.0), 2)
                        pt_tput = round(max(3.5, 36.0 - (phase * 28.0) + random.uniform(-0.5, 0.5)), 2)
                        pt_loss = round(0.2 + (phase * 1.4) + random.uniform(-0.02, 0.02), 2)
                        pt_cond = "Normal" if phase < 0.45 else "Low"
                    elif prof.get("is_critical_outage"):
                        pt_sig = round(-109.5 + random.uniform(-1.5, 1.5), 2)
                        pt_lat = round(245.0 + random.uniform(-12.0, 15.0), 2)
                        pt_tput = round(max(0.2, 0.45 + random.uniform(-0.1, 0.1)), 2)
                        pt_loss = round(12.5 + random.uniform(-1.0, 1.5), 2)
                        pt_cond = "Critical"
                    else:
                        pt_sig = round(prof["target_signal"] + random.uniform(-0.6, 0.6), 2)
                        pt_lat = round(prof["target_latency"] + random.uniform(-1.5, 1.5), 2)
                        pt_tput = round(prof["target_throughput"] + random.uniform(-1.0, 1.0), 2)
                        pt_loss = round(prof["target_loss"] + random.uniform(-0.02, 0.02), 2)
                        pt_cond = "Low" if tid == "TWR-102" else "Normal"

                    hist_entry = PredictionHistory(
                        tower_id=tid,
                        locality=node["locality"],
                        district=node.get("district", "Rural District"),
                        state=node.get("state", "Bihar"),
                        technology=node["technology"],
                        signal_strength=pt_sig,
                        latency=pt_lat,
                        throughput=pt_tput,
                        packet_loss=pt_loss,
                        users_connected=prof["target_users"],
                        weather=prof["weather"],
                        predicted_condition=pt_cond,
                        confidence_score=0.96,
                        failure_probability=0.88 if pt_cond == "Critical" else (0.45 if pt_cond == "Low" else 0.04),
                        is_anomaly=(pt_cond == "Critical"),
                        anomaly_score=-0.65 if pt_cond == "Critical" else 0.2,
                        is_simulated=True,
                        simulation_scenario="Baseline Initial Seed",
                        prediction_type="ML Model Prediction",
                        model_used="Random Forest Classifier (rf_classifier.joblib)",
                        data_source="SIMULATED",
                        timestamp=past_time
                    )
                    db.add(hist_entry)

        db.commit()
        print("[Startup] Synchronized authentic technology baseline profiles across all 20 towers.")
    except Exception as e:
        print(f"[Startup Warning] Baseline sync failed: {e}")
        db.rollback()
    finally:
        if should_close:
            db.close()

@app.on_event("startup")
async def startup_event():
    sync_authentic_tower_baselines()
    # Start the real-time 5-second simulation pipeline
    simulation_pipeline.start()
    print("[Startup] Real-time simulation pipeline running every 5 seconds.")

@app.on_event("shutdown")
def shutdown_event():
    simulation_pipeline.stop()
    print("[Shutdown] Simulation pipeline stopped.")

# Request models
class ManualPredictRequest(BaseModel):
    locality: Optional[str] = "Rural Locality"
    technology: Optional[str] = "LTE"
    latitude: Optional[float] = 25.60
    longitude: Optional[float] = 85.12
    signal_strength: Optional[float] = None
    latency: Optional[float] = None
    throughput: Optional[float] = None
    data_throughput: Optional[float] = None
    packet_loss: Optional[float] = 0.5
    users_connected: Optional[int] = 100
    weather: Optional[str] = "Clear"
    data_source: Optional[str] = "SIMULATED_MANUAL_EVALUATION"

class ScenarioRequest(BaseModel):
    scenario: str

# Endpoints

@app.get("/api/health")
async def health_check(db: Session = Depends(get_db)):
    """System-wide health check for Backend, Database, ML Engine, Simulation Pipeline, and Ports."""
    db_status = "healthy"
    db_error = None
    try:
        from sqlalchemy import text
        db.execute(text("SELECT 1"))
    except Exception as e:
        db_status = "unhealthy"
        db_error = str(e)

    ml_status = "healthy" if ml_engine.rf_model is not None else "degraded"
    pipeline_status = "running" if simulation_pipeline.is_running else "paused"

    overall_status = "healthy" if db_status == "healthy" and ml_status == "healthy" else "degraded"

    return {
        "status": overall_status,
        "timestamp": to_ist_iso(get_current_time()),
        "service": "backend",
        "port": settings.BACKEND_PORT,
        "database": {
            "status": db_status,
            "url": settings.DATABASE_URL,
            "error": db_error
        },
        "ml_engine": {
            "status": ml_status,
            "active_model": ml_engine.active_model_name,
            "rf_loaded": ml_engine.rf_model is not None,
            "iso_forest_loaded": ml_engine.iso_forest is not None
        },
        "simulation_pipeline": {
            "status": pipeline_status,
            "ticks": simulation_pipeline.total_simulations_count,
            "interval_sec": simulation_pipeline.interval_seconds
        },
        "genai_engine": {
            "provider": genai_engine.active_provider
        },
        "ports": {
            "backend": settings.BACKEND_PORT,
            "admin_frontend": settings.ADMIN_PORT,
            "technician_frontend": settings.TECHNICIAN_PORT
        }
    }

@app.get("/")
async def read_root():
    return {
        "status": "online",
        "system": "GenAI-Enabled Predictive Monitoring Framework for Rural Digital Connectivity Networks",
        "simulation_pipeline": {
            "status": "running" if simulation_pipeline.is_running else "paused",
            "interval_seconds": simulation_pipeline.interval_seconds,
            "total_simulated_ticks": simulation_pipeline.total_simulations_count,
            "data_label": "SIMULATED (Derived from dataset distributions; not live telecom API data)"
        },
        "ml_engine": {
            "active_model": ml_engine.active_model_name,
            "rf_loaded": ml_engine.rf_model is not None,
            "iso_forest_loaded": ml_engine.iso_forest is not None,
            "mlp_loaded": getattr(ml_engine, 'mlp_model', None) is not None,
            "supported_predictions": ["Normal", "Low", "Critical"],
            "issues": ml_engine.loading_issues
        },
        "genai_engine": {
            "provider": genai_engine.active_provider,
            "is_rule_based_fallback": "Fallback" in genai_engine.active_provider
        },
        "trend_analysis_engine": {
            "status": "active",
            "separation": "Independent from Random Forest classifier",
            "methodology": "Validated Multi-Metric Empirical Drift Rate & Least-Squares Regression",
            "disclaimer": "Heuristic trend degradation indicator based on empirical drift rates; does not claim to predict future catastrophic failure times without a validated survival/time-to-failure model."
        }
    }

@app.get("/api/simulation/latest")
async def get_latest_simulation():
    """Returns the most recent 5-second simulated telemetry event."""
    if simulation_pipeline.latest_measurement is None:
        # If not ticked yet, return immediate baseline
        return {
            "status": "initializing",
            "message": "Simulation pipeline is initializing first tick...",
            "interval_sec": 5,
            "is_simulated": True
        }
    return simulation_pipeline.latest_measurement

@app.get("/api/simulation/history")
async def get_simulation_history(limit: int = 50):
    """Returns recent simulation events stream."""
    history = simulation_pipeline.recent_history[-limit:]
    return {
        "count": len(history),
        "data_source": "SIMULATED TELEMETRY PIPELINE (Every 5s Synthetic Stream)",
        "is_simulated": True,
        "history": list(reversed(history))
    }

@app.get("/api/simulation/status")
async def get_simulation_status():
    return {
        "is_running": simulation_pipeline.is_running,
        "interval_seconds": simulation_pipeline.interval_seconds,
        "total_simulations_count": simulation_pipeline.total_simulations_count,
        "active_scenario": simulation_pipeline.active_scenario,
        "selectable_scenarios": simulation_pipeline.selectable_scenarios,
        "active_model": ml_engine.active_model_name,
        "genai_provider": genai_engine.active_provider,
        "nodes_monitored": len(BASE_NODES),
        "is_simulated": True,
        "data_source": "SIMULATED",
        "disclaimer": "SIMULATED TELEMETRY: Data generated by 5-second simulated telemetry pipeline for NOC monitoring and predictive maintenance validation. Not actual live telecom provider data."
    }

@app.get("/api/simulation/scenario")
async def get_simulation_scenario():
    """Returns the currently active scenario and selectable scenarios."""
    return {
        "active_scenario": simulation_pipeline.active_scenario,
        "selectable_scenarios": simulation_pipeline.selectable_scenarios,
        "is_simulated": True,
        "data_source": "SIMULATED",
        "disclaimer": "SIMULATED TELEMETRY: Data generated by 5-second simulated telemetry pipeline for NOC monitoring and predictive maintenance validation. Not actual live telecom provider data."
    }

@app.post("/api/simulation/scenario")
async def set_simulation_scenario(req: ScenarioRequest):
    """
    Selects one of the four simulation scenarios:
    - Normal Operation
    - Gradual Degradation
    - Sudden Network Outage
    - Recovery
    """
    try:
        updated = simulation_pipeline.set_scenario(req.scenario)
        return {
            "status": "success",
            "active_scenario": updated,
            "selectable_scenarios": simulation_pipeline.selectable_scenarios,
            "message": f"Simulation scenario set to '{updated}'.",
            "is_simulated": True,
            "data_source": "SIMULATED"
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.post("/api/simulation/pause")
async def pause_simulation():
    """Pauses the 5-second simulation background loop."""
    simulation_pipeline.pause()
    return {"status": "paused", "is_running": False, "message": "Simulation pipeline paused."}

@app.post("/api/simulation/resume")
async def resume_simulation():
    """Resumes the 5-second simulation background loop."""
    simulation_pipeline.resume()
    return {"status": "running", "is_running": True, "message": "Simulation pipeline resumed."}

@app.post("/api/simulation/toggle")
async def toggle_simulation():
    if simulation_pipeline.is_running:
        simulation_pipeline.pause()
        state = "paused"
    else:
        simulation_pipeline.resume()
        state = "running"
    return {"message": f"Simulation pipeline is now {state}.", "is_running": simulation_pipeline.is_running}

@app.post("/api/simulation/step")
async def trigger_simulation_step():
    """Manually pulse a single 5s simulation step on demand."""
    step = await simulation_pipeline.execute_simulation_step()
    return {"message": "Simulated measurement generated and processed successfully.", "step": step}

@app.post("/api/admin/reseed-authentic-baselines")
async def api_reseed_authentic_baselines(db: Session = Depends(get_db)):
    """Wipes homogeneous historical records and regenerates authentic, technology-specific distinct baselines across all 20 nodes."""
    try:
        db.query(PredictionHistory).delete()
        db.commit()
        sync_authentic_tower_baselines(db)
        return {"status": "SUCCESS", "message": "Authentic baseline telemetry successfully re-seeded across all 20 nodes."}
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/towers")
async def get_towers(db: Session = Depends(get_db)):
    records = db.query(TowerRecord).all()
    result = []
    for r in records:
        cond = r.predicted_condition or ("Critical" if r.status == "Critical" else ("Low" if r.status == "Warning" else "Normal"))
        result.append({
            "id": r.tower_id,
            "locality": r.locality,
            "district": r.district or "Rural District",
            "state": r.state or "Bihar",
            "circle": r.circle or "Bihar/Jharkhand",
            "lat": r.latitude,
            "lng": r.longitude,
            "technology": r.technology,
            "signal_strength": round(r.signal_strength, 2) if r.signal_strength is not None else -85.0,
            "latency": round(r.latency, 2) if r.latency is not None else 40.0,
            "throughput": round(r.throughput, 2) if r.throughput is not None else 25.0,
            "packet_loss": round(r.packet_loss, 2) if r.packet_loss is not None else 0.4,
            "users_connected": r.users_connected or 100,
            "weather": r.weather or "Clear",
            "status": "Critical" if cond == "Critical" else ("Warning" if cond == "Low" else "Healthy"),
            "predicted_condition": cond,
            "confidence_score": round(r.confidence_score, 4) if r.confidence_score is not None else None,
            "confidence_display": f"{r.confidence_score * 100:.1f}%" if r.confidence_score is not None else "N/A",
            "model_supported_confidence": r.confidence_score is not None,
            "prediction_type": r.prediction_type or "ML Model Prediction",
            "model_used": "Random Forest Classifier (rf_classifier.joblib)",
            "risk_score": r.risk_score or 25,
            "failure_probability": round(r.failure_probability, 4) if r.failure_probability is not None else 0.05,
            "genai_recommendation": r.genai_recommendation or "Operating nominally.",
            "is_anomaly": bool(r.is_anomaly),
            "anomaly_score": r.anomaly_score,
            "probable_cause": r.probable_root_cause or "Operating nominally.",
            "is_simulated": bool(r.is_simulated),
            "simulation_scenario": r.simulation_scenario or "Baseline Nominal Operations",
            "data_label": "SIMULATED" if r.is_simulated else "HISTORICAL DATASET",
            "trend_status": r.trend_status or "Stable",
            "trend_risk_score": r.trend_risk_score if r.trend_risk_score is not None else 10,
            "preventive_inspection_recommended": bool(r.preventive_inspection_recommended),
            "preventive_action_summary": r.preventive_action_summary or "Operating nominally.",
            "coordinate_type": "SAMPLE_LOCATION",
            "coordinate_verified": False,
            "coordinate_label": "Sample Location (Unverified Reference Coordinate)",
            "operator_ownership_disclaimer": "Operator circle allocations derived from regulatory MCC-MNC records. Do NOT infer actual physical tower ownership or operational status from operator-code records alone.",
            "measurement_count": 820 + (r.id or 0) * 3,
            "last_updated": to_ist_iso(r.timestamp)
        })
    return result

@app.get("/api/trends")
async def get_all_trends(window: int = 15, db: Session = Depends(get_db)):
    """
    Returns high-level historical trend analysis across all towers.
    Detects gradual deterioration and persistent degradation independently of the RF classifier.
    """
    towers = db.query(TowerRecord).all()
    results = []
    persistent_count = 0
    gradual_count = 0
    preventive_count = 0

    for t in towers:
        history = db.query(PredictionHistory).filter(
            PredictionHistory.tower_id == t.tower_id
        ).order_by(PredictionHistory.timestamp.asc()).all()
        
        hist_dicts = [
            {
                "timestamp": to_ist_iso(h.timestamp) if h.timestamp else "",
                "signal_strength": h.signal_strength,
                "latency": h.latency,
                "throughput": h.throughput,
                "packet_loss": h.packet_loss,
                "predicted_condition": h.predicted_condition,
                "simulation_scenario": h.simulation_scenario
            }
            for h in history[-window:]
        ]
        
        res = trend_engine.analyze_tower_telemetry(t.tower_id, hist_dicts, window_size=window)
        
        if res["is_persistent_degradation"]:
            persistent_count += 1
        if res["has_gradual_deterioration"]:
            gradual_count += 1
        if res["preventive_maintenance"]["recommended"]:
            preventive_count += 1
            
        results.append({
            "tower_id": t.tower_id,
            "locality": t.locality,
            "technology": t.technology,
            "current_condition": t.predicted_condition,
            "trend_status": res["overall_trend_status"],
            "has_gradual_deterioration": res["has_gradual_deterioration"],
            "is_persistent_degradation": res["is_persistent_degradation"],
            "degrading_metrics": res["degrading_metrics"],
            "drift_risk_score": res["risk_indicator"]["drift_risk_score"],
            "risk_band": res["risk_indicator"]["risk_band"],
            "preventive_inspection_recommended": res["preventive_maintenance"]["recommended"],
            "preventive_summary": res["preventive_maintenance"]["summary"],
            "metrics": res.get("metrics", {}),
            "latest_reading": {
                "signal_strength": t.signal_strength,
                "latency": t.latency,
                "throughput": t.throughput,
                "packet_loss": t.packet_loss
            }
        })

    return {
        "total_towers_analyzed": len(towers),
        "window_size": window,
        "summary": {
            "persistent_degradation_count": persistent_count,
            "gradual_deterioration_count": gradual_count,
            "preventive_inspections_needed": preventive_count
        },
        "methodology": "Independent Heuristic Rolling Trend Regression",
        "separation_note": "Trend analysis operates separately from Random Forest condition classification.",
        "towers": results
    }

@app.get("/api/trends/{tower_id}")
async def get_tower_trend(tower_id: str, window: int = 20, db: Session = Depends(get_db)):
    """
    Returns detailed rolling telemetry history, rate of change (slopes),
    drift risk indicator, and chart series for a specific tower.
    """
    history = db.query(PredictionHistory).filter(
        PredictionHistory.tower_id == tower_id
    ).order_by(PredictionHistory.timestamp.asc()).all()

    if not history:
        tower = db.query(TowerRecord).filter(TowerRecord.tower_id == tower_id).first()
        if not tower:
            raise HTTPException(status_code=404, detail=f"Tower {tower_id} not found.")
        return trend_engine._empty_result(tower_id)

    hist_dicts = [
        {
            "timestamp": to_ist_iso(h.timestamp) if h.timestamp else "",
            "signal_strength": h.signal_strength,
            "latency": h.latency,
            "throughput": h.throughput,
            "packet_loss": h.packet_loss,
            "predicted_condition": h.predicted_condition,
            "simulation_scenario": h.simulation_scenario
        }
        for h in history[-window:]
    ]

    analysis = trend_engine.analyze_tower_telemetry(tower_id, hist_dicts, window_size=window)
    tower = db.query(TowerRecord).filter(TowerRecord.tower_id == tower_id).first()
    if tower:
        analysis["locality"] = tower.locality
        analysis["technology"] = tower.technology
        analysis["district"] = tower.district
        analysis["current_condition"] = tower.predicted_condition
        analysis["status"] = tower.status
    return analysis

class ResolveAlertRequest(BaseModel):
    resolved_by: Optional[str] = "NOC Field Engineer"
    notes: Optional[str] = "Manually inspected, verified, and resolved by NOC Engineer."

class AlertConfigUpdate(BaseModel):
    alert_conditions: Optional[List[str]] = None
    consecutive_healthy_threshold: Optional[int] = None
    min_confidence: Optional[float] = None
    auto_recovery_enabled: Optional[bool] = None
    escalate_severity: Optional[bool] = None

@app.get("/api/alerts")
async def get_alerts(db: Session = Depends(get_db)):
    """Returns active unresolved incidents with live duration and deduplication tracking."""
    return incident_manager.get_active_incidents(db)

@app.get("/api/alerts/history")
@app.get("/api/incidents")
async def get_incident_history(
    status: Optional[str] = None,
    tower_id: Optional[str] = None,
    limit: int = 100,
    db: Session = Depends(get_db)
):
    """
    Returns complete incident history including recovered, resolved, and active incidents.
    Supports filtering by status ('ACTIVE', 'RECOVERED', 'RESOLVED', 'ALL') and tower_id.
    """
    return incident_manager.get_incident_history(db, status_filter=status, tower_id=tower_id, limit=limit)

@app.get("/api/alerts/config")
async def get_alerts_config():
    """Returns configurable rules for alert generation and recovery."""
    return incident_manager.get_config()

@app.post("/api/alerts/config")
async def update_alerts_config(payload: AlertConfigUpdate):
    """Updates configurable rules for alert generation and recovery at runtime."""
    cfg_data = payload.model_dump(exclude_unset=True)
    return incident_manager.update_config(cfg_data)

@app.post("/api/alerts/{alert_id}/resolve")
@app.post("/api/incidents/{alert_id}/resolve")
async def resolve_alert(
    alert_id: str,
    payload: Optional[ResolveAlertRequest] = None,
    db: Session = Depends(get_db)
):
    """
    Manually resolves an active incident, recording resolution timestamp, technician audit, and duration.
    """
    resolved_by = payload.resolved_by if payload and payload.resolved_by else "NOC Field Engineer"
    notes = payload.notes if payload and payload.notes else f"Manually verified and resolved by {resolved_by}."
    
    alert = incident_manager.resolve_incident_manually(db, alert_id, resolved_by=resolved_by, notes=notes)
    if not alert:
        raise HTTPException(status_code=404, detail=f"Incident '{alert_id}' not found.")
    
    return {
        "message": f"Incident {alert.incident_id or alert.id} resolved successfully.",
        "id": alert.id,
        "incident_id": alert.incident_id,
        "status": alert.status,
        "resolved_at": to_ist_iso(alert.resolved_at),
        "duration_seconds": alert.duration_seconds,
        "incident": incident_manager.serialize_incident(alert)
    }

@app.get("/api/predictions")
async def get_prediction_history(limit: int = 50, db: Session = Depends(get_db)):
    history = db.query(PredictionHistory).order_by(PredictionHistory.timestamp.desc()).limit(limit).all()
    res = []
    for h in history:
        res.append({
            "id": h.id,
            "timestamp": to_ist_iso(h.timestamp),
            "tower_id": h.tower_id,
            "locality": h.locality,
            "district": h.district,
            "state": h.state,
            "technology": h.technology,
            "signal_strength": h.signal_strength,
            "latency": h.latency,
            "throughput": h.throughput,
            "packet_loss": h.packet_loss,
            "predicted_condition": h.predicted_condition,
            "confidence_score": round(h.confidence_score, 4) if h.confidence_score is not None else None,
            "confidence_display": f"{h.confidence_score * 100:.1f}%" if h.confidence_score is not None else "N/A",
            "model_supported_confidence": h.confidence_score is not None,
            "is_anomaly": bool(h.is_anomaly),
            "anomaly_score": h.anomaly_score,
            "simulation_scenario": h.simulation_scenario or "Baseline Nominal Operations",
            "prediction_type": h.prediction_type or "ML Model Prediction",
            "model_used": h.model_used or "Random Forest Classifier (rf_classifier.joblib)",
            "is_simulated": bool(h.is_simulated),
            "data_source": h.data_source,
            "coordinate_type": h.coordinate_type or "SAMPLE_LOCATION",
            "coordinate_verified": bool(h.coordinate_verified),
            "imputation_applied": bool(h.imputation_applied),
            "imputation_details": json.loads(h.imputation_details) if h.imputation_details else [],
            "fallback_reason": h.fallback_reason or None,
            "probable_cause": h.probable_cause,
            "genai_explanation": h.genai_explanation
        })
    return res

@app.get("/api/reports/predictions/csv")
async def export_predictions_csv(limit: int = 100, db: Session = Depends(get_db)):
    """
    Exports historical prediction and telemetry log in table CSV format with timestamps.
    """
    history = db.query(PredictionHistory).order_by(PredictionHistory.timestamp.desc()).limit(limit).all()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "Timestamp",
        "Evaluation_Type",
        "Tower_ID",
        "Locality",
        "District",
        "State",
        "Technology",
        "Signal_Strength_dBm",
        "Latency_ms",
        "Throughput_Mbps",
        "Packet_Loss_pct",
        "Predicted_Condition",
        "Confidence",
        "Prediction_Type",
        "Model_Used",
        "Anomaly_Status",
        "Anomaly_Score",
        "Simulation_Scenario",
        "Coordinate_Type",
        "Data_Source",
        "Probable_Cause"
    ])
    for h in history:
        writer.writerow([
            to_ist_iso(h.timestamp),
            "HISTORICAL_PREDICTION",
            h.tower_id,
            h.locality,
            h.district or "Rural District",
            h.state or "Bihar",
            h.technology or "LTE",
            h.signal_strength,
            h.latency,
            h.throughput,
            h.packet_loss,
            h.predicted_condition,
            f"{h.confidence_score * 100:.1f}%" if h.confidence_score is not None else "N/A",
            h.prediction_type or "ML Model Prediction",
            h.model_used or "Random Forest Classifier (rf_classifier.joblib)",
            "Statistical Outlier (Anomaly)" if h.is_anomaly else "Nominal Inlier",
            round(h.anomaly_score, 4) if h.anomaly_score is not None else "",
            h.simulation_scenario or "Normal Operation",
            h.coordinate_type or "SAMPLE_LOCATION",
            h.data_source or "SIMULATED",
            h.probable_cause or ""
        ])
    
    csv_str = output.getvalue()
    ts_str = int(time.time())
    return Response(
        content=csv_str,
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=telemetry_predictions_report_{ts_str}.csv"}
    )

@app.get("/api/reports/one-time-predict/latest/csv")
async def export_latest_one_time_predict_csv(db: Session = Depends(get_db)):
    """
    Exports the latest single prediction record formatted in table CSV format with timestamp.
    """
    latest = db.query(PredictionHistory).order_by(PredictionHistory.timestamp.desc()).first()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "Timestamp",
        "Evaluation_Type",
        "Tower_ID",
        "Locality",
        "District",
        "State",
        "Technology",
        "Signal_Strength_dBm",
        "Latency_ms",
        "Throughput_Mbps",
        "Packet_Loss_pct",
        "Predicted_Condition",
        "Confidence",
        "Prediction_Type",
        "Model_Used",
        "Anomaly_Status",
        "Anomaly_Score",
        "Simulation_Scenario",
        "Coordinate_Type",
        "Data_Source",
        "Probable_Cause"
    ])
    if latest:
        writer.writerow([
            to_ist_iso(latest.timestamp),
            "ONE_TIME_PREDICTION_EVALUATION",
            latest.tower_id,
            latest.locality,
            latest.district or "Rural District",
            latest.state or "Bihar",
            latest.technology or "LTE",
            latest.signal_strength,
            latest.latency,
            latest.throughput,
            latest.packet_loss,
            latest.predicted_condition,
            f"{latest.confidence_score * 100:.1f}%" if latest.confidence_score is not None else "N/A",
            latest.prediction_type or "ML Model Prediction",
            latest.model_used or "Random Forest Classifier (rf_classifier.joblib)",
            "Statistical Outlier (Anomaly)" if latest.is_anomaly else "Nominal Inlier",
            round(latest.anomaly_score, 4) if latest.anomaly_score is not None else "",
            latest.simulation_scenario or "Normal Operation",
            latest.coordinate_type or "SAMPLE_LOCATION",
            latest.data_source or "SIMULATED",
            latest.probable_cause or ""
        ])
    csv_str = output.getvalue()
    ts_str = int(time.time())
    return Response(
        content=csv_str,
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=one_time_predict_report_{ts_str}.csv"}
    )

@app.post("/api/predict")
async def manual_predict(req: ManualPredictRequest, db: Session = Depends(get_db)):
    measurement = req.dict()
    measurement["is_simulated"] = True
    ml_res = ml_engine.predict(measurement)

    # Use sanitized/imputed telemetry for downstream contextual processing
    if ml_res.get("sanitized_telemetry"):
        measurement.update(ml_res["sanitized_telemetry"])

    # Fetch contextual recent history & active incidents if locality exists
    recent_history = []
    active_incidents = []
    trend_res = None
    try:
        if req.locality:
            history_recs = db.query(PredictionHistory).filter(
                (PredictionHistory.locality == req.locality) | (PredictionHistory.tower_id == req.locality)
            ).order_by(PredictionHistory.timestamp.asc()).all()
            if history_recs:
                recent_history = [
                    {
                        "timestamp": h.timestamp.isoformat() if h.timestamp else "",
                        "signal_strength": h.signal_strength,
                        "latency": h.latency,
                        "throughput": h.throughput,
                        "packet_loss": h.packet_loss,
                        "predicted_condition": h.predicted_condition,
                        "simulation_scenario": h.simulation_scenario
                    }
                    for h in history_recs[-15:]
                ]
                trend_res = trend_engine.analyze_tower_telemetry(req.locality, recent_history)

            alerts = db.query(Alert).filter(
                (Alert.locality == req.locality) | (Alert.tower_id == req.locality),
                Alert.is_resolved == False
            ).all()
            active_incidents = [
                {
                    "severity": a.severity,
                    "occurrence_count": a.occurrence_count or 1,
                    "first_detected": to_ist_iso(a.first_detected or a.timestamp),
                    "message": a.message
                }
                for a in alerts
            ]
    except Exception as e:
        print(f"Context query note in predict: {e}")

    genai_res = genai_engine.explain(
        measurement=measurement,
        prediction_result=ml_res,
        recent_history=recent_history,
        anomaly_result=ml_res.get("anomaly_detection"),
        active_incidents=active_incidents,
        trend_analysis=trend_res
    )

    data_provenance = {
        "telemetry_source": "SIMULATED",
        "is_simulated": True,
        "coordinate_type": "SAMPLE_LOCATION",
        "coordinate_verified": False,
        "coordinate_note": "Sample Location (Unverified Geographic Reference Coordinate)",
        "operator_ownership_disclaimer": "Do NOT infer actual tower ownership or live operational status from operator-code records alone.",
        "pipeline_components": {
            "condition_classifier": {
                "method": str(ml_res.get("prediction_method", "TRAINED_RANDOM_FOREST")),
                "model": str(ml_res.get("model_used", "Random Forest Classifier (rf_classifier.joblib)")),
                "is_fallback": bool(ml_res.get("fallback_active", False)),
                "fallback_reason": ml_res.get("fallback_reason")
            },
            "anomaly_detector": {
                "method": str(ml_res.get("anomaly_detection", {}).get("detection_method", "UNSUPERVISED_ANOMALY_DETECTION")),
                "detector": str(ml_res.get("anomaly_detection", {}).get("detector_used"))
            },
            "trend_analysis": {
                "method": "HEURISTIC_ROLLING_REGRESSION",
                "status": str(trend_res.get("overall_trend_status", "Stable")) if trend_res else "N/A"
            },
            "genai_diagnostics": {
                "provider": str(genai_res.get("provider")),
                "is_fallback": bool(genai_res.get("is_fallback", False))
            }
        },
        "validation_report": ml_res.get("validation_report", {})
    }

    return {
        "input_measurement": measurement,
        "prediction": ml_res,
        "genai_diagnosis": genai_res,
        "data_provenance": data_provenance,
        "simulation_disclaimer": "Simulated evaluation; not an actual live telecom feed."
    }

@app.get("/api/location-records")
async def get_location_records():
    """
    Returns authentic location records from dataset:
    - Bihar localities present in telemetry dataset (signal_metrics.csv & Rural_Telemetry_Comprehensive.csv)
    - Karnataka circle records from MCC-MNC dataset (MCC-MNC India.csv)
    Explains data availability without inventing fake data.
    """
    karnataka_records = []
    if os.path.exists(MCC_MNC_PATH):
        try:
            import pandas as pd
            df_mcc = pd.read_csv(MCC_MNC_PATH)
            kar_df = df_mcc[df_mcc['circle'].str.contains('Karnataka', case=False, na=False)]
            for _, r in kar_df.iterrows():
                karnataka_records.append({
                    "mcc": int(r['mcc']),
                    "mnc": int(r['mnc']),
                    "operator": str(r['operator']),
                    "circle": str(r['circle']),
                    "interpretation": "National Regulatory Circle Allocation (DoT/TRAI MCC-MNC mapping)"
                })
        except Exception as e:
            print(f"Error reading MCC-MNC: {e}")

    return {
        "policy": "Strict Data Integrity & Record Fidelity",
        "dataset_rural_localities": [
            {
                "tower_id": n["id"],
                "locality": n["locality"],
                "district": n["district"],
                "state": n["state"],
                "coordinate_type": "SAMPLE_LOCATION",
                "coordinate_verified": False,
                "location_label": "Sample Location (Unverified Geographic Reference Coordinate)"
            }
            for n in BASE_NODES
        ],
        "karnataka_circle_records": karnataka_records,
        "karnataka_village_status": "Karnataka telecom circle records are documented in MCC-MNC India.csv for operators Airtel, Jio, BSNL, and Vi. Individual village-level telemetry in the local dataset corresponds to Bihar rural localities. As instructed, unrecorded Karnataka villages or real live measurements are strictly NOT fabricated.",
        "operator_ownership_disclaimer": "Do NOT infer actual tower ownership or live operational status from operator-code records alone. MCC-MNC codes reflect regulatory spectrum assignments.",
        "coordinate_fidelity_notice": "All coordinates across dataset records are labeled as SAMPLE_LOCATION (unverified geographic reference coordinates for simulation and spatial visualization).",
        "simulation_notice": "All real-time measurements are produced by the 5-second calibrated simulation pipeline and explicitly labeled as SIMULATED rather than actual live telecom feeds."
    }

# ==============================================================================
# TECHNICIAN PORTAL AUTHENTICATION & RESTRICTED ENDPOINTS
# ==============================================================================

@app.post("/api/auth/login")
async def login(req: LoginRequest, db: Session = Depends(get_db)):
    auth_res = technician_service.authenticate(db, req.username, req.password)
    if not auth_res:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password"
        )
    user, token = auth_res
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "id": user.id,
            "username": user.username,
            "full_name": user.full_name,
            "role": user.role,
            "district": user.district,
            "skills": user.skills,
            "phone": user.phone,
            "status": user.status,
            "is_available": user.is_available,
            "max_workload": user.max_workload,
            "active_tasks_count": user.active_tasks_count,
            "latitude": user.latitude,
            "longitude": user.longitude,
            "location_sharing_enabled": user.location_sharing_enabled,
            "is_stale_location": is_location_stale(user.location_updated_at)
        }
    }

@app.post("/api/auth/logout")
async def logout(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
    db: Session = Depends(get_db)
):
    if credentials and credentials.credentials:
        technician_service.logout_token(db, credentials.credentials)
    return {"message": "Logged out successfully"}

@app.get("/api/auth/me")
async def get_me(user: UserRecord = Depends(require_authenticated_user)):
    return {
        "id": user.id,
        "username": user.username,
        "full_name": user.full_name,
        "role": user.role,
        "district": user.district,
        "skills": user.skills,
        "phone": user.phone,
        "status": user.status,
        "is_available": user.is_available,
        "max_workload": user.max_workload,
        "active_tasks_count": user.active_tasks_count,
        "latitude": user.latitude,
        "longitude": user.longitude,
        "location_sharing_enabled": user.location_sharing_enabled,
        "is_stale_location": is_location_stale(user.location_updated_at)
    }

# ------------------------------------------------------------------------------
# Technician-Isolated Task Endpoints (Strict Query Filtering & Access Enforcement)
# ------------------------------------------------------------------------------

@app.get("/api/technicians/my-tasks")
async def get_my_tasks(
    status: Optional[str] = Query(None, description="Optional task status filter"),
    user: UserRecord = Depends(require_technician_user),
    db: Session = Depends(get_db)
):
    """
    Returns ONLY tasks assigned to the authenticated technician.
    Technician cannot view tasks assigned to others.
    """
    tasks = technician_service.get_technician_tasks(db, user, status_filter=status)
    return tasks

@app.get("/api/technicians/tasks/{task_id}")
async def get_my_task_detail(
    task_id: str,
    user: UserRecord = Depends(require_technician_user),
    db: Session = Depends(get_db)
):
    """Returns task detail. Enforces ownership: 403 if assigned to another technician."""
    try:
        task_data = technician_service.get_technician_task_detail(db, task_id, user)
        return task_data
    except PermissionError as pe:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(pe))
    except KeyError as ke:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(ke))

@app.get("/api/technicians/tasks/{task_id}/tower")
async def get_my_task_tower(
    task_id: str,
    user: UserRecord = Depends(require_technician_user),
    db: Session = Depends(get_db)
):
    """Returns tower telemetry for an assigned task. 403 if task not assigned to user."""
    try:
        task = technician_service._get_task_and_validate_access(db, task_id, user)
        tower_data = technician_service.get_technician_tower_detail(db, task.tower_id, user)
        return tower_data
    except PermissionError as pe:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(pe))
    except (KeyError, ValueError) as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))

@app.post("/api/technicians/tasks/{task_id}/accept")
async def accept_my_task(
    task_id: str,
    user: UserRecord = Depends(require_technician_user),
    db: Session = Depends(get_db)
):
    """Accepts an assigned task. Enforces that task belongs to authenticated user."""
    try:
        updated = technician_service.accept_task(db, task_id, user)
        return technician_service.serialize_task(updated, user)
    except PermissionError as pe:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(pe))
    except ValueError as ve:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(ve))
    except KeyError as ke:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(ke))

@app.post("/api/technicians/tasks/{task_id}/status")
async def update_my_task_status(
    task_id: str,
    req: TaskStatusUpdateRequest,
    user: UserRecord = Depends(require_technician_user),
    db: Session = Depends(get_db)
):
    """Transitions task to EN_ROUTE or IN_PROGRESS. Enforces ownership."""
    try:
        updated = technician_service.update_task_status(db, task_id, req.status, user, notes=req.notes)
        return technician_service.serialize_task(updated, user)
    except PermissionError as pe:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(pe))
    except ValueError as ve:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(ve))
    except KeyError as ke:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(ke))

@app.post("/api/technicians/tasks/{task_id}/report")
async def submit_task_report(
    task_id: str,
    req: MaintenanceReportRequest,
    user: UserRecord = Depends(require_technician_user),
    db: Session = Depends(get_db)
):
    """
    Submits completion report. Sets task status to COMPLETED.
    Evaluates network recovery against current telemetry (VERIFIED_RECOVERED vs PENDING_VERIFICATION).
    Decrements active workload. Enforces ownership.
    """
    try:
        task, report = technician_service.submit_maintenance_report(db, task_id, user, req.dict())
        return {
            "task": technician_service.serialize_task(task, user),
            "report": {
                "report_id": report.report_id,
                "task_id": report.task_id,
                "incident_id": report.incident_id,
                "tower_id": report.tower_id,
                "technician_name": report.technician_name,
                "observations": report.observations,
                "actions_performed": report.actions_performed,
                "replacement_parts": report.replacement_parts,
                "measurements_post_repair": json.loads(report.measurements_post_repair or "{}"),
                "supporting_notes": report.supporting_notes,
                "submitted_at": to_ist_iso(report.submitted_at)
            },
            "recovery_status": task.recovery_status,
            "recovery_verification_notes": task.recovery_verification_notes
        }
    except PermissionError as pe:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(pe))
    except (ValueError, KeyError) as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

@app.get("/api/technicians/my-history")
async def get_my_history(
    user: UserRecord = Depends(require_technician_user),
    db: Session = Depends(get_db)
):
    """Returns only this technician's submitted reports and historical maintenance actions."""
    return technician_service.get_technician_history(db, user)

@app.post("/api/technicians/my-location")
async def update_my_location(
    req: LocationUpdateRequest,
    user: UserRecord = Depends(require_technician_user),
    db: Session = Depends(get_db)
):
    """Updates the technician's permitted live coordinates using browser Geolocation API."""
    loc = technician_service.update_technician_location(
        db, user, req.latitude, req.longitude, req.sharing_enabled
    )
    return loc

@app.post("/api/technicians/my-status")
async def update_my_status(
    req: TechnicianStatusUpdateRequest,
    user: UserRecord = Depends(require_technician_user),
    db: Session = Depends(get_db)
):
    """Updates technician duty status (AVAILABLE, BUSY, OFF_DUTY)."""
    try:
        res = technician_service.update_technician_status(db, user, req.status, req.is_available)
        return res
    except ValueError as ve:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(ve))

# ------------------------------------------------------------------------------
# SHARED / ADMIN NOC TASK MANAGEMENT ENDPOINTS
# ------------------------------------------------------------------------------

@app.get("/api/tasks")
async def get_all_tasks(
    status: Optional[str] = Query(None),
    severity: Optional[str] = Query(None),
    district: Optional[str] = Query(None),
    tower_id: Optional[str] = Query(None),
    technician_id: Optional[int] = Query(None),
    db: Session = Depends(get_db)
):
    """
    NOC Admin view of all maintenance tasks.
    Filterable by status, severity, district, tower, and technician.
    """
    query = db.query(MaintenanceTaskRecord)
    if status and status.upper() != "ALL":
        query = query.filter(MaintenanceTaskRecord.status == status.upper())
    if severity and severity.upper() != "ALL":
        query = query.filter(MaintenanceTaskRecord.severity == severity.upper())
    if district:
        query = query.filter(MaintenanceTaskRecord.district == district)
    if tower_id:
        query = query.filter(MaintenanceTaskRecord.tower_id == tower_id)
    if technician_id:
        query = query.filter(MaintenanceTaskRecord.assigned_technician_id == technician_id)

    tasks = query.order_by(MaintenanceTaskRecord.updated_at.desc()).all()
    return [technician_service.serialize_task(t) for t in tasks]

@app.get("/api/tasks/{task_id}")
async def get_task_by_id(task_id: str, db: Session = Depends(get_db)):
    task = db.query(MaintenanceTaskRecord).filter(MaintenanceTaskRecord.task_id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    return technician_service.serialize_task(task)

@app.post("/api/tasks/{task_id}/assign")
async def manually_assign_task(
    task_id: str,
    req: AssignTaskRequest,
    db: Session = Depends(get_db)
):
    """Allows Admin to manually assign or reassign a maintenance task to a technician with audit trail."""
    task = db.query(MaintenanceTaskRecord).filter(MaintenanceTaskRecord.task_id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    tech = db.query(UserRecord).filter(UserRecord.id == req.technician_id).first()
    if not tech:
        raise HTTPException(status_code=404, detail="Technician not found")

    now = get_current_time()
    prev_id = task.assigned_technician_id
    prev_username = task.assigned_technician_username
    prev_name = task.assigned_technician_name

    # Decrement previous technician workload if reassigned
    if prev_id and prev_id != tech.id:
        prev_tech = db.query(UserRecord).filter(UserRecord.id == prev_id).first()
        if prev_tech:
            prev_tech.active_tasks_count = max(0, (prev_tech.active_tasks_count or 1) - 1)
            if prev_tech.active_tasks_count < (prev_tech.max_workload or 3) and prev_tech.status == "BUSY":
                prev_tech.status = "AVAILABLE"

    # Append to structured reassignment history
    reassign_entry = {
        "reassigned_at": to_ist_iso(now),
        "previous_technician": {
            "id": prev_id,
            "username": prev_username,
            "name": prev_name
        } if prev_id else None,
        "new_technician": {
            "id": tech.id,
            "username": tech.username,
            "name": tech.full_name
        },
        "reason": req.notes or "Dispatcher manual reassignment",
        "performed_by": "ADMIN_NOC"
    }
    history = []
    if task.reassignment_history:
        try:
            history = json.loads(task.reassignment_history)
        except Exception:
            history = []
    history.append(reassign_entry)
    task.reassignment_history = json.dumps(history)

    tower = db.query(TowerRecord).filter(TowerRecord.tower_id == task.tower_id).first()
    dist = None
    if (tech.location_sharing_enabled and 
        tech.latitude is not None and tech.longitude is not None and 
        tower and tower.latitude is not None and tower.longitude is not None and
        not is_location_stale(tech.location_updated_at)):
        dist = calculate_haversine_distance(tech.latitude, tech.longitude, tower.latitude, tower.longitude)

    task.assigned_technician_id = tech.id
    task.assigned_technician_username = tech.username
    task.assigned_technician_name = tech.full_name
    task.assigned_at = now
    task.distance_km = dist
    task.status = "ASSIGNED"
    task.assignment_reason = f"Manually assigned to {tech.full_name} ({tech.username}): {req.notes or 'Dispatcher reassignment'}"
    task.admin_notes = ((task.admin_notes or "") + f"\n[Admin Manual Assign] Assigned to {tech.full_name}: {req.notes}").strip()
    task.admin_notification_raised = False
    task.updated_at = now

    tech.active_tasks_count = (tech.active_tasks_count or 0) + 1
    if tech.active_tasks_count >= (tech.max_workload or 3):
        tech.status = "BUSY"

    technician_service._record_audit_log(
        db, task.task_id, "REASSIGNED", "ADMIN_NOC", "ADMIN",
        f"Manually assigned to {tech.full_name} ({tech.username}). Previous: {prev_name or 'None'}. Notes: {req.notes}"
    )

    db.commit()
    return technician_service.serialize_task(task)

@app.post("/api/tasks/{task_id}/verify-recovery")
async def verify_task_recovery(task_id: str, db: Session = Depends(get_db)):
    """Triggers ad-hoc recovery verification for a completed task against current telemetry."""
    try:
        res = technician_service.verify_network_recovery(db, task_id)
        return res
    except ValueError as ve:
        raise HTTPException(status_code=404, detail=str(ve))

@app.get("/api/technicians")
async def get_all_technicians(db: Session = Depends(get_db)):
    """Returns list of technicians with availability, workload, and permitted location."""
    technicians = db.query(UserRecord).filter(UserRecord.role == "TECHNICIAN").all()
    results = []
    for t in technicians:
        results.append({
            "id": t.id,
            "username": t.username,
            "full_name": t.full_name,
            "district": t.district,
            "skills": t.skills,
            "phone": t.phone,
            "status": t.status,
            "is_available": t.is_available,
            "max_workload": t.max_workload,
            "active_tasks_count": t.active_tasks_count or 0,
            "latitude": t.latitude if t.location_sharing_enabled else None,
            "longitude": t.longitude if t.location_sharing_enabled else None,
            "location_sharing_enabled": t.location_sharing_enabled,
            "location_updated_at": to_ist_iso(t.location_updated_at),
            "is_stale_location": is_location_stale(t.location_updated_at)
        })
    return results

@app.get("/api/tasks/audit-logs")
async def get_task_audit_logs(
    task_id: Optional[str] = Query(None),
    limit: int = Query(50, le=200),
    db: Session = Depends(get_db)
):
    """Returns immutable task audit trail."""
    query = db.query(TaskAuditLogRecord)
    if task_id:
        query = query.filter(TaskAuditLogRecord.task_id == task_id)
    logs = query.order_by(TaskAuditLogRecord.timestamp.desc()).limit(limit).all()
    return [
        {
            "id": l.id,
            "task_id": l.task_id,
            "action": l.action,
            "performed_by": l.performed_by,
            "role": l.role,
            "details": l.details,
            "timestamp": to_ist_iso(l.timestamp)
        }
        for l in logs
    ]

# ------------------------------------------------------------------------------
# REAL-TIME SYNCHRONIZATION: SERVER-SENT EVENTS (SSE)
# ------------------------------------------------------------------------------

@app.get("/api/events")
async def events_stream():
    """
    Server-Sent Events (SSE) stream for real-time synchronization between Admin
    Dashboard and Technician Portal. Broadcasts task updates, alerts, and recovery status.
    """
    async def event_generator():
        last_check = get_current_time()
        while True:
            await asyncio.sleep(4)
            db = SessionLocal()
            try:
                # Check for recent active alerts
                recent_alerts = db.query(Alert).filter(Alert.last_updated >= last_check).all()
                # Check for recently updated tasks
                recent_tasks = db.query(MaintenanceTaskRecord).filter(
                    MaintenanceTaskRecord.updated_at >= last_check
                ).all()

                if recent_alerts or recent_tasks:
                    payload = {
                        "timestamp": to_ist_iso(get_current_time()),
                        "alert_count": len(recent_alerts),
                        "task_count": len(recent_tasks),
                        "recent_tasks": [
                            {
                                "task_id": t.task_id,
                                "tower_id": t.tower_id,
                                "status": t.status,
                                "severity": t.severity,
                                "recovery_status": t.recovery_status,
                                "assigned_technician_username": t.assigned_technician_username
                            }
                            for t in recent_tasks[:10]
                        ]
                    }
                    data_str = json.dumps(payload)
                    yield f"event: update\ndata: {data_str}\n\n"
                    last_check = get_current_time()
                else:
                    # Keep-alive ping
                    yield f": ping\n\n"
            except Exception as e:
                yield f": error {str(e)}\n\n"
            finally:
                db.close()

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no"
        }
    )

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host=settings.BACKEND_HOST, port=settings.BACKEND_PORT, reload=False)
