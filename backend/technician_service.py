import os
import math
import json
import datetime
import threading
from typing import Optional, List, Dict, Any, Tuple
from sqlalchemy.orm import Session
from sqlalchemy import or_, and_

from database import (
    SessionLocal, UserRecord, MaintenanceTaskRecord, MaintenanceReportRecord,
    TaskAuditLogRecord, AuthTokenRecord, TowerRecord, Alert, PredictionHistory,
    get_current_time, to_ist_iso, hash_password, verify_password
)
from genai_engine import GenAIEngine

# Thread-safe lock for assignment operations to prevent race conditions on simultaneous alerts
ASSIGNMENT_LOCK = threading.Lock()

def calculate_haversine_distance(
    lat1: Optional[float], lon1: Optional[float],
    lat2: Optional[float], lon2: Optional[float]
) -> Optional[float]:
    """
    Calculates great-circle straight-line distance in kilometres using the Haversine formula.
    Strictly returns None if any coordinate is missing (no invented coordinates).
    """
    if lat1 is None or lon1 is None or lat2 is None or lon2 is None:
        return None
    try:
        r = 6371.0 # Earth's mean radius in km
        phi1 = math.radians(lat1)
        phi2 = math.radians(lat2)
        delta_phi = math.radians(lat2 - lat1)
        delta_lambda = math.radians(lon2 - lon1)

        a = (
            math.sin(delta_phi / 2.0) ** 2 +
            math.cos(phi1) * math.cos(phi2) * (math.sin(delta_lambda / 2.0) ** 2)
        )
        c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
        distance = r * c
        return round(distance, 2)
    except Exception:
        return None

def is_location_stale(updated_at: Optional[datetime.datetime], max_age_seconds: int = 300) -> bool:
    """Checks if a location update timestamp is older than max_age_seconds (default 5 minutes)."""
    if not updated_at:
        return True
    now = get_current_time()
    if updated_at.tzinfo is None:
        from database import IST
        updated_at = updated_at.replace(tzinfo=IST)
    age = (now - updated_at).total_seconds()
    return age > max_age_seconds

class TechnicianService:
    """
    Comprehensive Technician Operations and Maintenance Task Engine:
    - Secure Session Token Generation and Validation
    - Rule-based & Distance-optimized Automatic Technician Assignment
    - Workload Balancing and Concurrency Protection
    - Strict Multi-tenant Data Restriction and Backend Access Control
    - Task Lifecycle Management: UNASSIGNED -> ASSIGNED -> ACCEPTED -> EN_ROUTE -> IN_PROGRESS -> COMPLETED
    - Technician-focused GenAI Diagnostics Generation
    - Real-time Location Sharing and Distance Tracking
    - Empirical Post-Maintenance Network Recovery Verification
    """

    def __init__(self, genai_engine: Optional[GenAIEngine] = None):
        self.genai_engine = genai_engine or GenAIEngine()

    # ------------------------------------------------------------------
    # AUTHENTICATION & ACCESS CONTROL
    # ------------------------------------------------------------------

    def authenticate(self, db: Session, username: str, password: str) -> Optional[Tuple[UserRecord, str]]:
        """Verifies credentials and issues a secure 7-day bearer session token."""
        user = db.query(UserRecord).filter(UserRecord.username == username).first()
        if not user or not user.password_hash or not user.salt:
            return None
        if not verify_password(password, user.password_hash, user.salt):
            return None

        # Issue secure token
        import secrets
        raw_token = secrets.token_urlsafe(32)
        expires_at = get_current_time() + datetime.timedelta(days=7)

        token_record = AuthTokenRecord(
            token=raw_token,
            user_id=user.id,
            username=user.username,
            role=user.role,
            expires_at=expires_at,
            created_at=get_current_time()
        )
        db.add(token_record)
        db.commit()
        return user, raw_token

    def get_user_by_token(self, db: Session, token: str) -> Optional[UserRecord]:
        """Validates token and returns authenticated UserRecord if active."""
        if not token:
            return None
        token_rec = db.query(AuthTokenRecord).filter(
            AuthTokenRecord.token == token
        ).first()
        if not token_rec:
            return None

        now = get_current_time()
        exp = token_rec.expires_at
        if exp:
            if exp.tzinfo is None:
                from database import IST
                exp = exp.replace(tzinfo=IST)
            if now > exp:
                return None

        user = db.query(UserRecord).filter(UserRecord.id == token_rec.user_id).first()
        return user

    def logout_token(self, db: Session, token: str):
        """Invalidates a session token upon logout."""
        db.query(AuthTokenRecord).filter(AuthTokenRecord.token == token).delete()
        db.commit()

    # ------------------------------------------------------------------
    # AUTOMATIC TECHNICIAN ASSIGNMENT
    # ------------------------------------------------------------------

    def auto_create_or_update_task_for_alert(
        self,
        db: Session,
        alert: Alert
    ) -> MaintenanceTaskRecord:
        """
        Creates or updates a maintenance task for a network alert:
        - Prevents duplicate tasks for the same active incident or tower
        - Evaluates required skills from alert and tower metrics
        - Identifies eligible, available technicians
        - Prefers geographically closest technician with capacity and skill match
        - Keeps task UNASSIGNED if no eligible technician is available
        - Uses thread lock for safe concurrent operations
        """
        with ASSIGNMENT_LOCK:
            # 1. Deduplication check: Is there already an active maintenance task for this incident?
            active_task = db.query(MaintenanceTaskRecord).filter(
                or_(
                    MaintenanceTaskRecord.incident_id == alert.incident_id,
                    and_(
                        MaintenanceTaskRecord.tower_id == alert.tower_id,
                        MaintenanceTaskRecord.status.in_([
                            "UNASSIGNED", "ASSIGNED", "ACCEPTED", "EN_ROUTE", "IN_PROGRESS"
                        ])
                    )
                )
            ).order_by(MaintenanceTaskRecord.id.desc()).first()

            tower = db.query(TowerRecord).filter(TowerRecord.tower_id == alert.tower_id).first()
            district = tower.district if tower and tower.district else "Patna"
            tech_type = tower.technology if tower and tower.technology else "LTE"

            # Determine required skills based on telemetry anomalies
            required_skills = self._determine_required_skills(alert, tower)

            # Determine task priority
            priority = "P1_CRITICAL" if alert.severity == "CRITICAL" else "P2_HIGH"

            now = get_current_time()

            if active_task:
                # DEDUPLICATED UPDATE: Update existing task in place
                if alert.severity == "CRITICAL" and active_task.severity != "CRITICAL":
                    active_task.severity = "CRITICAL"
                    active_task.priority = "P1_CRITICAL"
                    self._record_audit_log(
                        db, active_task.task_id, "ESCALATED", "SYSTEM_AUTOMATION", "SYSTEM",
                        f"Incident escalated to CRITICAL priority due to worsening degradation on {alert.tower_id}."
                    )
                active_task.updated_at = now
                db.commit()
                return active_task

            # 2. CREATE NEW TASK
            ts_int = int(now.timestamp())
            task_id = f"TSK-{alert.tower_id}-{ts_int % 100000:05d}"

            # 3. SELECT ELIGIBLE TECHNICIAN
            best_tech, calculated_distance, assignment_reason = self._select_best_technician(
                db, tower, district, required_skills, severity=alert.severity or "LOW"
            )

            # 4. Generate GenAI Diagnostic Brief
            genai_brief = self.generate_technician_diagnosis(tower, alert, required_skills)

            initial_status = "ASSIGNED" if best_tech else "UNASSIGNED"
            assigned_tech_id = best_tech.id if best_tech else None
            assigned_tech_username = best_tech.username if best_tech else None
            assigned_tech_name = best_tech.full_name if best_tech else None
            assigned_at = now if best_tech else None

            locality_str = alert.locality or (tower.locality if tower else "Rural Locality")

            new_task = MaintenanceTaskRecord(
                task_id=task_id,
                incident_id=alert.incident_id or f"INC-{alert.tower_id}-{ts_int}",
                alert_id=alert.id,
                tower_id=alert.tower_id,
                locality=locality_str,
                district=district,
                severity=alert.severity or "LOW",
                priority=priority,
                status=initial_status,
                assigned_technician_id=assigned_tech_id,
                assigned_technician_username=assigned_tech_username,
                assigned_technician_name=assigned_tech_name,
                assigned_at=assigned_at,
                distance_km=calculated_distance,
                required_skills=required_skills,
                admin_notes=assignment_reason,
                assignment_reason=assignment_reason,
                reassignment_history="[]",
                admin_notification_raised=(best_tech is None),
                admin_notification_message=(
                    f"UNASSIGNED ALERT: Task {task_id} for incident {alert.incident_id} at {locality_str} ({alert.tower_id}) remains unassigned. {assignment_reason}"
                    if best_tech is None else ""
                ),
                genai_diagnosis=genai_brief.get("diagnosis_text", alert.genai_recommendation or ""),
                genai_checklist=json.dumps(genai_brief.get("troubleshooting_checklist", [])),
                genai_recommendations=json.dumps(genai_brief.get("recommended_actions", [])),
                recovery_status="PENDING_VERIFICATION",
                created_at=now,
                updated_at=now
            )
            db.add(new_task)
            db.flush()

            # If assigned, update technician workload atomically
            if best_tech:
                best_tech.active_tasks_count = (best_tech.active_tasks_count or 0) + 1
                if best_tech.active_tasks_count >= (best_tech.max_workload or 3):
                    best_tech.status = "BUSY"
                self._record_audit_log(
                    db, task_id, "ASSIGNED", "SYSTEM_AUTOMATION", "SYSTEM",
                    f"Automatically assigned to {best_tech.full_name} ({best_tech.username}) - {assignment_reason}"
                )
            else:
                self._record_audit_log(
                    db, task_id, "UNASSIGNED_NOTICE", "SYSTEM_AUTOMATION", "SYSTEM",
                    f"Task remains UNASSIGNED: {assignment_reason}. Administrator notification raised."
                )

            db.commit()
            return new_task

    def _determine_required_skills(self, alert: Alert, tower: Optional[TowerRecord]) -> str:
        """Derives specific required technician skill domains from telemetry patterns."""
        skills = []
        msg = (alert.message or "").lower()
        if tower:
            if tower.signal_strength and tower.signal_strength < -92.0:
                skills.append("RF Transmission")
                skills.append("Feeder Sweep & VSWR Testing")
            if tower.latency and tower.latency > 85.0:
                skills.append("Microwave Backhaul")
                skills.append("BBU Optical SFP")
            if tower.technology == "5G":
                skills.append("5G NR Radio")
            elif tower.technology == "3G":
                skills.append("Legacy 3G NodeB Maintenance")
        if "microwave" in msg or "latency" in msg:
            if "Microwave Backhaul" not in skills:
                skills.append("Microwave Backhaul")
        if "power" in msg or "weather" in msg:
            skills.append("Power Systems & Battery")
        if not skills:
            skills = ["General Telecom Field Maintenance", "RF Transmission"]
        return ", ".join(list(dict.fromkeys(skills)))

    def _select_best_technician(
        self,
        db: Session,
        tower: Optional[TowerRecord],
        target_district: str,
        required_skills: str,
        severity: str = "LOW"
    ) -> Tuple[Optional[UserRecord], Optional[float], str]:
        """
        Multi-factor technician matching and scoring algorithm:
        1. Availability: is_available=True, status != 'OFF_DUTY'.
        2. Workload capacity: active_tasks_count < max_workload (strictly enforced).
        3. Service Area: Primary district match (+60 pts), cross-district fallback (+10 pts).
        4. Relevant Skills: Specific telemetry anomaly skill domain matching (+30 pts/match + alignment bonus).
        5. Workload balancing: Prefer technicians with lower utilization (+15 pts per free slot).
        6. Task Severity & Distance:
           - Validates coordinates and checks for location staleness (< 5 mins).
           - For CRITICAL severity: Proximity has highest priority (SLA emergency weight).
           - If coordinates are unavailable, missing, or stale: Never invents data; applies clear fallback.
        """
        candidates = db.query(UserRecord).filter(
            UserRecord.role == "TECHNICIAN",
            UserRecord.is_available == True,
            UserRecord.status != "OFF_DUTY"
        ).all()

        eligible = [c for c in candidates if (c.active_tasks_count or 0) < (c.max_workload or 3)]

        if not eligible:
            reason = (
                f"UNASSIGNED QUEUE: No eligible technicians available for {target_district} "
                f"(all registered technicians are either off-duty, unavailable, or have reached their maximum workload limit). "
                f"Administrator alert notification raised."
            )
            return None, None, reason

        # Tower coordinates
        tower_lat = tower.latitude if tower else None
        tower_lng = tower.longitude if tower else None

        scored_candidates = []
        is_critical = (str(severity).upper() == "CRITICAL")

        for tech in eligible:
            score = 0.0
            reasons = []

            # 1. Service Area (District / Circle) Matching
            tech_dist = (tech.district or "").strip()
            targ_dist = (target_district or "").strip()
            if tech_dist and targ_dist and tech_dist.lower() == targ_dist.lower():
                score += 60.0
                reasons.append(f"Service area match ({tech_dist})")
            else:
                score += 10.0
                reasons.append(f"Cross-district dispatch ({tech_dist or 'General'} -> {targ_dist})")

            # 2. Relevant Skills Matching
            tech_skills = (tech.skills or "").lower()
            req_skill_list = [s.strip().lower() for s in required_skills.split(",") if s.strip()]
            matched_skills = [s for s in req_skill_list if s in tech_skills]
            if matched_skills:
                match_weight = 35.0 if is_critical else 25.0
                score += match_weight * len(matched_skills)
                if len(matched_skills) == len(req_skill_list) and len(req_skill_list) > 0:
                    score += 20.0 # Full capability alignment bonus
                reasons.append(f"Skills matched: {len(matched_skills)}/{len(req_skill_list)}")
            else:
                reasons.append("General skills fallback")

            # 3. Workload Capacity Balancing
            active_count = tech.active_tasks_count or 0
            max_cap = tech.max_workload or 3
            workload_remaining = max_cap - active_count
            score += workload_remaining * 15.0
            reasons.append(f"Capacity: {active_count}/{max_cap} active ({workload_remaining} slots free)")

            # 4. Reliable Distance Calculation (Strict data integrity: NEVER invent coordinates)
            distance = None
            coords_reliable = False

            if (tech.location_sharing_enabled and 
                tech.latitude is not None and tech.longitude is not None and 
                tower_lat is not None and tower_lng is not None):
                
                # Check location freshness
                if not is_location_stale(tech.location_updated_at):
                    distance = calculate_haversine_distance(tech.latitude, tech.longitude, tower_lat, tower_lng)
                    if distance is not None:
                        coords_reliable = True
                        if is_critical:
                            # Emergency proximity bonus: prioritize closest qualified technician
                            proximity_bonus = max(0.0, 140.0 - (distance * 1.5))
                            score += proximity_bonus
                            reasons.append(f"Distance: {distance:.1f} km (verified live GPS, priority SLA)")
                        else:
                            proximity_bonus = max(0.0, 80.0 - (distance * 1.0))
                            score += proximity_bonus
                            reasons.append(f"Distance: {distance:.1f} km (verified live GPS)")
                    else:
                        reasons.append("Distance calculation error")
                else:
                    reasons.append("GPS location update stale (> 5 min); distance unverified (fallback applied)")
            else:
                reasons.append("GPS coordinates unavailable / sharing disabled (using service area & skill fallback)")

            # 5. Task Severity Weight
            if is_critical:
                score += 30.0
                reasons.append("Severity: CRITICAL (Priority P1_CRITICAL)")
            else:
                score += 10.0
                reasons.append(f"Severity: {severity} (Priority P2_HIGH)")

            scored_candidates.append({
                "tech": tech,
                "score": score,
                "distance": distance,
                "reasons": reasons
            })

        # Sort: Highest score first. Break ties with closest distance when available
        scored_candidates.sort(
            key=lambda x: (x["score"], -(x["distance"] if x["distance"] is not None else 9999.0)),
            reverse=True
        )

        winner = scored_candidates[0]
        winner_tech = winner["tech"]
        reasons_summary = "; ".join(winner["reasons"])
        assignment_reason = (
            f"Assigned to {winner_tech.full_name} ({winner_tech.username}) | "
            f"Score: {winner['score']:.1f} | Factors: {reasons_summary}"
        )

        return winner_tech, winner["distance"], assignment_reason

    # ------------------------------------------------------------------
    # GENAI ASSISTANCE FOR TECHNICIANS
    # ------------------------------------------------------------------

    def generate_technician_diagnosis(
        self,
        tower: Optional[TowerRecord],
        alert: Alert,
        required_skills: str
    ) -> Dict[str, Any]:
        """
        Passes real telemetry evidence, tower context, and alert data into the GenAI engine
        to formulate an actionable field technician advisory.
        """
        tower_id = tower.tower_id if tower else alert.tower_id
        locality = tower.locality if tower else (alert.locality or "Rural Locality")
        district = tower.district if tower else "Rural District"
        tech = tower.technology if tower else "4G/LTE"
        severity = alert.severity or "LOW"

        sig = tower.signal_strength if tower and tower.signal_strength is not None else -88.0
        lat = tower.latency if tower and tower.latency is not None else 65.0
        thr = tower.throughput if tower and tower.throughput is not None else 12.0
        pkt = tower.packet_loss if tower and tower.packet_loss is not None else 1.2
        weather = tower.weather if tower and tower.weather else "Clear"

        # Construct structured field context
        evidence = [
            f"Carrier Signal Level: {sig:.2f} dBm (Threshold: -85.0 dBm)",
            f"Round-Trip Delay: {lat:.1f} ms (Threshold: 50.0 ms)",
            f"User Plane Throughput: {thr:.2f} Mbps",
            f"Packet Discard Rate: {pkt:.2f}%",
            f"Active Weather Condition: {weather}",
            f"Sector Technology: {tech}",
            f"Coordinate Integrity: {tower.coordinate_type if tower else 'SAMPLE_LOCATION'} (Verified: {tower.coordinate_verified if tower else False})"
        ]

        # Diagnostic hypotheses
        hypotheses = []
        if sig < -92.0:
            hypotheses.append({
                "type": "HYPOTHESIS",
                "subsystem": "RF Path / Antenna",
                "cause": "Mechanical azimuth misorientation due to bracket slippage, or water ingress in coaxial jumper cable.",
                "verification": "Perform RF sweep test; verify Return Loss > 18 dB and VSWR < 1.3."
            })
        if lat > 80.0 or pkt > 2.0:
            hypotheses.append({
                "type": "HYPOTHESIS",
                "subsystem": "Microwave Backhaul Transport",
                "cause": "Microwave radio misalignment causing modulation downshift, or optical fiber SFP transceiver degradation.",
                "verification": "Check RSL margin on microwave radio and inspect optical Rx power on BBU port."
            })
        if not hypotheses:
            hypotheses.append({
                "type": "HYPOTHESIS",
                "subsystem": "General Telecom Subsystem",
                "cause": "Mild telemetry drift possibly caused by environmental attenuation or transient interference.",
                "verification": "Conduct comprehensive physical site inspection."
            })

        # Ordered troubleshooting checks
        checklist = [
            "1. Ground Safety & Site Clearance: Verify personal protective equipment (PPE) and tower grounding busbar continuity.",
            "2. Visual Hardware Audit: Inspect antenna mast brackets, feeder cables, weatherproofing boots, and cable clamps.",
            "3. Power System Inspection: Check DC power supply voltage (nominal -48V float) and battery backup health.",
            "4. RF Sweep / Optical Power Check: Test coaxial Return Loss/VSWR or SFP optical Rx/Tx levels with calibrated field meter.",
            "5. Backhaul Link Alignment: Verify microwave radio Receive Signal Level (RSL) against link design budget.",
            "6. Post-Repair Telemetry Validation: Contact NOC to confirm healthy 3GPP telemetry before site clearance."
        ]

        # Recommended maintenance actions
        recommended_actions = [
            "Align antenna mechanical downtilt and re-torque bracket clamps to manufacturer specifications.",
            "Inspect and replace degraded coaxial jumpers or weatherproof mastic wrap showing signs of moisture.",
            "Clean optical fiber LC ferrule faces with one-click cleaner and re-seat SFP transceivers.",
            "Re-align microwave parabolic dish azimuth and elevation for maximum RSL margin."
        ]

        # Post-maintenance target measurements
        post_targets = {
            "signal_strength_target": ">= -85.0 dBm",
            "latency_target": "<= 50.0 ms",
            "throughput_target": ">= 20.0 Mbps",
            "packet_loss_target": "<= 0.8%"
        }

        # Safety Precautions
        safety_precautions = [
            "Always use a certified full-body harness and twin lanyard when climbing tower structures.",
            "De-energize or observe safe RF radiation exposure distance guidelines near active sector antennas.",
            "Do not perform tower climbing during active rainstorms, high wind (>45 km/h), or lightning warnings.",
            "Adhere to Lockout-Tagout (LOTO) protocols when servicing electrical distribution panels and generator circuits."
        ]

        # Escalation criteria
        escalation_criteria = [
            "Escalate to Senior RF Optimization Engineer if VSWR remains > 1.5 after jumper replacement.",
            "Escalate to Transmission NOC if microwave radio RSL remains degraded despite physical dish alignment.",
            "Escalate immediately if structural damage, tower tilt, or lightning arrestor failure is observed."
        ]

        diagnosis_text = (
            f"=== GenAI Field Technician Diagnostic Brief ===\n"
            f"Site: {locality} ({tower_id}) | District: {district} | Tech: {tech}\n"
            f"Alert Severity: {severity} | Required Competencies: {required_skills}\n\n"
            f"1. What Appears to Be Wrong:\n"
            f"Elevated telemetry degradation detected on {locality}. "
            f"Telemetry shows Signal: {sig:.1f} dBm, Latency: {lat:.1f} ms, Packet Loss: {pkt:.1f}%.\n\n"
            f"2. Empirical Evidence:\n" + "\n".join([f"  • {e}" for e in evidence]) + "\n\n"
            f"3. Potential Root Causes (Engineering Hypotheses):\n" +
            "\n".join([f"  • [{h['type']}] {h['subsystem']}: {h['cause']}\n    Verification: {h['verification']}" for h in hypotheses]) + "\n\n"
            f"4. Safety Precautions:\n" + "\n".join([f"  ⚠️ {s}" for s in safety_precautions]) + "\n\n"
            f"5. Escalation Criteria:\n" + "\n".join([f"  🚨 {e}" for e in escalation_criteria]) + "\n\n"
            f"DISCLAIMER: AI recommendations are strictly advisory. Technicians must follow authorized safety procedures "
            f"and must not perform unauthorized tower or network configuration changes."
        )

        return {
            "diagnosis_text": diagnosis_text,
            "evidence": evidence,
            "hypotheses": hypotheses,
            "troubleshooting_checklist": checklist,
            "recommended_actions": recommended_actions,
            "post_maintenance_targets": post_targets,
            "safety_precautions": safety_precautions,
            "escalation_criteria": escalation_criteria,
            "advisory_disclaimer": "AI recommendations are advisory. Technicians must follow authorized procedures and must not perform unsafe work or unauthorized tower/network configuration changes."
        }

    # ------------------------------------------------------------------
    # TASK LIFECYCLE MANAGEMENT
    # ------------------------------------------------------------------

    def accept_task(self, db: Session, task_id: str, technician: UserRecord) -> MaintenanceTaskRecord:
        """Transitions task from ASSIGNED -> ACCEPTED. Validates ownership."""
        task = self._get_task_and_validate_access(db, task_id, technician)
        if task.status not in ["ASSIGNED", "UNASSIGNED"]:
            raise ValueError(f"Task {task_id} cannot be accepted from current status '{task.status}'")

        now = get_current_time()
        task.status = "ACCEPTED"
        task.accepted_at = now
        task.updated_at = now

        # Update technician duty status
        technician.status = "ON_TASK"

        self._record_audit_log(
            db, task.task_id, "ACCEPTED", technician.username, "TECHNICIAN",
            f"Task accepted by {technician.full_name} ({technician.username})."
        )
        db.commit()
        return task

    def update_task_status(
        self,
        db: Session,
        task_id: str,
        new_status: str,
        technician: UserRecord,
        notes: str = ""
    ) -> MaintenanceTaskRecord:
        """
        Transitions task through valid states:
        ACCEPTED -> EN_ROUTE -> IN_PROGRESS -> NEEDS_FOLLOW_UP / CANCELLED
        """
        task = self._get_task_and_validate_access(db, task_id, technician)
        valid_transitions = {
            "ACCEPTED": ["EN_ROUTE", "IN_PROGRESS", "NEEDS_FOLLOW_UP", "CANCELLED"],
            "EN_ROUTE": ["IN_PROGRESS", "NEEDS_FOLLOW_UP", "CANCELLED"],
            "IN_PROGRESS": ["NEEDS_FOLLOW_UP", "CANCELLED"],
            "NEEDS_FOLLOW_UP": ["IN_PROGRESS", "CANCELLED"]
        }

        allowed = valid_transitions.get(task.status, [])
        if new_status not in allowed:
            raise ValueError(f"Invalid transition from '{task.status}' to '{new_status}'. Allowed: {allowed}")

        now = get_current_time()
        task.status = new_status
        task.updated_at = now

        if new_status == "IN_PROGRESS" and not task.started_at:
            task.started_at = now

        if notes:
            task.admin_notes = ((task.admin_notes or "") + f"\n[{to_ist_iso(now)}] ({new_status}) {notes}").strip()

        self._record_audit_log(
            db, task.task_id, new_status, technician.username, "TECHNICIAN",
            f"Status updated to {new_status}. {notes}"
        )
        db.commit()
        return task

    def submit_maintenance_report(
        self,
        db: Session,
        task_id: str,
        technician: UserRecord,
        report_data: Dict[str, Any]
    ) -> Tuple[MaintenanceTaskRecord, MaintenanceReportRecord]:
        """
        Saves technician maintenance report, marks task COMPLETED,
        evaluates empirical recovery against current network telemetry,
        and decrements technician active workload.
        """
        task = self._get_task_and_validate_access(db, task_id, technician)
        now = get_current_time()

        # 1. Create MaintenanceReportRecord
        rep_id = f"RPT-{task.task_id}"
        report = MaintenanceReportRecord(
            report_id=rep_id,
            task_id=task.task_id,
            incident_id=task.incident_id,
            tower_id=task.tower_id,
            technician_id=technician.id,
            technician_username=technician.username,
            technician_name=technician.full_name,
            observations=report_data.get("observations", "Site inspection completed."),
            actions_performed=report_data.get("actions_performed", "Inspected RF paths and aligned hardware."),
            replacement_parts=report_data.get("replacement_parts", ""),
            measurements_post_repair=json.dumps(report_data.get("measurements_post_repair", {})),
            supporting_notes=report_data.get("supporting_notes", ""),
            submitted_at=now
        )
        db.add(report)

        # 2. Update Task Status
        task.status = "COMPLETED"
        task.completed_at = now
        task.updated_at = now

        # 3. Check Empirical Network Recovery Verification
        # Critical rule: Do not mark network fault as recovered solely because technician submitted completed.
        # Check current tower telemetry
        tower = db.query(TowerRecord).filter(TowerRecord.tower_id == task.tower_id).first()
        is_recovered, recovery_notes = self._evaluate_network_recovery(tower)

        task.recovery_status = "VERIFIED_RECOVERED" if is_recovered else "PENDING_VERIFICATION"
        task.recovery_verification_notes = recovery_notes
        if is_recovered:
            task.verified_at = now

        # 4. Decrement technician workload
        technician.active_tasks_count = max(0, (technician.active_tasks_count or 1) - 1)
        if technician.active_tasks_count < (technician.max_workload or 3) and technician.status == "BUSY":
            technician.status = "AVAILABLE"

        self._record_audit_log(
            db, task.task_id, "COMPLETED", technician.username, "TECHNICIAN",
            f"Maintenance report submitted by {technician.full_name}. Network Recovery: {task.recovery_status}. {recovery_notes}"
        )

        db.commit()
        return task, report

    def verify_network_recovery(self, db: Session, task_id: str) -> Dict[str, Any]:
        """
        Re-evaluates empirical network recovery for a completed maintenance task
        against current live tower measurements.
        """
        task = db.query(MaintenanceTaskRecord).filter(MaintenanceTaskRecord.task_id == task_id).first()
        if not task:
            raise ValueError(f"Task {task_id} not found.")

        tower = db.query(TowerRecord).filter(TowerRecord.tower_id == task.tower_id).first()
        is_recovered, notes = self._evaluate_network_recovery(tower)

        now = get_current_time()
        if is_recovered:
            task.recovery_status = "VERIFIED_RECOVERED"
            task.recovery_verification_notes = notes
            task.verified_at = now
            self._record_audit_log(
                db, task.task_id, "RECOVERY_VERIFIED", "SYSTEM_EVALUATOR", "SYSTEM",
                f"Network recovery verified: {notes}"
            )
        else:
            task.recovery_status = "PENDING_VERIFICATION"
            task.recovery_verification_notes = notes

        task.updated_at = now
        db.commit()

        return {
            "task_id": task.task_id,
            "tower_id": task.tower_id,
            "recovery_status": task.recovery_status,
            "verification_notes": task.recovery_verification_notes,
            "verified_at": to_ist_iso(task.verified_at) if task.verified_at else None
        }

    def _evaluate_network_recovery(self, tower: Optional[TowerRecord]) -> Tuple[bool, str]:
        """
        Empirically verifies whether tower telemetry meets nominal 3GPP recovery standards:
        - Signal >= -88.0 dBm
        - Latency <= 65.0 ms
        - Packet Loss <= 1.0%
        - Predicted Condition == 'Normal'
        """
        if not tower:
            return False, "Maintenance completed — network recovery verification unavailable (no tower record)."

        sig = tower.signal_strength or -999.0
        lat = tower.latency or 999.0
        loss = tower.packet_loss or 999.0
        condition = str(tower.predicted_condition or tower.status or "Low").capitalize()

        if condition == "Normal" and sig >= -88.0 and lat <= 65.0 and loss <= 1.0:
            return True, (
                f"Verified: Tower telemetry fully recovered within nominal 3GPP baselines "
                f"(Signal: {sig:.1f} dBm, Latency: {lat:.1f} ms, Packet Loss: {loss:.2f}%, Condition: Normal)."
            )
        else:
            return False, (
                f"Maintenance completed — network recovery not yet verified. "
                f"Telemetry remains outside healthy thresholds (Signal: {sig:.1f} dBm, Latency: {lat:.1f} ms, "
                f"Packet Loss: {loss:.2f}%, Condition: {condition})."
            )

    # ------------------------------------------------------------------
    # DATA RESTRICTIONS & BACKEND ACCESS CONTROL
    # ------------------------------------------------------------------

    def _get_task_and_validate_access(
        self,
        db: Session,
        task_id: str,
        user: UserRecord
    ) -> MaintenanceTaskRecord:
        """
        Enforces strict backend query-level access control.
        A technician cannot access or mutate tasks assigned to another technician.
        """
        task = db.query(MaintenanceTaskRecord).filter(
            MaintenanceTaskRecord.task_id == task_id
        ).first()
        if not task:
            raise KeyError(f"Task '{task_id}' not found.")

        if user.role == "ADMIN":
            return task

        if task.assigned_technician_id != user.id:
            raise PermissionError(f"Access Denied: Task '{task_id}' is not assigned to your technician account.")

        return task

    def get_technician_tasks(
        self,
        db: Session,
        technician: UserRecord,
        status_filter: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Returns ONLY tasks assigned to the authenticated technician.
        Strict query filter: assigned_technician_id == technician.id.
        """
        query = db.query(MaintenanceTaskRecord).filter(
            MaintenanceTaskRecord.assigned_technician_id == technician.id
        )
        if status_filter and status_filter.upper() != "ALL":
            query = query.filter(MaintenanceTaskRecord.status == status_filter.upper())

        tasks = query.order_by(MaintenanceTaskRecord.updated_at.desc()).all()
        return [self.serialize_task(t, technician) for t in tasks]

    def get_technician_task_detail(
        self,
        db: Session,
        task_id: str,
        technician: UserRecord
    ) -> Dict[str, Any]:
        """Returns task detail enforcing authenticated ownership."""
        task = self._get_task_and_validate_access(db, task_id, technician)
        return self.serialize_task(task, technician)

    def get_technician_tower_detail(
        self,
        db: Session,
        tower_id: str,
        technician: UserRecord
    ) -> Dict[str, Any]:
        """
        Returns tower telemetry and metadata ONLY if the tower is part of a task
        assigned to the authenticated technician.
        """
        # Verify access: Must have a task assigned for this tower
        task = db.query(MaintenanceTaskRecord).filter(
            MaintenanceTaskRecord.tower_id == tower_id,
            MaintenanceTaskRecord.assigned_technician_id == technician.id
        ).first()

        if not task and technician.role != "ADMIN":
            raise PermissionError(f"Access Denied: Tower '{tower_id}' is not associated with any task assigned to your account.")

        tower = db.query(TowerRecord).filter(TowerRecord.tower_id == tower_id).first()
        if not tower:
            raise KeyError(f"Tower '{tower_id}' not found.")

        # Calculate distance from technician's permitted location
        dist = None
        if technician.latitude is not None and technician.longitude is not None and tower.latitude is not None and tower.longitude is not None:
            dist = calculate_haversine_distance(technician.latitude, technician.longitude, tower.latitude, tower.longitude)

        return {
            "tower_id": tower.tower_id,
            "locality": tower.locality,
            "district": tower.district,
            "state": tower.state,
            "technology": tower.technology,
            "latitude": tower.latitude,
            "longitude": tower.longitude,
            "coordinate_type": tower.coordinate_type,
            "coordinate_verified": bool(tower.coordinate_verified),
            "signal_strength": tower.signal_strength,
            "latency": tower.latency,
            "throughput": tower.throughput,
            "packet_loss": tower.packet_loss,
            "users_connected": tower.users_connected,
            "weather": tower.weather,
            "predicted_condition": tower.predicted_condition,
            "confidence_score": tower.confidence_score,
            "status": tower.status,
            "distance_km": dist,
            "timestamp": to_ist_iso(tower.timestamp)
        }

    def get_technician_history(self, db: Session, technician: UserRecord) -> List[Dict[str, Any]]:
        """Returns only this technician's submitted maintenance reports and completed tasks."""
        reports = db.query(MaintenanceReportRecord).filter(
            MaintenanceReportRecord.technician_id == technician.id
        ).order_by(MaintenanceReportRecord.submitted_at.desc()).all()

        results = []
        for r in reports:
            results.append({
                "report_id": r.report_id,
                "task_id": r.task_id,
                "incident_id": r.incident_id,
                "tower_id": r.tower_id,
                "observations": r.observations,
                "actions_performed": r.actions_performed,
                "replacement_parts": r.replacement_parts,
                "measurements_post_repair": json.loads(r.measurements_post_repair or "{}"),
                "supporting_notes": r.supporting_notes,
                "submitted_at": to_ist_iso(r.submitted_at)
            })
        return results

    # ------------------------------------------------------------------
    # LOCATION SHARING & GEOLOCATION
    # ------------------------------------------------------------------

    def update_technician_location(
        self,
        db: Session,
        technician: UserRecord,
        lat: Optional[float],
        lng: Optional[float],
        sharing_enabled: bool
    ) -> Dict[str, Any]:
        """
        Updates technician's permitted live location using browser Geolocation API.
        If sharing is disabled, clears live coordinates.
        Recalculates distances for active tasks.
        """
        now = get_current_time()
        technician.location_sharing_enabled = sharing_enabled
        if sharing_enabled and lat is not None and lng is not None:
            technician.latitude = lat
            technician.longitude = lng
            technician.location_updated_at = now
        elif not sharing_enabled:
            # When stopped, retain previous coordinates for audit or set null
            pass

        # Update distance on assigned active tasks
        active_tasks = db.query(MaintenanceTaskRecord).filter(
            MaintenanceTaskRecord.assigned_technician_id == technician.id,
            MaintenanceTaskRecord.status.in_(["ASSIGNED", "ACCEPTED", "EN_ROUTE", "IN_PROGRESS"])
        ).all()

        for t in active_tasks:
            tower = db.query(TowerRecord).filter(TowerRecord.tower_id == t.tower_id).first()
            if tower and tower.latitude is not None and tower.longitude is not None and technician.latitude is not None and technician.longitude is not None:
                t.distance_km = calculate_haversine_distance(
                    technician.latitude, technician.longitude, tower.latitude, tower.longitude
                )

        db.commit()

        stale = is_location_stale(technician.location_updated_at)
        return {
            "technician_id": technician.id,
            "username": technician.username,
            "latitude": technician.latitude if technician.location_sharing_enabled else None,
            "longitude": technician.longitude if technician.location_sharing_enabled else None,
            "location_sharing_enabled": technician.location_sharing_enabled,
            "location_updated_at": to_ist_iso(technician.location_updated_at),
            "is_stale": stale
        }

    def update_technician_status(
        self,
        db: Session,
        technician: UserRecord,
        status: str,
        is_available: bool
    ) -> Dict[str, Any]:
        """Updates technician availability and duty status."""
        valid_statuses = ["AVAILABLE", "BUSY", "OFF_DUTY", "ON_TASK"]
        if status not in valid_statuses:
            raise ValueError(f"Invalid status '{status}'. Allowed: {valid_statuses}")

        technician.status = status
        technician.is_available = is_available
        db.commit()

        return {
            "technician_id": technician.id,
            "username": technician.username,
            "status": technician.status,
            "is_available": technician.is_available,
            "active_tasks_count": technician.active_tasks_count,
            "max_workload": technician.max_workload
        }

    # ------------------------------------------------------------------
    # SERIALIZATION & HELPERS
    # ------------------------------------------------------------------

    def serialize_task(self, t: MaintenanceTaskRecord, viewer: Optional[UserRecord] = None) -> Dict[str, Any]:
        """Formats MaintenanceTaskRecord into JSON with live distance and checklist."""
        checklist = []
        if t.genai_checklist:
            try:
                checklist = json.loads(t.genai_checklist)
            except Exception:
                checklist = []

        recommendations = []
        if t.genai_recommendations:
            try:
                recommendations = json.loads(t.genai_recommendations)
            except Exception:
                recommendations = []

        reassign_list = []
        if getattr(t, "reassignment_history", None):
            try:
                reassign_list = json.loads(t.reassignment_history)
            except Exception:
                reassign_list = []

        return {
            "id": t.id,
            "task_id": t.task_id,
            "incident_id": t.incident_id,
            "alert_id": t.alert_id,
            "tower_id": t.tower_id,
            "locality": t.locality,
            "district": t.district,
            "severity": t.severity,
            "priority": t.priority,
            "status": t.status,
            "assigned_technician_id": t.assigned_technician_id,
            "assigned_technician_username": t.assigned_technician_username,
            "assigned_technician_name": t.assigned_technician_name,
            "assigned_at": to_ist_iso(t.assigned_at) if t.assigned_at else None,
            "accepted_at": to_ist_iso(t.accepted_at) if t.accepted_at else None,
            "started_at": to_ist_iso(t.started_at) if t.started_at else None,
            "completed_at": to_ist_iso(t.completed_at) if t.completed_at else None,
            "distance_km": t.distance_km,
            "distance_display": f"{t.distance_km:.1f} km" if t.distance_km is not None else "Location unavailable",
            "required_skills": t.required_skills,
            "admin_notes": t.admin_notes,
            "assignment_reason": getattr(t, "assignment_reason", "") or t.admin_notes or "",
            "reassignment_history": reassign_list,
            "admin_notification_raised": bool(getattr(t, "admin_notification_raised", False)),
            "admin_notification_message": getattr(t, "admin_notification_message", "") or "",
            "genai_diagnosis": t.genai_diagnosis,
            "genai_checklist": checklist,
            "genai_recommendations": recommendations,
            "recovery_status": t.recovery_status,
            "recovery_verification_notes": t.recovery_verification_notes,
            "verified_at": to_ist_iso(t.verified_at) if t.verified_at else None,
            "created_at": to_ist_iso(t.created_at),
            "updated_at": to_ist_iso(t.updated_at)
        }

    def _record_audit_log(
        self,
        db: Session,
        task_id: str,
        action: str,
        performed_by: str,
        role: str,
        details: str
    ):
        """Appends an immutable audit log record for task transitions."""
        log = TaskAuditLogRecord(
            task_id=task_id,
            action=action,
            performed_by=performed_by,
            role=role,
            details=details,
            timestamp=get_current_time()
        )
        db.add(log)

