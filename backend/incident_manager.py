import os
import json
import datetime
from typing import Optional, List, Dict, Any, Tuple
from sqlalchemy.orm import Session
from database import Alert, get_current_time, to_ist_iso, IST

def ensure_ist(dt: Optional[datetime.datetime]) -> datetime.datetime:
    """Ensures a datetime is timezone-aware in IST (+05:30) to prevent naive vs aware subtraction errors."""
    if dt is None:
        return get_current_time()
    if dt.tzinfo is None:
        return dt.replace(tzinfo=IST)
    return dt.astimezone(IST)

class IncidentManager:
    """
    Manages end-to-end NOC Incident Lifecycle:
    - Rule-based Alert Generation for Low & Critical conditions
    - Deduplication of repeated alerts on the same ongoing incident and tower
    - Incident tracking: incident_id, severity, occurrence count, first/last detection, duration, and status
    - Configurable automatic recovery requiring N consecutive healthy (Normal) measurements
    - Manual incident resolution with audit timestamps and technician notes
    - Historical incident recording preserving resolved & recovered incidents
    """

    def __init__(
        self,
        alert_conditions: Optional[List[str]] = None,
        consecutive_healthy_threshold: int = 3,
        min_confidence: float = 0.40,
        auto_recovery_enabled: bool = True,
        escalate_severity: bool = True
    ):
        self.alert_conditions = alert_conditions or ["Low", "Critical"]
        self.consecutive_healthy_threshold = consecutive_healthy_threshold
        self.min_confidence = min_confidence
        self.auto_recovery_enabled = auto_recovery_enabled
        self.escalate_severity = escalate_severity

    def get_config(self) -> Dict[str, Any]:
        """Returns the active configurable alerting and incident recovery rules."""
        return {
            "alert_conditions": list(self.alert_conditions),
            "consecutive_healthy_threshold": self.consecutive_healthy_threshold,
            "min_confidence": self.min_confidence,
            "auto_recovery_enabled": self.auto_recovery_enabled,
            "escalate_severity": self.escalate_severity,
            "description": "Configurable incident management rules. Consecutive healthy threshold requires N consecutive Normal measurements before marking recovered."
        }

    def update_config(self, new_config: Dict[str, Any]) -> Dict[str, Any]:
        """Updates configurable rules at runtime."""
        if "alert_conditions" in new_config and isinstance(new_config["alert_conditions"], list):
            self.alert_conditions = [str(c) for c in new_config["alert_conditions"]]
        if "consecutive_healthy_threshold" in new_config:
            self.consecutive_healthy_threshold = max(1, int(new_config["consecutive_healthy_threshold"]))
        if "min_confidence" in new_config:
            self.min_confidence = max(0.0, min(1.0, float(new_config["min_confidence"])))
        if "auto_recovery_enabled" in new_config:
            self.auto_recovery_enabled = bool(new_config["auto_recovery_enabled"])
        if "escalate_severity" in new_config:
            self.escalate_severity = bool(new_config["escalate_severity"])
        return self.get_config()

    @staticmethod
    def format_duration(seconds: int) -> str:
        """Formats integer seconds into human-readable duration."""
        if seconds < 0:
            seconds = 0
        if seconds < 60:
            return f"{seconds}s"
        minutes = seconds // 60
        rem_sec = seconds % 60
        if minutes < 60:
            return f"{minutes}m {rem_sec:02d}s"
        hours = minutes // 60
        rem_min = minutes % 60
        return f"{hours}h {rem_min:02d}m {rem_sec:02d}s"

    def process_telemetry_event(
        self,
        db: Session,
        tower_id: str,
        locality: str,
        predicted_condition: str,
        confidence_score: Optional[float],
        metrics_dict: dict,
        probable_cause: str,
        genai_rec: str,
        now_time: Optional[datetime.datetime] = None
    ) -> Dict[str, Any]:
        """
        Processes a telemetry measurement against incident management rules:
        - If Low or Critical: Deduplicates against any ongoing active incident for this tower,
          or creates a new incident if none exists.
        - If Normal (Healthy): Increments consecutive healthy counter on any active incident
          and triggers auto-recovery when the threshold is reached.
        """
        if now_time is None:
            now_time = get_current_time()

        # Query existing active (unresolved) incident for this tower
        active_alert = db.query(Alert).filter(
            Alert.tower_id == tower_id,
            Alert.is_resolved == False
        ).order_by(Alert.last_updated.desc()).first()

        # -------------------------------------------------------------
        # CASE 1: Degraded Condition (Low or Critical)
        # -------------------------------------------------------------
        if predicted_condition in self.alert_conditions:
            # Check minimum confidence threshold if configured
            if confidence_score is not None and confidence_score < self.min_confidence:
                return {
                    "action": "SUPPRESSED_LOW_CONFIDENCE",
                    "reason": f"Confidence {confidence_score:.2f} below rule threshold {self.min_confidence:.2f}",
                    "incident": None
                }

            if active_alert:
                # DEDUPLICATION: Update ongoing incident in-place without creating a duplicate record
                active_alert.occurrence_count = (active_alert.occurrence_count or 1) + 1
                active_alert.last_updated = now_time
                active_alert.timestamp = now_time
                active_alert.confidence_score = confidence_score
                active_alert.consecutive_healthy_count = 0 # Reset recovery counter
                active_alert.status = "ACTIVE"

                if not active_alert.incident_id:
                    active_alert.incident_id = f"INC-{tower_id}-{active_alert.id or int(now_time.timestamp())}"

                # Calculate cumulative duration
                start_ts = ensure_ist(active_alert.first_detected or active_alert.timestamp or now_time)
                now_aware = ensure_ist(now_time)
                duration_sec = max(0, int((now_aware - start_ts).total_seconds()))
                active_alert.duration_seconds = duration_sec

                # Update metrics snapshot
                active_alert.metrics_snapshot = json.dumps(metrics_dict)

                # Check Severity Escalation: Low/Warning -> Critical
                escalated = False
                if self.escalate_severity and predicted_condition == "Critical" and active_alert.severity != "CRITICAL":
                    active_alert.severity = "CRITICAL"
                    active_alert.message = f"🚨 Escalated to CRITICAL. {probable_cause}"
                    active_alert.genai_recommendation = genai_rec
                    escalated = True
                elif genai_rec and not active_alert.genai_recommendation:
                    active_alert.genai_recommendation = genai_rec

                return {
                    "action": "DEDUPLICATED_UPDATE",
                    "escalated": escalated,
                    "occurrence_count": active_alert.occurrence_count,
                    "incident_id": active_alert.incident_id,
                    "duration_seconds": active_alert.duration_seconds,
                    "incident": active_alert
                }

            else:
                # CREATE NEW INCIDENT: No active incident exists for this tower
                ts_int = int(now_time.timestamp())
                inc_id = f"INC-{tower_id}-{ts_int % 100000:05d}"
                incident_key = f"{tower_id}_{predicted_condition}_{ts_int}"
                severity = "CRITICAL" if predicted_condition == "Critical" else "LOW"

                new_alert = Alert(
                    incident_id=inc_id,
                    incident_key=incident_key,
                    tower_id=tower_id,
                    locality=locality,
                    severity=severity,
                    status="ACTIVE",
                    message=f"[{predicted_condition.upper()}] {probable_cause}",
                    genai_recommendation=genai_rec,
                    confidence_score=confidence_score,
                    occurrence_count=1,
                    consecutive_healthy_count=0,
                    duration_seconds=0,
                    metrics_snapshot=json.dumps(metrics_dict),
                    is_simulated=True,
                    first_detected=now_time,
                    last_updated=now_time,
                    timestamp=now_time,
                    is_resolved=False
                )
                db.add(new_alert)
                db.flush() # Populate generated ID if needed
                if not new_alert.incident_id:
                    new_alert.incident_id = f"INC-{tower_id}-{new_alert.id:04d}"

                return {
                    "action": "CREATED_NEW",
                    "incident_id": new_alert.incident_id,
                    "severity": new_alert.severity,
                    "incident": new_alert
                }

        # -------------------------------------------------------------
        # CASE 2: Healthy Condition (Normal)
        # -------------------------------------------------------------
        elif predicted_condition == "Normal" and active_alert and self.auto_recovery_enabled:
            # Increment consecutive healthy count
            healthy_count = (active_alert.consecutive_healthy_count or 0) + 1
            active_alert.consecutive_healthy_count = healthy_count
            active_alert.last_updated = now_time

            start_ts = ensure_ist(active_alert.first_detected or active_alert.timestamp or now_time)
            now_aware = ensure_ist(now_time)
            duration_sec = max(0, int((now_aware - start_ts).total_seconds()))
            active_alert.duration_seconds = duration_sec

            if healthy_count >= self.consecutive_healthy_threshold:
                # AUTO RECOVERY ACHIEVED!
                active_alert.is_resolved = True
                active_alert.status = "RECOVERED"
                active_alert.resolved_at = now_time
                active_alert.resolution_type = "AUTO_RECOVERY"
                active_alert.resolution_notes = (
                    f"Auto-recovered successfully after {healthy_count} consecutive healthy (Normal 3GPP) measurements."
                )
                return {
                    "action": "AUTO_RECOVERED",
                    "incident_id": active_alert.incident_id,
                    "consecutive_healthy": healthy_count,
                    "threshold": self.consecutive_healthy_threshold,
                    "duration_seconds": active_alert.duration_seconds,
                    "incident": active_alert
                }
            else:
                # Recovery in progress
                return {
                    "action": "RECOVERY_PROGRESS",
                    "incident_id": active_alert.incident_id,
                    "consecutive_healthy": healthy_count,
                    "threshold": self.consecutive_healthy_threshold,
                    "remaining_needed": self.consecutive_healthy_threshold - healthy_count,
                    "incident": active_alert
                }

        return {"action": "NO_OP_NORMAL", "incident": None}

    def resolve_incident_manually(
        self,
        db: Session,
        alert_id_or_incident_id: Any,
        resolved_by: str = "NOC Field Engineer",
        notes: str = ""
    ) -> Optional[Alert]:
        """
        Manually resolves an incident and records resolution audit timestamp and notes.
        Preserves manual incident resolution history.
        """
        query = db.query(Alert)
        if isinstance(alert_id_or_incident_id, int) or (isinstance(alert_id_or_incident_id, str) and alert_id_or_incident_id.isdigit()):
            alert = query.filter(Alert.id == int(alert_id_or_incident_id)).first()
        else:
            alert = query.filter(Alert.incident_id == str(alert_id_or_incident_id)).first()

        if not alert:
            return None

        now_time = get_current_time()
        start_ts = ensure_ist(alert.first_detected or alert.timestamp or now_time)
        duration_sec = max(0, int((now_time - start_ts).total_seconds()))

        alert.is_resolved = True
        alert.status = "RESOLVED"
        alert.resolved_at = now_time
        alert.resolved_by = resolved_by
        alert.last_updated = now_time
        alert.duration_seconds = duration_sec
        alert.resolution_type = "MANUAL"
        alert.resolution_notes = notes or f"Manually verified and resolved by {resolved_by}."
        db.commit()
        return alert

    def serialize_incident(self, a: Alert, now_time: Optional[datetime.datetime] = None) -> Dict[str, Any]:
        """Formats an Alert ORM record into a rich JSON response."""
        now_aware = ensure_ist(now_time or get_current_time())

        # Calculate exact ongoing duration
        if not a.is_resolved:
            start_ts = ensure_ist(a.first_detected or a.timestamp or now_aware)
            dur_sec = max(0, int((now_aware - start_ts).total_seconds()))
        elif a.duration_seconds and a.duration_seconds > 0:
            dur_sec = a.duration_seconds
        elif a.resolved_at and a.first_detected:
            res_ts = ensure_ist(a.resolved_at)
            start_ts = ensure_ist(a.first_detected)
            dur_sec = max(0, int((res_ts - start_ts).total_seconds()))
        else:
            dur_sec = (a.occurrence_count or 1) * 5

        # Format metrics snapshot safely
        metrics_dict = {}
        if a.metrics_snapshot:
            try:
                metrics_dict = json.loads(a.metrics_snapshot)
            except Exception:
                metrics_dict = {}

        inc_id = a.incident_id or f"INC-{a.tower_id}-{a.id:04d}"
        status = a.status or ("RESOLVED" if a.is_resolved else "ACTIVE")

        return {
            "id": a.id,
            "incident_id": inc_id,
            "incident_key": a.incident_key or f"{a.tower_id}_{a.severity}",
            "tower_id": a.tower_id,
            "locality": a.locality,
            "severity": a.severity,
            "status": status,
            "message": a.message,
            "recommendation": a.genai_recommendation,
            "confidence_score": round(a.confidence_score, 4) if a.confidence_score is not None else None,
            "confidence_display": f"{a.confidence_score * 100:.1f}%" if a.confidence_score is not None else "N/A",
            "occurrence_count": a.occurrence_count or 1,
            "consecutive_healthy_count": a.consecutive_healthy_count or 0,
            "consecutive_healthy_threshold": self.consecutive_healthy_threshold,
            "duration_seconds": dur_sec,
            "duration_display": self.format_duration(dur_sec),
            "first_detected": to_ist_iso(a.first_detected or a.timestamp),
            "last_updated": to_ist_iso(a.last_updated or a.timestamp),
            "resolved_at": to_ist_iso(a.resolved_at) if a.resolved_at else None,
            "resolved_by": getattr(a, "resolved_by", "") or "",
            "resolution_type": a.resolution_type or "",
            "resolution_notes": a.resolution_notes or "",
            "timestamp": to_ist_iso(a.timestamp),
            "is_simulated": bool(a.is_simulated),
            "is_resolved": bool(a.is_resolved),
            "metrics_snapshot": metrics_dict
        }

    def get_active_incidents(self, db: Session) -> List[Dict[str, Any]]:
        """Queries all active (unresolved) incidents sorted by severity and recency."""
        alerts = db.query(Alert).filter(
            Alert.is_resolved == False
        ).order_by(Alert.last_updated.desc()).all()
        now_time = get_current_time()
        return [self.serialize_incident(a, now_time) for a in alerts]

    def get_incident_history(
        self,
        db: Session,
        status_filter: Optional[str] = None,
        tower_id: Optional[str] = None,
        limit: int = 100
    ) -> List[Dict[str, Any]]:
        """Queries incident history including recovered, resolved, and active incidents."""
        query = db.query(Alert)
        if tower_id:
            query = query.filter(Alert.tower_id == tower_id)
        if status_filter and status_filter.upper() != "ALL":
            if status_filter.upper() in ["ACTIVE", "OPEN"]:
                query = query.filter(Alert.is_resolved == False)
            elif status_filter.upper() in ["RESOLVED", "MANUAL"]:
                query = query.filter(Alert.is_resolved == True, Alert.status == "RESOLVED")
            elif status_filter.upper() in ["RECOVERED", "AUTO_RECOVERED"]:
                query = query.filter(Alert.is_resolved == True, Alert.status == "RECOVERED")

        alerts = query.order_by(Alert.last_updated.desc()).limit(limit).all()
        now_time = get_current_time()
        return [self.serialize_incident(a, now_time) for a in alerts]
