import os
import asyncio
import random
import datetime
import json
from typing import Dict, Any, List, Optional
from database import SessionLocal, TowerRecord, Alert, PredictionHistory, get_current_time, IST
from ml_engine import MLEngine
from genai_engine import GenAIEngine
from trend_analysis import TrendAnalysisEngine
from incident_manager import IncidentManager

# Standard localities and towers from signal_metrics.csv dataset
BASE_NODES = [
    {"id": "TWR-100", "locality": "Anandpuri", "lat": 25.76239, "lng": 85.13667, "technology": "5G", "district": "Patna", "state": "Bihar", "coordinate_type": "SAMPLE_LOCATION", "coordinate_verified": False, "location_label": "Sample Location (Unverified Reference Coordinate)"},
    {"id": "TWR-101", "locality": "Anisabad", "lat": 25.44388, "lng": 85.05504, "technology": "5G", "district": "Bhojpur", "state": "Bihar", "coordinate_type": "SAMPLE_LOCATION", "coordinate_verified": False, "location_label": "Sample Location (Unverified Reference Coordinate)"},
    {"id": "TWR-102", "locality": "Ashok Rajpath", "lat": 25.67223, "lng": 85.12772, "technology": "3G", "district": "Patna", "state": "Bihar", "coordinate_type": "SAMPLE_LOCATION", "coordinate_verified": False, "location_label": "Sample Location (Unverified Reference Coordinate)"},
    {"id": "TWR-103", "locality": "Bailey Road", "lat": 25.62906, "lng": 85.25152, "technology": "3G", "district": "Patna", "state": "Bihar", "coordinate_type": "SAMPLE_LOCATION", "coordinate_verified": False, "location_label": "Sample Location (Unverified Reference Coordinate)"},
    {"id": "TWR-104", "locality": "Bankipore", "lat": 25.66451, "lng": 85.25417, "technology": "5G", "district": "Gaya", "state": "Bihar", "coordinate_type": "SAMPLE_LOCATION", "coordinate_verified": False, "location_label": "Sample Location (Unverified Reference Coordinate)"},
    {"id": "TWR-105", "locality": "Boring Canal Road", "lat": 25.72462, "lng": 85.23336, "technology": "LTE", "district": "Patna", "state": "Bihar", "coordinate_type": "SAMPLE_LOCATION", "coordinate_verified": False, "location_label": "Sample Location (Unverified Reference Coordinate)"},
    {"id": "TWR-106", "locality": "Boring Road", "lat": 25.61932, "lng": 85.18315, "technology": "3G", "district": "Patna", "state": "Bihar", "coordinate_type": "SAMPLE_LOCATION", "coordinate_verified": False, "location_label": "Sample Location (Unverified Reference Coordinate)"},
    {"id": "TWR-107", "locality": "Danapur", "lat": 25.70673, "lng": 85.11221, "technology": "LTE", "district": "Patna", "state": "Bihar", "coordinate_type": "SAMPLE_LOCATION", "coordinate_verified": False, "location_label": "Sample Location (Unverified Reference Coordinate)"},
    {"id": "TWR-108", "locality": "Exhibition Road", "lat": 25.62495, "lng": 84.98722, "technology": "4G", "district": "Patna", "state": "Bihar", "coordinate_type": "SAMPLE_LOCATION", "coordinate_verified": False, "location_label": "Sample Location (Unverified Reference Coordinate)"},
    {"id": "TWR-109", "locality": "Fraser Road", "lat": 25.57091, "lng": 85.02013, "technology": "3G", "district": "Bhojpur", "state": "Bihar", "coordinate_type": "SAMPLE_LOCATION", "coordinate_verified": False, "location_label": "Sample Location (Unverified Reference Coordinate)"},
    {"id": "TWR-110", "locality": "Gandhi Maidan", "lat": 25.64208, "lng": 85.03606, "technology": "4G", "district": "Patna", "state": "Bihar", "coordinate_type": "SAMPLE_LOCATION", "coordinate_verified": False, "location_label": "Sample Location (Unverified Reference Coordinate)"},
    {"id": "TWR-111", "locality": "Gardanibagh", "lat": 25.45464, "lng": 85.16617, "technology": "3G", "district": "Nalanda", "state": "Bihar", "coordinate_type": "SAMPLE_LOCATION", "coordinate_verified": False, "location_label": "Sample Location (Unverified Reference Coordinate)"},
    {"id": "TWR-112", "locality": "Kankarbagh", "lat": 25.64459, "lng": 85.11806, "technology": "5G", "district": "Patna", "state": "Bihar", "coordinate_type": "SAMPLE_LOCATION", "coordinate_verified": False, "location_label": "Sample Location (Unverified Reference Coordinate)"},
    {"id": "TWR-113", "locality": "Kidwaipuri", "lat": 25.51554, "lng": 85.06676, "technology": "3G", "district": "Nalanda", "state": "Bihar", "coordinate_type": "SAMPLE_LOCATION", "coordinate_verified": False, "location_label": "Sample Location (Unverified Reference Coordinate)"},
    {"id": "TWR-114", "locality": "Kumhrar", "lat": 25.70606, "lng": 85.26221, "technology": "LTE", "district": "Patna", "state": "Bihar", "coordinate_type": "SAMPLE_LOCATION", "coordinate_verified": False, "location_label": "Sample Location (Unverified Reference Coordinate)"},
    {"id": "TWR-115", "locality": "Pataliputra", "lat": 25.54284, "lng": 85.12961, "technology": "4G", "district": "Patna", "state": "Bihar", "coordinate_type": "SAMPLE_LOCATION", "coordinate_verified": False, "location_label": "Sample Location (Unverified Reference Coordinate)"},
    {"id": "TWR-116", "locality": "Patliputra Colony", "lat": 25.47447, "lng": 85.07557, "technology": "3G", "district": "Patna", "state": "Bihar", "coordinate_type": "SAMPLE_LOCATION", "coordinate_verified": False, "location_label": "Sample Location (Unverified Reference Coordinate)"},
    {"id": "TWR-117", "locality": "Phulwari Sharif", "lat": 25.50232, "lng": 85.13083, "technology": "3G", "district": "Gaya", "state": "Bihar", "coordinate_type": "SAMPLE_LOCATION", "coordinate_verified": False, "location_label": "Sample Location (Unverified Reference Coordinate)"},
    {"id": "TWR-118", "locality": "Rajendra Nagar", "lat": 25.68251, "lng": 85.26465, "technology": "LTE", "district": "Patna", "state": "Bihar", "coordinate_type": "SAMPLE_LOCATION", "coordinate_verified": False, "location_label": "Sample Location (Unverified Reference Coordinate)"},
    {"id": "TWR-119", "locality": "S.K. Puri", "lat": 25.61002, "lng": 85.02348, "technology": "5G", "district": "Patna", "state": "Bihar", "coordinate_type": "SAMPLE_LOCATION", "coordinate_verified": False, "location_label": "Sample Location (Unverified Reference Coordinate)"},
]

SELECTABLE_SCENARIOS = [
    "Normal Operation",
    "Gradual Degradation",
    "Sudden Network Outage",
    "Recovery"
]

SIMULATED_DISCLAIMER = (
    "SIMULATED TELEMETRY: Data generated by 5-second simulated telemetry pipeline "
    "for NOC monitoring and predictive maintenance validation. Not actual live telecom provider data."
)

def get_tower_baseline_profile(node: dict) -> dict:
    """
    Returns authentic technology-specific baselines and designated operational status.
    Prevents artificial 'look-alike' readings across towers while ensuring realistic NOC diversity:
    - 5G towers: High throughput (65-88 Mbps), low latency (16-25 ms), strong signal (-72 to -76 dBm)
    - 4G/LTE towers: Medium throughput (26-44 Mbps), medium latency (34-48 ms), signal (-79 to -84 dBm)
    - 3G towers: Low throughput (7-14 Mbps), higher latency (60-85 ms), signal (-86 to -93 dBm)
    - TWR-105: Designated gradual deterioration tower (feeder attenuation, rising latency, decay)
    - TWR-107: Designated critical outage tower (backhaul sever, severe drop)
    - TWR-102: Designated 3G congested / low condition tower
    """
    tid = node["id"]
    tech = str(node.get("technology", "4G")).upper()

    if tid == "TWR-107":
        return {
            "target_signal": -109.5,
            "target_latency": 245.0,
            "target_throughput": 0.45,
            "target_loss": 12.5,
            "target_users": 210,
            "target_congestion": 92.0,
            "weather": "Storm",
            "is_critical_outage": True,
            "is_gradual_degrading": False,
            "status_label": "Critical Outage"
        }
    elif tid == "TWR-105":
        return {
            "target_signal": -95.0,
            "target_latency": 92.0,
            "target_throughput": 8.5,
            "target_loss": 1.5,
            "target_users": 165,
            "target_congestion": 68.0,
            "weather": "Rain",
            "is_critical_outage": False,
            "is_gradual_degrading": True,
            "status_label": "Gradual Drift"
        }
    elif tid == "TWR-102":
        return {
            "target_signal": -93.5,
            "target_latency": 88.0,
            "target_throughput": 4.8,
            "target_loss": 1.1,
            "target_users": 115,
            "target_congestion": 72.0,
            "weather": "Cloudy",
            "is_critical_outage": False,
            "is_gradual_degrading": False,
            "status_label": "Low Condition"
        }

    # Deterministic technology-specific baseline per tower ID
    digits = ''.join(c for c in tid if c.isdigit())
    node_num = int(digits) if digits else 100
    offset = ((node_num * 17) % 11) - 5 # between -5 and +5

    if "5G" in tech:
        return {
            "target_signal": round(-74.0 + (offset * 0.4), 2),
            "target_latency": round(20.0 + (offset * 0.8), 2),
            "target_throughput": round(76.0 + (offset * 2.2), 2),
            "target_loss": round(max(0.05, 0.12 + (offset * 0.015)), 2),
            "target_users": 160 + offset * 8,
            "target_congestion": round(22.0 + offset * 1.5, 1),
            "weather": "Clear",
            "is_critical_outage": False,
            "is_gradual_degrading": False,
            "status_label": "Nominal 5G"
        }
    elif "3G" in tech:
        return {
            "target_signal": round(-89.0 + (offset * 0.5), 2),
            "target_latency": round(72.0 + (offset * 2.5), 2),
            "target_throughput": round(10.5 + (offset * 0.6), 2),
            "target_loss": round(max(0.25, 0.45 + (offset * 0.03)), 2),
            "target_users": 65 + offset * 4,
            "target_congestion": round(38.0 + offset * 2.0, 1),
            "weather": "Clear" if offset % 2 == 0 else "Cloudy",
            "is_critical_outage": False,
            "is_gradual_degrading": False,
            "status_label": "Nominal 3G"
        }
    else: # 4G / LTE
        return {
            "target_signal": round(-81.5 + (offset * 0.5), 2),
            "target_latency": round(41.0 + (offset * 1.5), 2),
            "target_throughput": round(34.0 + (offset * 1.8), 2),
            "target_loss": round(max(0.12, 0.22 + (offset * 0.02)), 2),
            "target_users": 110 + offset * 6,
            "target_congestion": round(28.0 + offset * 1.8, 1),
            "weather": "Clear" if offset % 2 == 0 else "Cloudy",
            "is_critical_outage": False,
            "is_gradual_degrading": False,
            "status_label": "Nominal 4G"
        }

class RealTimeSimulationPipeline:
    def __init__(self, ml_engine: MLEngine, genai_engine: GenAIEngine, incident_manager: Optional[IncidentManager] = None, technician_service: Optional[Any] = None):
        self.ml_engine = ml_engine
        self.genai_engine = genai_engine
        self.trend_engine = TrendAnalysisEngine(default_window_size=15)
        self.incident_manager = incident_manager or IncidentManager()
        self.technician_service = technician_service
        self.is_running = True
        self.interval_seconds = 5
        self.total_simulations_count = 0
        self.current_node_index = 0
        self.active_scenario = "Normal Operation"
        self.selectable_scenarios = list(SELECTABLE_SCENARIOS)
        self.latest_measurement: Optional[Dict[str, Any]] = None
        self.recent_history: List[Dict[str, Any]] = []
        self.max_history_len = 100
        self._task = None

        # Internal evolving state per tower to ensure temporal continuity and physical consistency
        self.tower_states: Dict[str, Dict[str, Any]] = {}
        for node in BASE_NODES:
            prof = get_tower_baseline_profile(node)
            self.tower_states[node["id"]] = {
                "signal_strength": prof["target_signal"],
                "latency": prof["target_latency"],
                "throughput": prof["target_throughput"],
                "packet_loss": prof["target_loss"],
                "users_connected": prof["target_users"],
                "congestion": prof["target_congestion"],
                "weather": prof["weather"],
                "degradation_step": 0,
                "recovery_step": 0
            }

    def set_scenario(self, scenario_name: str) -> str:
        """
        Updates the active simulation scenario.
        Must be one of the four selectable scenarios:
        - 'Normal Operation'
        - 'Gradual Degradation'
        - 'Sudden Network Outage'
        - 'Recovery'
        """
        for s in SELECTABLE_SCENARIOS:
            if s.lower() == scenario_name.strip().lower():
                self.active_scenario = s
                # Reset transition steps for all towers upon scenario change
                for tid in self.tower_states:
                    self.tower_states[tid]["degradation_step"] = 0
                    self.tower_states[tid]["recovery_step"] = 0
                print(f"[Simulation Pipeline] Active scenario set to: '{self.active_scenario}'")
                return self.active_scenario
        raise ValueError(f"Invalid scenario '{scenario_name}'. Available scenarios: {SELECTABLE_SCENARIOS}")

    def sample_realistic_measurement(self, node: dict) -> dict:
        """
        Generates realistic network telemetry independently of the ML model's prediction.
        Implements evolving, internally consistent measurements based on the active scenario:
        1. Normal Operation: gentle fluctuation around healthy baseline.
        2. Gradual Degradation: smooth step-by-step drift across signal, latency, throughput, packet loss.
        3. Sudden Network Outage: sharp plunge to critical failure thresholds.
        4. Recovery: step-by-step restoration from degraded state back to normal baselines.
        """
        tower_id = node["id"]
        prof = get_tower_baseline_profile(node)
        state = self.tower_states.setdefault(tower_id, {
            "signal_strength": prof["target_signal"],
            "latency": prof["target_latency"],
            "throughput": prof["target_throughput"],
            "packet_loss": prof["target_loss"],
            "users_connected": prof["target_users"],
            "congestion": prof["target_congestion"],
            "weather": prof["weather"],
            "degradation_step": 0,
            "recovery_step": 0
        })

        scenario = self.active_scenario

        if scenario == "Normal Operation":
            if prof.get("is_critical_outage"):
                # Critical Outage tower (TWR-107) remains in severe failure thresholds
                state["signal_strength"] = round(float(min(-104.0, max(-118.0, random.gauss(-109.5, 1.8)))), 2)
                state["latency"] = round(float(max(190.0, min(320.0, random.gauss(245.0, 15.0)))), 2)
                state["throughput"] = round(float(max(0.2, min(0.85, random.uniform(0.3, 0.7)))), 2)
                state["packet_loss"] = round(float(max(8.0, min(17.0, random.uniform(10.0, 15.0)))), 2)
                state["users_connected"] = int(random.randint(180, 240))
                state["congestion"] = round(float(random.uniform(88.0, 96.0)), 1)
                state["weather"] = "Storm"
            elif prof.get("is_gradual_degrading"):
                # Gradual Deterioration tower (TWR-105) smoothly evolves through progressive deterioration
                step = state.get("degradation_step", 0) + 1
                state["degradation_step"] = step
                cycle_phase = (step % 25) / 24.0 # 0.0 to 1.0 progressive cycle
                # Signal progressively attenuates
                state["signal_strength"] = round(float(-81.0 - (cycle_phase * 18.0) + random.gauss(0, 0.4)), 2)
                # Latency creeps upward
                state["latency"] = round(float(38.0 + (cycle_phase * 72.0) + random.gauss(0, 1.5)), 2)
                # Throughput drops proportionally
                state["throughput"] = round(float(max(3.5, 36.0 - (cycle_phase * 29.0) + random.gauss(0, 0.8))), 2)
                # Packet loss creeps up
                state["packet_loss"] = round(float(max(0.2, 0.22 + (cycle_phase * 1.5) + random.gauss(0, 0.04))), 2)
                state["users_connected"] = int(max(90, 110 + int(cycle_phase * 75) + random.randint(-4, 4)))
                state["congestion"] = round(float(min(85.0, 28.0 + (cycle_phase * 45.0) + random.uniform(-1.0, 1.0))), 1)
                state["weather"] = "Rain" if cycle_phase > 0.5 else "Cloudy"
            else:
                # Bounded mean-reverting random walk around its specific technology baseline
                target_signal = prof["target_signal"]
                state["signal_strength"] = round(float(min(target_signal + 3.5, max(target_signal - 3.5, state["signal_strength"] * 0.7 + target_signal * 0.3 + random.gauss(0, 0.5)))), 2)

                target_latency = prof["target_latency"]
                state["latency"] = round(float(max(target_latency * 0.75, min(target_latency * 1.35, state["latency"] * 0.7 + target_latency * 0.3 + random.gauss(0, 1.5)))), 2)

                target_throughput = prof["target_throughput"]
                state["throughput"] = round(float(max(target_throughput * 0.75, min(target_throughput * 1.3, state["throughput"] * 0.7 + target_throughput * 0.3 + random.gauss(0, 1.2)))), 2)

                target_loss = prof["target_loss"]
                state["packet_loss"] = round(float(max(0.04, min(target_loss * 2.0, state["packet_loss"] * 0.7 + target_loss * 0.3 + random.gauss(0, 0.03)))), 2)

                state["users_connected"] = int(max(20, min(300, state["users_connected"] + random.randint(-4, 4))))
                state["congestion"] = round(float(max(10.0, min(50.0, state["congestion"] + random.uniform(-1.0, 1.0)))), 1)
                state["weather"] = prof["weather"]

        elif scenario == "Gradual Degradation":
            # Step-by-step progressive deterioration evolving smoothly over time
            state["degradation_step"] = state.get("degradation_step", 0) + 1

            # Signal steadily attenuates
            state["signal_strength"] = round(float(max(-105.0, state["signal_strength"] - random.uniform(1.2, 2.4))), 2)

            # Latency creeps upward proportionally
            state["latency"] = round(float(min(175.0, state["latency"] + random.uniform(6.0, 13.0))), 2)

            # Throughput drops proportionally
            state["throughput"] = round(float(max(1.1, state["throughput"] - random.uniform(1.8, 3.2))), 2)

            # Packet loss climbs proportionally
            state["packet_loss"] = round(float(min(6.5, state["packet_loss"] + random.uniform(0.2, 0.45))), 2)

            state["users_connected"] = int(max(90, min(260, state["users_connected"] + random.randint(3, 10))))
            state["congestion"] = round(float(min(85.0, state["congestion"] + random.uniform(2.5, 5.0))), 1)
            state["weather"] = "Cloudy" if state["signal_strength"] > -91.0 else "Rain"

        elif scenario == "Sudden Network Outage":
            # Sharp immediate plunge: catastrophic failure (e.g. backhaul severed / extreme storm blowout)
            state["signal_strength"] = round(float(min(-104.0, max(-118.0, random.gauss(-110.0, 2.5)))), 2)
            state["latency"] = round(float(max(190.0, min(340.0, random.gauss(245.0, 22.0)))), 2)
            state["throughput"] = round(float(max(0.2, min(0.9, random.uniform(0.3, 0.85)))), 2)
            state["packet_loss"] = round(float(max(7.5, min(18.0, random.uniform(9.0, 16.0)))), 2)
            state["users_connected"] = int(random.randint(140, 310))
            state["congestion"] = round(float(random.uniform(85.0, 98.0)), 1)
            state["weather"] = "Storm"

        elif scenario == "Recovery":
            # Step-by-step progressive restoration toward technology baseline
            state["recovery_step"] = state.get("recovery_step", 0) + 1
            target_signal = prof["target_signal"]
            target_latency = prof["target_latency"]
            target_throughput = prof["target_throughput"]
            target_loss = prof["target_loss"]
            state["signal_strength"] = round(float(state["signal_strength"] * 0.65 + target_signal * 0.35 + random.gauss(0, 0.4)), 2)
            state["latency"] = round(float(state["latency"] * 0.65 + target_latency * 0.35 + random.gauss(0, 1.2)), 2)
            state["throughput"] = round(float(state["throughput"] * 0.65 + target_throughput * 0.35 + random.gauss(0, 0.8)), 2)
            state["packet_loss"] = round(float(state["packet_loss"] * 0.65 + target_loss * 0.35 + random.gauss(0, 0.03)), 2)
            state["users_connected"] = int(max(40, state["users_connected"] - random.randint(5, 12)))
            state["congestion"] = round(float(max(15.0, state["congestion"] - random.uniform(4.0, 10.0))), 1)
            state["weather"] = "Clear"

        now_time = get_current_time()
        now_iso = now_time.isoformat()

        return {
            "tower_id": str(node["id"]),
            "locality": str(node["locality"]),
            "latitude": float(node["lat"]),
            "longitude": float(node["lng"]),
            "technology": str(node["technology"]),
            "district": str(node.get("district", "Patna")),
            "state": str(node.get("state", "Bihar")),
            "circle": "Bihar/Jharkhand (MCC 404/405 - Karnataka circle cataloged in MCC-MNC records)",
            # Geographic coordinate integrity
            "coordinate_type": "SAMPLE_LOCATION",
            "coordinate_verified": False,
            "coordinate_label": "Sample Location (Unverified Geographic Reference Coordinate)",
            # Regulatory operator code provenance
            "operator_code_interpretation": "National Regulatory Spectrum Allocation (DoT/TRAI MCC-MNC mapping). Does NOT infer actual physical tower ownership or real-time cell site status.",
            # Physical evolving telemetry measurements
            "signal_strength": state["signal_strength"],
            "latency": state["latency"],
            "throughput": state["throughput"],
            "packet_loss": state["packet_loss"],
            "users_connected": state["users_connected"],
            "congestion": state["congestion"],
            "weather": state["weather"],
            "timestamp": now_iso,
            # Explicit simulation metadata
            "simulation_scenario": str(self.active_scenario),
            "is_simulated": True,
            "data_source": "SIMULATED",
            "actual_telecom_data": False,
            "disclaimer": SIMULATED_DISCLAIMER
        }

    async def execute_simulation_step(self) -> dict:
        """
        1. Generates evolving telemetry independently of predicted condition.
        2. Passes telemetry through actual trained ML models (Random Forest & Isolation Forest).
        3. Random Forest maps strictly to Normal, Low, or Critical with actual model confidence.
        4. Trend analysis tracks rolling drift and persistent degradation independently.
        5. Stores timestamps, tower IDs, telemetry, predictions, and scenario labels in database.
        """
        node = BASE_NODES[self.current_node_index % len(BASE_NODES)]
        self.current_node_index += 1

        # 1. Generate realistic evolving telemetry
        measurement = self.sample_realistic_measurement(node)

        # 2. Pass telemetry through the actual trained ML models
        ml_res = self.ml_engine.predict(measurement)
        predicted_condition = str(ml_res["predicted_condition"]) # strictly Normal, Low, or Critical from model
        confidence_score = ml_res.get("confidence_score")
        confidence_display = str(ml_res.get("confidence_display", "N/A"))
        conf_supported = bool(ml_res.get("model_supported_confidence", True))
        prediction_type = str(ml_res.get("prediction_type", "ML Model Prediction"))
        model_used = str(ml_res.get("model_used", "Random Forest Classifier (rf_classifier.joblib)"))
        risk_score = int(ml_res.get("risk_score", 30))
        failure_prob = float(ml_res.get("failure_probability", 0.05))

        # Isolation Forest anomaly detection (evaluated separately)
        anomaly_dict = ml_res.get("anomaly_detection", {})
        is_anomaly = bool(anomaly_dict.get("is_anomaly", False))
        anomaly_score = anomaly_dict.get("anomaly_score")

        now_time = get_current_time()
        now_iso = now_time.isoformat()

        # Default fallback incident event
        incident_event = {"action": "NOMINAL", "incident_id": "", "severity": "", "occurrence_count": 0, "duration_seconds": 0}

        # Database queries for contextual history & incidents
        db = SessionLocal()
        try:
            # Query recent history for trend analysis & GenAI context
            node_history = db.query(PredictionHistory).filter(
                PredictionHistory.tower_id == node["id"]
            ).order_by(PredictionHistory.timestamp.asc()).all()

            recent_dicts = [
                {
                    "timestamp": h.timestamp.isoformat() if h.timestamp else "",
                    "signal_strength": h.signal_strength,
                    "latency": h.latency,
                    "throughput": h.throughput,
                    "packet_loss": h.packet_loss,
                    "predicted_condition": h.predicted_condition,
                    "simulation_scenario": h.simulation_scenario
                }
                for h in node_history[-20:]
            ]
            trend_res = self.trend_engine.analyze_tower_telemetry(node["id"], recent_dicts)

            # Query active alerts for incident history context
            active_alerts = db.query(Alert).filter(
                Alert.tower_id == node["id"],
                Alert.is_resolved == False
            ).all()
            active_inc_list = [
                {
                    "severity": a.severity,
                    "occurrence_count": a.occurrence_count or 1,
                    "first_detected": a.first_detected.isoformat() if a.first_detected else "",
                    "message": a.message
                }
                for a in active_alerts
            ]

            # 3. GenAI Diagnosis with all 6 contextual inputs
            genai_res = self.genai_engine.explain(
                measurement=measurement,
                prediction_result=ml_res,
                recent_history=recent_dicts,
                anomaly_result=anomaly_dict,
                active_incidents=active_inc_list,
                trend_analysis=trend_res
            )
            explanation = genai_res["explanation"]
            rec_line = genai_res["short_recommendation"]

            # 4. Database Transaction: Update Tower, Alerts (deduplicated), PredictionHistory
            # Update TowerRecord
            record = db.query(TowerRecord).filter(TowerRecord.tower_id == node["id"]).first()
            if not record:
                record = TowerRecord(
                    tower_id=node["id"],
                    locality=node["locality"],
                    latitude=node["lat"],
                    longitude=node["lng"]
                )
                db.add(record)

            record.technology = node["technology"]
            record.signal_strength = measurement["signal_strength"]
            record.latency = measurement["latency"]
            record.throughput = measurement["throughput"]
            record.packet_loss = measurement["packet_loss"]
            record.users_connected = measurement["users_connected"]
            record.weather = measurement["weather"]
            record.status = "Critical" if predicted_condition == "Critical" else ("Warning" if predicted_condition == "Low" else "Healthy")
            record.predicted_condition = predicted_condition
            record.confidence_score = confidence_score
            record.risk_score = risk_score
            record.failure_probability = failure_prob
            record.is_anomaly = is_anomaly
            record.anomaly_score = anomaly_score
            record.is_simulated = True
            record.simulation_scenario = measurement["simulation_scenario"]
            record.prediction_type = prediction_type
            record.probable_root_cause = " | ".join(genai_res.get("causes", []))[:250]
            record.genai_recommendation = explanation
            record.trend_status = trend_res["overall_trend_status"]
            record.trend_risk_score = trend_res["risk_indicator"]["drift_risk_score"]
            record.preventive_inspection_recommended = trend_res["preventive_maintenance"]["recommended"]
            record.preventive_action_summary = trend_res["preventive_maintenance"]["summary"]
            record.coordinate_type = "SAMPLE_LOCATION"
            record.coordinate_verified = False
            record.timestamp = now_time

            # 5. Incident Lifecycle & Alert Deduplication via IncidentManager
            incident_event = self.incident_manager.process_telemetry_event(
                db=db,
                tower_id=node["id"],
                locality=node["locality"],
                predicted_condition=predicted_condition,
                confidence_score=confidence_score,
                metrics_dict={
                    "signal_strength": measurement["signal_strength"],
                    "latency": measurement["latency"],
                    "throughput": measurement["throughput"],
                    "packet_loss": measurement["packet_loss"],
                    "weather": measurement["weather"],
                    "simulation_scenario": measurement["simulation_scenario"]
                },
                probable_cause=record.probable_root_cause,
                genai_rec=rec_line,
                now_time=now_time
            )

            # 5b. Automatic Technician Task Assignment & Recovery Verification
            if self.technician_service:
                try:
                    if incident_event and incident_event.get("incident") and incident_event.get("action") in ["CREATED_NEW", "DEDUPLICATED_UPDATE"]:
                        self.technician_service.auto_create_or_update_task_for_alert(db, incident_event["incident"])
                    elif predicted_condition == "Normal":
                        from database import MaintenanceTaskRecord
                        pending_tasks = db.query(MaintenanceTaskRecord).filter(
                            MaintenanceTaskRecord.tower_id == node["id"],
                            MaintenanceTaskRecord.status == "COMPLETED",
                            MaintenanceTaskRecord.recovery_status == "PENDING_VERIFICATION"
                        ).all()
                        for pt in pending_tasks:
                            self.technician_service.verify_network_recovery(db, pt.task_id)
                except Exception as tech_err:
                    print(f"Technician pipeline automation note: {tech_err}")

            # 6. Store in Prediction History with Provenance & Validation Metadata
            val_report = ml_res.get("validation_report", {})
            pred_history = PredictionHistory(
                tower_id=node["id"],
                locality=node["locality"],
                district=node.get("district", ""),
                state=node.get("state", "Bihar"),
                technology=node["technology"],
                signal_strength=measurement["signal_strength"],
                latency=measurement["latency"],
                throughput=measurement["throughput"],
                packet_loss=measurement["packet_loss"],
                users_connected=measurement["users_connected"],
                weather=measurement["weather"],
                predicted_condition=predicted_condition,
                confidence_score=confidence_score,
                failure_probability=failure_prob,
                is_anomaly=is_anomaly,
                anomaly_score=anomaly_score,
                is_simulated=True,
                simulation_scenario=measurement["simulation_scenario"],
                prediction_type=prediction_type,
                model_used=model_used,
                data_source="SIMULATED",
                coordinate_type="SAMPLE_LOCATION",
                coordinate_verified=False,
                imputation_applied=bool(val_report.get("imputation_applied", False)),
                imputation_details=json.dumps(val_report.get("validation_notes", [])),
                fallback_reason=str(ml_res.get("fallback_reason") or ""),
                probable_cause=record.probable_root_cause,
                genai_explanation=explanation[:500],
                recommended_action=rec_line,
                timestamp=now_time
            )
            db.add(pred_history)
            db.commit()

        except Exception as e:
            print(f"[Simulation Step Error] Database update failed: {e}")
            db.rollback()
            trend_res = self.trend_engine._empty_result(node["id"])
            explanation = "Diagnosis pending database sync."
            rec_line = "Maintain routine telemetry polling."
            genai_res = {"provider": "Rule-Based Fallback", "is_fallback": True, "structured_diagnosis": {}}
        finally:
            db.close()

        # Update in-memory stream for fast API serving
        self.total_simulations_count += 1

        event_payload = {
            "step_id": self.total_simulations_count,
            "tower_id": str(node["id"]),
            "locality": str(node["locality"]),
            "district": str(node.get("district", "Patna")),
            "state": str(node.get("state", "Bihar")),
            "technology": str(node["technology"]),
            "telemetry": {
                "signal_strength": float(measurement["signal_strength"]),
                "latency": float(measurement["latency"]),
                "throughput": float(measurement["throughput"]),
                "packet_loss": float(measurement["packet_loss"]),
                "users_connected": int(measurement["users_connected"]),
                "congestion": float(measurement["congestion"]),
                "weather": str(measurement["weather"])
            },
            # Actual ML prediction from Random Forest
            "prediction": {
                "predicted_condition": predicted_condition, # strictly Normal, Low, or Critical
                "confidence_score": confidence_score,
                "confidence_display": confidence_display,
                "model_supported_confidence": conf_supported,
                "prediction_type": prediction_type,
                "model_used": model_used,
                "fallback_active": bool(ml_res.get("fallback_active", False)),
                "risk_score": risk_score,
                "failure_probability": failure_prob,
                "class_probabilities": ml_res.get("class_probabilities", {})
            },
            # Isolation Forest anomaly detection (evaluated separately)
            "anomaly_detection": {
                "is_anomaly": is_anomaly,
                "anomaly_score": anomaly_score,
                "detector_used": str(anomaly_dict.get("detector_used", "IsolationForest (isolation_forest.joblib)"))
            },
            # Independent Historical Trend & Degradation Analysis
            "trend_analysis": {
                "overall_trend_status": trend_res.get("overall_trend_status", "Stable"),
                "has_gradual_deterioration": bool(trend_res.get("has_gradual_deterioration", False)),
                "is_persistent_degradation": bool(trend_res.get("is_persistent_degradation", False)),
                "degrading_metrics": trend_res.get("degrading_metrics", []),
                "drift_risk_score": trend_res.get("risk_indicator", {}).get("drift_risk_score", 10),
                "risk_band": trend_res.get("risk_indicator", {}).get("risk_band", "Nominal Stability"),
                "preventive_inspection_recommended": bool(trend_res.get("preventive_maintenance", {}).get("recommended", False)),
                "preventive_summary": trend_res.get("preventive_maintenance", {}).get("summary", ""),
                "metrics_slopes": {
                    "signal_slope": trend_res.get("metrics", {}).get("signal_strength", {}).get("slope_per_step", 0.0),
                    "latency_slope": trend_res.get("metrics", {}).get("latency", {}).get("slope_per_step", 0.0),
                    "throughput_slope": trend_res.get("metrics", {}).get("throughput", {}).get("slope_per_step", 0.0),
                    "packet_loss_slope": trend_res.get("metrics", {}).get("packet_loss", {}).get("slope_per_step", 0.0)
                }
            },
            "genai": {
                "provider": str(genai_res["provider"]),
                "is_fallback": bool(genai_res["is_fallback"]),
                "summary": str(rec_line),
                "explanation": str(explanation),
                "structured_diagnosis": genai_res.get("structured_diagnosis", {})
            },
            "incident_event": {
                "action": str(incident_event.get("action", "NOMINAL")),
                "incident_id": str(incident_event.get("incident_id", "")),
                "severity": str(incident_event.get("severity", "")),
                "occurrence_count": int(incident_event.get("occurrence_count", 1) or 1),
                "duration_seconds": int(incident_event.get("duration_seconds", 0) or 0)
            },
            # Complete Data Provenance and Pipeline Component Tracking
            "data_provenance": {
                "telemetry_source": "SIMULATED",
                "is_simulated": True,
                "coordinate_type": "SAMPLE_LOCATION",
                "coordinate_verified": False,
                "coordinate_label": "Sample Location (Unverified Geographic Reference Coordinate)",
                "operator_code_interpretation": "National Regulatory Spectrum Allocation (DoT/TRAI MCC-MNC mapping). Does NOT infer actual physical tower ownership or real-time cell site status.",
                "pipeline_components": {
                    "condition_classifier": {
                        "method": str(ml_res.get("prediction_method", "TRAINED_RANDOM_FOREST")),
                        "model": str(ml_res.get("model_used", "Random Forest Classifier (rf_classifier.joblib)")),
                        "is_fallback": bool(ml_res.get("fallback_active", False)),
                        "fallback_reason": ml_res.get("fallback_reason")
                    },
                    "anomaly_detector": {
                        "method": str(ml_res.get("anomaly_detection", {}).get("detection_method", "UNSUPERVISED_ANOMALY_DETECTION")),
                        "detector": str(ml_res.get("anomaly_detection", {}).get("detector_used", "IsolationForest (isolation_forest.joblib)"))
                    },
                    "trend_analysis": {
                        "method": "HEURISTIC_ROLLING_REGRESSION",
                        "status": str(trend_res.get("overall_trend_status", "Stable")),
                        "drift_risk_score": int(trend_res.get("risk_indicator", {}).get("drift_risk_score", 10))
                    },
                    "genai_diagnostics": {
                        "provider": str(genai_res.get("provider")),
                        "is_fallback": bool(genai_res.get("is_fallback", False))
                    }
                },
                "data_validation": ml_res.get("validation_report", {})
            },
            # Simulation scenario metadata and visible disclaimer
            "simulation_meta": {
                "is_simulated": True,
                "data_source": "SIMULATED",
                "simulation_scenario": str(measurement["simulation_scenario"]),
                "selectable_scenarios": self.selectable_scenarios,
                "label": "SIMULATED TELEMETRY PIPELINE (Every 5s Evolving Stream)",
                "actual_live_data": False,
                "interval_sec": self.interval_seconds,
                "timestamp": str(measurement["timestamp"]),
                "disclaimer": SIMULATED_DISCLAIMER
            }
        }

        self.latest_measurement = event_payload
        self.recent_history.append(event_payload)
        if len(self.recent_history) > self.max_history_len:
            self.recent_history.pop(0)

        return event_payload

    async def _run_loop(self):
        print(f"[Simulation Pipeline] Real-time 5-second simulation background loop started (Scenario: '{self.active_scenario}').")
        while True:
            try:
                if self.is_running:
                    await self.execute_simulation_step()
                await asyncio.sleep(self.interval_seconds)
            except asyncio.CancelledError:
                print("[Simulation Pipeline] Background loop cancelled.")
                break
            except Exception as e:
                print(f"[Simulation Pipeline Exception] {e}")
                await asyncio.sleep(self.interval_seconds)

    def start(self):
        if self._task is None or self._task.done():
            self._task = asyncio.create_task(self._run_loop())
            self.is_running = True

    def pause(self):
        self.is_running = False
        print("[Simulation Pipeline] Paused.")

    def resume(self):
        self.is_running = True
        print("[Simulation Pipeline] Resumed.")

    def stop(self):
        self.is_running = False
        if self._task and not self._task.done():
            self._task.cancel()
