import os
import datetime
import hashlib
import secrets
from typing import Optional, Tuple
from sqlalchemy import create_engine, Column, Integer, String, Float, DateTime, Boolean, Text, event
from sqlalchemy.orm import DeclarativeBase, sessionmaker

# Anchor database to workspace root so running from backend/ or root always uses the same file
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(BASE_DIR, "rural_connectivity.db")
SQLALCHEMY_DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{DB_PATH}")

IST = datetime.timezone(datetime.timedelta(hours=5, minutes=30))

def get_current_time() -> datetime.datetime:
    """Returns local timezone-aware datetime in IST (+05:30)."""
    return datetime.datetime.now(IST)

def to_ist_iso(dt) -> str:
    """Formats datetime to ISO 8601 string guaranteed to have +05:30 IST timezone."""
    if dt is None:
        return get_current_time().isoformat()
    if isinstance(dt, str):
        return dt
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=IST)
    else:
        dt = dt.astimezone(IST)
    return dt.isoformat()

def hash_password(password: str, salt: Optional[str] = None) -> Tuple[str, str]:
    """Hashes password using PBKDF2-HMAC-SHA256 with 100,000 iterations and a random salt."""
    if salt is None:
        salt = secrets.token_hex(16)
    pw_hash = hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), salt.encode('utf-8'), 100000).hex()
    return pw_hash, salt

def verify_password(password: str, pw_hash: str, salt: str) -> bool:
    """Safely verifies a password against its PBKDF2 hash in constant time."""
    check_hash, _ = hash_password(password, salt)
    return secrets.compare_digest(check_hash, pw_hash)

engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False, "timeout": 30.0}
)

@event.listens_for(engine, "connect")
def set_sqlite_pragma(dbapi_connection, connection_record):
    try:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA busy_timeout=30000")
        cursor.execute("PRAGMA synchronous=NORMAL")
        cursor.close()
    except Exception:
        pass
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

class Base(DeclarativeBase):
    pass

class TowerRecord(Base):
    __tablename__ = "towers"

    id = Column(Integer, primary_key=True, index=True)
    tower_id = Column(String, index=True)
    locality = Column(String, index=True)
    district = Column(String, default="")
    state = Column(String, default="Bihar")
    circle = Column(String, default="Bihar/Jharkhand")
    latitude = Column(Float)
    longitude = Column(Float)
    technology = Column(String)
    signal_strength = Column(Float)
    latency = Column(Float)
    throughput = Column(Float)
    packet_loss = Column(Float, default=0.0)
    users_connected = Column(Integer, default=100)
    weather = Column(String, default="Clear")
    
    # Processed ML features & predictions
    risk_score = Column(Integer)
    status = Column(String) # Normal, Low, Critical (or Healthy, Warning, Critical)
    predicted_condition = Column(String, default="Normal") # Strictly Normal, Low, Critical
    confidence_score = Column(Float, nullable=True)
    failure_probability = Column(Float)
    is_anomaly = Column(Boolean, default=False)
    anomaly_score = Column(Float, nullable=True)
    is_simulated = Column(Boolean, default=False)
    simulation_scenario = Column(String, default="Baseline Nominal Operations")
    prediction_type = Column(String, default="ML Model Prediction")
    
    # Reasoning
    probable_root_cause = Column(String)
    genai_recommendation = Column(Text)
    
    # Historical Trend & Degradation Analysis (Separate from RF ML Classifier)
    trend_status = Column(String, default="Stable") # "Stable", "Gradual Deterioration", "Persistent Degradation", "Rapid Degradation"
    trend_risk_score = Column(Integer, default=10) # 0-100 Heuristic Telemetry Drift Risk Index
    preventive_inspection_recommended = Column(Boolean, default=False)
    preventive_action_summary = Column(Text, default="")
    
    # Data Provenance & Coordinate Integrity
    coordinate_type = Column(String, default="SAMPLE_LOCATION") # SAMPLE_LOCATION (unverified field coordinates)
    coordinate_verified = Column(Boolean, default=False)
    
    timestamp = Column(DateTime, default=get_current_time)

class Alert(Base):
    __tablename__ = "alerts"
    
    id = Column(Integer, primary_key=True, index=True)
    incident_id = Column(String, index=True, default="")
    incident_key = Column(String, index=True, default="")
    tower_id = Column(String, index=True)
    locality = Column(String)
    severity = Column(String) # CRITICAL, LOW, WARNING
    status = Column(String, default="ACTIVE") # ACTIVE, RECOVERED, RESOLVED
    message = Column(String)
    genai_recommendation = Column(Text, default="")
    confidence_score = Column(Float, nullable=True)
    occurrence_count = Column(Integer, default=1)
    consecutive_healthy_count = Column(Integer, default=0)
    duration_seconds = Column(Integer, default=0)
    metrics_snapshot = Column(Text, default="")
    is_simulated = Column(Boolean, default=True)
    first_detected = Column(DateTime, default=get_current_time)
    last_updated = Column(DateTime, default=get_current_time)
    resolved_at = Column(DateTime, nullable=True)
    resolved_by = Column(String, default="")
    resolution_type = Column(String, default="") # AUTO_RECOVERY, MANUAL
    resolution_notes = Column(Text, default="")
    timestamp = Column(DateTime, default=get_current_time)
    is_resolved = Column(Boolean, default=False)

class PredictionHistory(Base):
    __tablename__ = "prediction_history"
    
    id = Column(Integer, primary_key=True, index=True)
    timestamp = Column(DateTime, default=get_current_time)
    tower_id = Column(String, index=True)
    locality = Column(String, index=True)
    district = Column(String, default="")
    state = Column(String, default="")
    technology = Column(String)
    signal_strength = Column(Float)
    latency = Column(Float)
    throughput = Column(Float)
    packet_loss = Column(Float)
    users_connected = Column(Integer)
    weather = Column(String)
    predicted_condition = Column(String) # Normal, Low, Critical
    confidence_score = Column(Float, nullable=True)
    failure_probability = Column(Float)
    is_anomaly = Column(Boolean, default=False)
    anomaly_score = Column(Float, nullable=True)
    is_simulated = Column(Boolean, default=True)
    simulation_scenario = Column(String, default="Baseline Nominal Operations")
    prediction_type = Column(String, default="ML Model Prediction")
    model_used = Column(String, default="Random Forest Classifier (rf_classifier.joblib)")
    data_source = Column(String, default="SIMULATED")
    coordinate_type = Column(String, default="SAMPLE_LOCATION")
    coordinate_verified = Column(Boolean, default=False)
    imputation_applied = Column(Boolean, default=False)
    imputation_details = Column(Text, default="")
    fallback_reason = Column(Text, default="")
    probable_cause = Column(String)
    genai_explanation = Column(Text)
    recommended_action = Column(Text)

class UserRecord(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, unique=True, index=True)
    password_hash = Column(String)
    salt = Column(String)
    full_name = Column(String)
    role = Column(String, default="TECHNICIAN") # TECHNICIAN or ADMIN
    district = Column(String, default="Patna")
    skills = Column(String, default="RF Transmission, Microwave Backhaul")
    is_available = Column(Boolean, default=True)
    status = Column(String, default="AVAILABLE") # AVAILABLE, BUSY, OFF_DUTY, ON_TASK
    max_workload = Column(Integer, default=3)
    active_tasks_count = Column(Integer, default=0)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    location_updated_at = Column(DateTime, nullable=True)
    location_sharing_enabled = Column(Boolean, default=False)
    phone = Column(String, default="")
    created_at = Column(DateTime, default=get_current_time)

class MaintenanceTaskRecord(Base):
    __tablename__ = "maintenance_tasks"

    id = Column(Integer, primary_key=True, index=True)
    task_id = Column(String, unique=True, index=True)
    incident_id = Column(String, index=True)
    alert_id = Column(Integer, nullable=True, index=True)
    tower_id = Column(String, index=True)
    locality = Column(String)
    district = Column(String, default="")
    severity = Column(String, default="LOW") # CRITICAL, LOW, WARNING
    priority = Column(String, default="P2_HIGH") # P1_CRITICAL, P2_HIGH, P3_MEDIUM, P4_LOW
    status = Column(String, default="UNASSIGNED") # UNASSIGNED, ASSIGNED, ACCEPTED, EN_ROUTE, IN_PROGRESS, COMPLETED, CANCELLED, NEEDS_FOLLOW_UP
    assigned_technician_id = Column(Integer, nullable=True, index=True)
    assigned_technician_username = Column(String, nullable=True)
    assigned_technician_name = Column(String, nullable=True)
    assigned_at = Column(DateTime, nullable=True)
    accepted_at = Column(DateTime, nullable=True)
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    distance_km = Column(Float, nullable=True)
    required_skills = Column(String, default="")
    admin_notes = Column(Text, default="")
    assignment_reason = Column(Text, default="")
    reassignment_history = Column(Text, default="[]")
    admin_notification_raised = Column(Boolean, default=False)
    admin_notification_message = Column(Text, default="")
    genai_diagnosis = Column(Text, default="")
    genai_checklist = Column(Text, default="")
    genai_recommendations = Column(Text, default="")
    recovery_status = Column(String, default="PENDING_VERIFICATION") # PENDING_VERIFICATION, VERIFIED_RECOVERED, RECOVERY_FAILED
    recovery_verification_notes = Column(Text, default="")
    verified_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=get_current_time)
    updated_at = Column(DateTime, default=get_current_time)

class MaintenanceReportRecord(Base):
    __tablename__ = "maintenance_reports"

    id = Column(Integer, primary_key=True, index=True)
    report_id = Column(String, unique=True, index=True)
    task_id = Column(String, index=True)
    incident_id = Column(String, index=True)
    tower_id = Column(String, index=True)
    technician_id = Column(Integer, index=True)
    technician_username = Column(String)
    technician_name = Column(String)
    observations = Column(Text, default="")
    actions_performed = Column(Text, default="")
    replacement_parts = Column(Text, default="")
    measurements_post_repair = Column(Text, default="")
    supporting_notes = Column(Text, default="")
    submitted_at = Column(DateTime, default=get_current_time)

class TaskAuditLogRecord(Base):
    __tablename__ = "task_audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    task_id = Column(String, index=True)
    action = Column(String) # CREATED, ASSIGNED, REASSIGNED, ACCEPTED, EN_ROUTE, IN_PROGRESS, COMPLETED, RECOVERY_VERIFIED, CANCELLED, UNASSIGNED_NOTICE
    performed_by = Column(String)
    role = Column(String) # SYSTEM, ADMIN, TECHNICIAN
    details = Column(Text, default="")
    timestamp = Column(DateTime, default=get_current_time)

class AuthTokenRecord(Base):
    __tablename__ = "auth_tokens"

    id = Column(Integer, primary_key=True, index=True)
    token = Column(String, unique=True, index=True)
    user_id = Column(Integer, index=True)
    username = Column(String)
    role = Column(String)
    expires_at = Column(DateTime)
    created_at = Column(DateTime, default=get_current_time)

# Auto-migrate schema: add missing columns safely to SQLite tables
def init_db():
    Base.metadata.create_all(bind=engine)
    
    # Check for missing columns in existing SQLite tables
    import sqlite3
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    
    # towers columns to ensure exist
    towers_add = [
        ("district", "TEXT DEFAULT ''"),
        ("state", "TEXT DEFAULT 'Bihar'"),
        ("circle", "TEXT DEFAULT 'Bihar/Jharkhand'"),
        ("packet_loss", "REAL DEFAULT 0.0"),
        ("users_connected", "INTEGER DEFAULT 100"),
        ("weather", "TEXT DEFAULT 'Clear'"),
        ("predicted_condition", "TEXT DEFAULT 'Normal'"),
        ("confidence_score", "REAL DEFAULT 0.95"),
        ("is_anomaly", "INTEGER DEFAULT 0"),
        ("anomaly_score", "REAL DEFAULT 0.0"),
        ("is_simulated", "INTEGER DEFAULT 0"),
        ("simulation_scenario", "TEXT DEFAULT 'Baseline Nominal Operations'"),
        ("prediction_type", "TEXT DEFAULT 'ML Model Prediction'"),
        ("trend_status", "TEXT DEFAULT 'Stable'"),
        ("trend_risk_score", "INTEGER DEFAULT 10"),
        ("preventive_inspection_recommended", "INTEGER DEFAULT 0"),
        ("preventive_action_summary", "TEXT DEFAULT ''"),
        ("coordinate_type", "TEXT DEFAULT 'SAMPLE_LOCATION'"),
        ("coordinate_verified", "INTEGER DEFAULT 0"),
    ]
    cur.execute("PRAGMA table_info(towers)")
    existing_towers_cols = [c[1] for c in cur.fetchall()]
    for col_name, col_type in towers_add:
        if col_name not in existing_towers_cols:
            try:
                cur.execute(f"ALTER TABLE towers ADD COLUMN {col_name} {col_type}")
            except Exception as e:
                print(f"Migration note (towers.{col_name}): {e}")
                
    # alerts columns to ensure exist
    alerts_add = [
        ("incident_id", "TEXT DEFAULT ''"),
        ("incident_key", "TEXT DEFAULT ''"),
        ("status", "TEXT DEFAULT 'ACTIVE'"),
        ("occurrence_count", "INTEGER DEFAULT 1"),
        ("consecutive_healthy_count", "INTEGER DEFAULT 0"),
        ("duration_seconds", "INTEGER DEFAULT 0"),
        ("genai_recommendation", "TEXT DEFAULT ''"),
        ("confidence_score", "REAL DEFAULT 0.0"),
        ("metrics_snapshot", "TEXT DEFAULT ''"),
        ("is_simulated", "INTEGER DEFAULT 1"),
        ("first_detected", "TIMESTAMP"),
        ("last_updated", "TIMESTAMP"),
        ("resolved_at", "TIMESTAMP"),
        ("resolution_type", "TEXT DEFAULT ''"),
        ("resolution_notes", "TEXT DEFAULT ''"),
        ("resolved_by", "TEXT DEFAULT ''"),
    ]
    cur.execute("PRAGMA table_info(alerts)")
    existing_alerts_cols = [c[1] for c in cur.fetchall()]
    for col_name, col_type in alerts_add:
        if col_name not in existing_alerts_cols:
            try:
                cur.execute(f"ALTER TABLE alerts ADD COLUMN {col_name} {col_type}")
            except Exception as e:
                print(f"Migration note (alerts.{col_name}): {e}")

    # Backfill missing incident_ids and statuses for existing records
    try:
        cur.execute("UPDATE alerts SET incident_id = 'INC-' || tower_id || '-' || substr('0000' || id, -4) WHERE incident_id IS NULL OR incident_id = ''")
        cur.execute("UPDATE alerts SET status = 'RESOLVED' WHERE is_resolved = 1 AND (status IS NULL OR status = '' OR status = 'ACTIVE')")
        cur.execute("UPDATE alerts SET status = 'ACTIVE' WHERE is_resolved = 0 AND (status IS NULL OR status = '')")
    except Exception as e:
        print(f"Migration backfill note (alerts): {e}")

    # prediction_history columns to ensure exist
    pred_history_add = [
        ("anomaly_score", "REAL DEFAULT 0.0"),
        ("simulation_scenario", "TEXT DEFAULT 'Baseline Nominal Operations'"),
        ("prediction_type", "TEXT DEFAULT 'ML Model Prediction'"),
        ("model_used", "TEXT DEFAULT 'Random Forest Classifier (rf_classifier.joblib)'"),
        ("coordinate_type", "TEXT DEFAULT 'SAMPLE_LOCATION'"),
        ("coordinate_verified", "INTEGER DEFAULT 0"),
        ("imputation_applied", "INTEGER DEFAULT 0"),
        ("imputation_details", "TEXT DEFAULT ''"),
        ("fallback_reason", "TEXT DEFAULT ''"),
    ]
    cur.execute("PRAGMA table_info(prediction_history)")
    existing_pred_cols = [c[1] for c in cur.fetchall()]
    for col_name, col_type in pred_history_add:
        if col_name not in existing_pred_cols:
            try:
                cur.execute(f"ALTER TABLE prediction_history ADD COLUMN {col_name} {col_type}")
            except Exception as e:
                print(f"Migration note (prediction_history.{col_name}): {e}")

    # maintenance_tasks columns to ensure exist
    tasks_add = [
        ("assignment_reason", "TEXT DEFAULT ''"),
        ("reassignment_history", "TEXT DEFAULT '[]'"),
        ("admin_notification_raised", "INTEGER DEFAULT 0"),
        ("admin_notification_message", "TEXT DEFAULT ''"),
    ]
    cur.execute("PRAGMA table_info(maintenance_tasks)")
    existing_tasks_cols = [c[1] for c in cur.fetchall()]
    for col_name, col_type in tasks_add:
        if col_name not in existing_tasks_cols:
            try:
                cur.execute(f"ALTER TABLE maintenance_tasks ADD COLUMN {col_name} {col_type}")
            except Exception as e:
                print(f"Migration note (maintenance_tasks.{col_name}): {e}")
                
    conn.commit()
    conn.close()

    # Seed default Admin and Technician accounts if not present
    seed_session = SessionLocal()
    try:
        default_users = [
            {
                "username": "admin",
                "password": "Admin@2026",
                "full_name": "NOC Operations Lead",
                "role": "ADMIN",
                "district": "Patna",
                "skills": "NOC Management, Telecom Operations, Escalation Support",
                "phone": "+91 98765 00000",
                "is_available": True,
                "status": "AVAILABLE",
                "max_workload": 10,
                "latitude": 25.6100,
                "longitude": 85.1400,
                "location_sharing_enabled": True
            },
            {
                "username": "tech_patna1",
                "password": "Tech@2026",
                "full_name": "Rajesh Kumar",
                "role": "TECHNICIAN",
                "district": "Patna",
                "skills": "RF Transmission, 5G NR Radio, Feeder Sweep, VSWR Testing",
                "phone": "+91 98765 00001",
                "is_available": True,
                "status": "AVAILABLE",
                "max_workload": 3,
                "latitude": 25.6120,
                "longitude": 85.1380,
                "location_sharing_enabled": True
            },
            {
                "username": "tech_patna2",
                "password": "Tech@2026",
                "full_name": "Priya Sharma",
                "role": "TECHNICIAN",
                "district": "Patna",
                "skills": "Microwave Backhaul, BBU Optical SFP, Transport Alignment",
                "phone": "+91 98765 00002",
                "is_available": True,
                "status": "AVAILABLE",
                "max_workload": 3,
                "latitude": 25.5940,
                "longitude": 85.1370,
                "location_sharing_enabled": True
            },
            {
                "username": "tech_bhojpur1",
                "password": "Tech@2026",
                "full_name": "Amit Singh",
                "role": "TECHNICIAN",
                "district": "Bhojpur",
                "skills": "Power Systems, DG & Solar Battery, RF Alignment, LTE",
                "phone": "+91 98765 00003",
                "is_available": True,
                "status": "AVAILABLE",
                "max_workload": 3,
                "latitude": 25.4400,
                "longitude": 85.0500,
                "location_sharing_enabled": True
            },
            {
                "username": "tech_gaya1",
                "password": "Tech@2026",
                "full_name": "Vikram Verma",
                "role": "TECHNICIAN",
                "district": "Gaya",
                "skills": "Microwave Radio, Fiber SFP, General Maintenance, 3G/4G",
                "phone": "+91 98765 00004",
                "is_available": True,
                "status": "AVAILABLE",
                "max_workload": 3,
                "latitude": 25.6600,
                "longitude": 85.2500,
                "location_sharing_enabled": True
            },
            {
                "username": "tech_nalanda1",
                "password": "Tech@2026",
                "full_name": "Sunil Paswan",
                "role": "TECHNICIAN",
                "district": "Nalanda",
                "skills": "Antenna Mast Rigging, Jumper Replacement, Grounding",
                "phone": "+91 98765 00005",
                "is_available": True,
                "status": "AVAILABLE",
                "max_workload": 3,
                "latitude": 25.4500,
                "longitude": 85.1600,
                "location_sharing_enabled": True
            }
        ]

        now_dt = get_current_time()
        for u in default_users:
            existing = seed_session.query(UserRecord).filter(UserRecord.username == u["username"]).first()
            if not existing:
                p_hash, salt = hash_password(u["password"])
                user_obj = UserRecord(
                    username=u["username"],
                    password_hash=p_hash,
                    salt=salt,
                    full_name=u["full_name"],
                    role=u["role"],
                    district=u["district"],
                    skills=u["skills"],
                    phone=u["phone"],
                    is_available=u["is_available"],
                    status=u["status"],
                    max_workload=u["max_workload"],
                    active_tasks_count=0,
                    latitude=u["latitude"],
                    longitude=u["longitude"],
                    location_updated_at=now_dt,
                    location_sharing_enabled=u["location_sharing_enabled"],
                    created_at=now_dt
                )
                seed_session.add(user_obj)
        seed_session.commit()
    except Exception as e:
        print(f"Error seeding default users: {e}")
        seed_session.rollback()
    finally:
        seed_session.close()

init_db()
