import os
import requests
import json
from typing import Dict, Any, List, Optional

class GenAIEngine:
    """
    GenAI-Enabled Telecommunications NOC Assistant Engine.
    Processes network telemetry, rolling history, ML predictions, Isolation Forest anomalies,
    and active incidents.
    Supports OpenAI, Gemini, and local Ollama integrations, with a robust deterministic
    rule-based fallback NOC expert system.
    Returns structured JSON with clear distinction between confirmed empirical evidence
    and potential root causes.
    """
    def __init__(self):
        self.openai_key = os.getenv("OPENAI_API_KEY", "").strip()
        self.gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
        self.local_llm_url = os.getenv("LOCAL_LLM_URL", "http://localhost:11434/v1").strip()
        self.active_provider = self._detect_provider()

    def _detect_provider(self) -> str:
        if self.openai_key:
            return "OpenAI API"
        if self.gemini_key:
            return "Google Gemini API"
        try:
            r = requests.get(f"{self.local_llm_url.replace('/v1', '')}/api/tags", timeout=0.8)
            if r.status_code == 200:
                return "Local Ollama LLM"
        except Exception:
            pass
        return "Rule-Based Fallback (Deterministic NOC Expert System)"

    def explain(
        self,
        measurement: dict,
        prediction_result: dict,
        recent_history: Optional[List[dict]] = None,
        anomaly_result: Optional[dict] = None,
        active_incidents: Optional[List[dict]] = None,
        trend_analysis: Optional[dict] = None
    ) -> dict:
        """
        Generates structured GenAI diagnostics incorporating:
        1. Tower ID and location information
        2. Current network measurements
        3. Recent telemetry history & drift
        4. ML predicted condition and model confidence score
        5. Isolation Forest anomaly result
        6. Active incident history

        Returns structured JSON with condition analysis, supporting evidence,
        possible root causes (distinguishing confirmed vs hypothesis),
        prioritized recommendations, technician checklist, and uncertainty/limitations.
        """
        # 1. Extract and sanitize all contextual inputs
        tower_id = measurement.get("tower_id", measurement.get("id", "Unknown-Tower"))
        locality = measurement.get("locality", "Rural Locality")
        district = measurement.get("district") or "Rural District"
        state = measurement.get("state") or "Bihar"
        circle = measurement.get("circle") or "Bihar/Jharkhand"
        technology = measurement.get("technology") or measurement.get("network_type") or "LTE"
        lat = measurement.get("latitude") if measurement.get("latitude") is not None else measurement.get("lat")
        lng = measurement.get("longitude") if measurement.get("longitude") is not None else measurement.get("lng")

        sig_val = measurement.get("signal_strength")
        sig = float(sig_val if sig_val is not None else -85.0)

        lat_val = measurement.get("latency")
        lat_ms = float(lat_val if lat_val is not None else 45.0)

        thr_val = measurement.get("throughput") if measurement.get("throughput") is not None else measurement.get("data_throughput")
        thr = float(thr_val if thr_val is not None else 20.0)

        pkt_val = measurement.get("packet_loss")
        pkt = float(pkt_val if pkt_val is not None else 0.5)

        usr_val = measurement.get("users_connected")
        users = int(usr_val if usr_val is not None else 120)

        cong_val = measurement.get("congestion")
        congestion = float(cong_val if cong_val is not None else 25.0)

        weather = str(measurement.get("weather") or "Clear")
        is_sim = bool(measurement.get("is_simulated", True))

        # Prediction inputs
        condition = prediction_result.get("predicted_condition", "Normal")
        confidence = prediction_result.get("confidence_score")
        conf_display = prediction_result.get("confidence_display")
        if not conf_display:
            conf_display = f"{confidence * 100:.1f}%" if confidence is not None else "N/A (Rule Fallback)"
        model_used = prediction_result.get("model_used", "Random Forest Classifier")

        # Isolation forest inputs
        if anomaly_result is None:
            anomaly_result = prediction_result.get("anomaly_detection", {})
        is_anomaly = bool(anomaly_result.get("is_anomaly", False))
        anomaly_score = anomaly_result.get("anomaly_score")
        anomaly_detector = anomaly_result.get("detector_used", "IsolationForest")

        # Telemetry history & trends inputs
        history_summary = "No recent history buffer provided."
        if trend_analysis:
            history_summary = (
                f"Trend Status: {trend_analysis.get('overall_trend_status', 'Stable')} | "
                f"Drift Risk Index: {trend_analysis.get('drift_risk_score', 10)}/100 | "
                f"Persistent Degradation: {trend_analysis.get('is_persistent_degradation', False)}"
            )
        elif recent_history and len(recent_history) > 1:
            first = recent_history[0]
            last = recent_history[-1]
            dsig = round(last.get("signal_strength", sig) - first.get("signal_strength", sig), 1)
            dlat = round(last.get("latency", lat_ms) - first.get("latency", lat_ms), 1)
            history_summary = f"Rolling {len(recent_history)} points: ΔSignal={dsig} dBm, ΔLatency={dlat} ms"

        # Active incident inputs
        active_inc_summary = "No previous active unresolved alerts for this tower."
        if active_incidents and len(active_incidents) > 0:
            first_inc = active_incidents[0]
            active_inc_summary = (
                f"{len(active_incidents)} active incident(s). "
                f"Highest Severity: {first_inc.get('severity', 'LOW')}, "
                f"Occurrences: {first_inc.get('occurrence_count', 1)}, "
                f"First Detected: {first_inc.get('first_detected', 'N/A')}"
            )

        context_data = {
            "node_identification": {
                "tower_id": tower_id,
                "locality": locality,
                "district": district,
                "state": state,
                "circle": circle,
                "technology": technology,
                "coordinates": {"latitude": lat, "longitude": lng}
            },
            "current_measurements": {
                "signal_strength_dbm": sig,
                "latency_ms": lat_ms,
                "throughput_mbps": thr,
                "packet_loss_pct": pkt,
                "connected_users": users,
                "congestion_pct": congestion,
                "weather": weather,
                "is_simulated": is_sim
            },
            "recent_telemetry_history": history_summary,
            "ml_prediction": {
                "predicted_condition": condition,
                "confidence_score": confidence,
                "confidence_display": conf_display,
                "model_used": model_used
            },
            "isolation_forest_anomaly": {
                "is_anomaly": is_anomaly,
                "anomaly_score": anomaly_score,
                "detector": anomaly_detector
            },
            "active_incidents_history": active_inc_summary
        }

        # 2. Try configured LLM APIs
        structured_data = None
        provider_used = self.active_provider

        if self.openai_key and "OpenAI" in self.active_provider:
            structured_data = self._call_openai(context_data)
            if structured_data:
                provider_used = "OpenAI API (gpt-4o-mini)"

        if structured_data is None and self.gemini_key and ("Gemini" in self.active_provider or self.gemini_key):
            structured_data = self._call_gemini(context_data)
            if structured_data:
                provider_used = "Google Gemini API (gemini-1.5-flash)"

        if structured_data is None and "Ollama" in self.active_provider:
            structured_data = self._call_ollama(context_data)
            if structured_data:
                provider_used = "Local Ollama LLM"

        # 3. Deterministic Rule-Based Fallback Engine
        if structured_data is None:
            provider_used = "Rule-Based Fallback (Deterministic NOC Expert System)"
            structured_data = self._generate_rule_based_diagnosis(context_data)

        # 4. Format human-readable text presentation for dashboard
        human_explanation = self._format_human_readable_explanation(structured_data, provider_used)
        short_rec = self._format_short_recommendation(structured_data, condition, locality, technology, tower_id)

        return {
            "provider": provider_used,
            "is_fallback": bool("Fallback" in provider_used),
            "current_condition_analysis": structured_data.get("current_condition_analysis", ""),
            "supporting_telemetry_evidence": structured_data.get("supporting_telemetry_evidence", []),
            "possible_root_causes": structured_data.get("possible_root_causes", []),
            "prioritized_maintenance_recommendations": structured_data.get("prioritized_maintenance_recommendations", []),
            "technician_inspection_checklist": structured_data.get("technician_inspection_checklist", []),
            "uncertainty_and_limitations": structured_data.get("uncertainty_and_limitations", {}),
            "structured_diagnosis": structured_data,
            # Backward-compatible fields
            "explanation": human_explanation,
            "causes": [
                f"[{c.get('category', 'Hypothesis')}] {c.get('subsystem', '')}: {c.get('cause', '')}"
                for c in structured_data.get("possible_root_causes", [])
            ],
            "maintenance_checks": structured_data.get("technician_inspection_checklist", []),
            "short_recommendation": short_rec
        }

    def _call_openai(self, context: dict) -> Optional[dict]:
        try:
            import openai
            client = openai.OpenAI(api_key=self.openai_key)
            prompt = self._build_llm_prompt(context)
            resp = client.chat.completions.create(
                model="gpt-4o-mini",
                response_format={"type": "json_object"},
                messages=[
                    {"role": "system", "content": "You are a senior Telecommunications Network Operations Center (NOC) and RF Field Engineering Expert. Return strictly valid JSON."},
                    {"role": "user", "content": prompt}
                ],
                max_tokens=650,
                temperature=0.2
            )
            raw = resp.choices[0].message.content.strip()
            return json.loads(raw)
        except Exception as e:
            print(f"[GenAIEngine] OpenAI call failed: {e}")
            return None

    def _call_gemini(self, context: dict) -> Optional[dict]:
        try:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={self.gemini_key}"
            prompt = self._build_llm_prompt(context)
            payload = {
                "contents": [{"parts": [{"text": f"You are a Telecommunications NOC Expert. Return strict JSON without markdown formatting.\n\n{prompt}"}]}],
                "generationConfig": {"temperature": 0.2, "responseMimeType": "application/json"}
            }
            r = requests.post(url, json=payload, timeout=5)
            if r.status_code == 200:
                data = r.json()
                text = data["candidates"][0]["content"]["parts"][0]["text"].strip()
                return json.loads(text)
        except Exception as e:
            print(f"[GenAIEngine] Gemini call failed: {e}")
        return None

    def _call_ollama(self, context: dict) -> Optional[dict]:
        try:
            url = f"{self.local_llm_url.replace('/v1', '')}/api/generate"
            prompt = self._build_llm_prompt(context)
            payload = {
                "model": "llama3",
                "prompt": f"You are a Telecommunications NOC Expert. Output strictly valid JSON matching the requested schema.\n\n{prompt}",
                "format": "json",
                "stream": False
            }
            r = requests.post(url, json=payload, timeout=5)
            if r.status_code == 200:
                return json.loads(r.json().get("response", "{}"))
        except Exception as e:
            print(f"[GenAIEngine] Ollama call failed: {e}")
        return None

    def _build_llm_prompt(self, context: dict) -> str:
        return f"""
Analyze this rural telecommunications tower site telemetry and prediction data:

{json.dumps(context, indent=2)}

You must return a single JSON object with EXACTLY the following structure:
{{
  "current_condition_analysis": "Comprehensive technical summary of node operating status, evaluated condition, and stability.",
  "supporting_telemetry_evidence": [
    "Specific measurement citation comparing observed value against 3GPP SLA threshold.",
    "Second metric evidence citation."
  ],
  "possible_root_causes": [
    {{
      "category": "Confirmed Metric Degradation (Empirically Observed)" OR "Potential Root Cause / Hypothesis (Requires Field Verification)",
      "subsystem": "RF Transmission / Feeder / Microwave Backhaul / Sector Congestion / BBU Optical SFP",
      "cause": "Detailed technical explanation.",
      "verification_required": "Concrete test or instrument measurement required to verify."
    }}
  ],
  "prioritized_maintenance_recommendations": [
    {{
      "priority": "P1 - Critical" OR "P2 - Urgent" OR "P3 - Preventive" OR "Routine",
      "subsystem": "Target subsystem",
      "recommendation": "Operational maintenance directive",
      "sla_window": "SLA dispatch time (e.g., Immediate 4h, 24-48h, Routine monthly)"
    }}
  ],
  "technician_inspection_checklist": [
    "1. Concrete step-by-step physical check",
    "2. Concrete step-by-step electronic or radio check"
  ],
  "uncertainty_and_limitations": {{
    "data_limitations": "Description of data constraints (simulated telemetry feed without physical trap alarms).",
    "distinction_note": "Observed degradation is empirical; specific physical hardware failures are probabilistic hypotheses requiring field test set verification.",
    "model_confidence_note": "ML confidence reflects pattern classifier posterior probability, not physical time-to-failure."
  }}
}}

STRICT RULES:
- Clearly distinguish confirmed telemetry anomalies from unverified physical fault hypotheses.
- Do NOT fabricate telemetry measurements or invent fake confidence numbers.
- Return ONLY valid JSON.
"""

    def _generate_rule_based_diagnosis(self, context: dict) -> dict:
        """
        Deterministic NOC Expert Rule Engine generating the complete structured JSON schema.
        Adheres to 3GPP and ITU-T standards for rural cellular connectivity.
        """
        meas = context["current_measurements"]
        node = context["node_identification"]
        ml = context["ml_prediction"]
        anomaly = context["isolation_forest_anomaly"]
        incidents = context["active_incidents_history"]

        sig = meas["signal_strength_dbm"]
        lat = meas["latency_ms"]
        thr = meas["throughput_mbps"]
        pkt = meas["packet_loss_pct"]
        users = meas["connected_users"]
        weather = meas["weather"]
        condition = ml["predicted_condition"]
        conf_str = ml["confidence_display"]

        # 1. Condition Analysis
        if condition == "Critical":
            condition_analysis = (
                f"CRITICAL SLA BREACH: Node {node['tower_id']} ({node['locality']}, {node['district']}) "
                f"operating in {node['technology']} mode is experiencing severe service-impacting degradation. "
                f"Trained Random Forest classifier indicates critical status with {conf_str} model confidence. "
                f"Immediate field technician dispatch is required to prevent sustained rural subscriber isolation."
            )
        elif condition == "Low":
            condition_analysis = (
                f"DEGRADED / WARNING STATUS: Node {node['tower_id']} ({node['locality']}) exhibits operational "
                f"stress with elevated latency and link attenuation ({conf_str} confidence). "
                f"Performance remains above failure thresholds but threatens quality-of-service SLA boundaries."
            )
        else:
            condition_analysis = (
                f"NOMINAL OPERATION: Node {node['tower_id']} ({node['locality']}, {node['state']}) is operating "
                f"within healthy 3GPP baselines ({conf_str} confidence). Core telemetry parameters indicate stable RF "
                f"channel propagation and normal backhaul transport."
            )

        # 2. Supporting Telemetry Evidence
        evidence = []
        if sig <= -95.0:
            evidence.append(f"Severe RF Path Loss: Observed signal strength ({sig:.1f} dBm) is well below the -90 dBm standard cell edge boundary.")
        elif sig <= -88.0:
            evidence.append(f"Marginal RF Signal: Observed signal strength ({sig:.1f} dBm) indicates coverage fringe attenuation.")
        else:
            evidence.append(f"RF Propagation Baseline: Signal strength ({sig:.1f} dBm) is within acceptable coverage limits (>-85 dBm).")

        if lat >= 120.0:
            evidence.append(f"Excessive Round-Trip Latency: Recorded latency ({lat:.1f} ms) exceeds the telecom 80 ms round-trip SLA threshold.")
        elif lat >= 70.0:
            evidence.append(f"Elevated Transmission Delay: Recorded latency ({lat:.1f} ms) reflects moderate queuing delay.")
        else:
            evidence.append(f"Transport Latency Nominal: Latency ({lat:.1f} ms) confirms responsive transport hop (<50 ms).")

        if thr <= 2.0:
            evidence.append(f"Severe Throughput Collapse: Data throughput ({thr:.2f} Mbps) indicates carrier channel choke or physical link impairment.")
        elif thr <= 10.0:
            evidence.append(f"Constrained Sector Capacity: Data throughput ({thr:.2f} Mbps) indicates resource block congestion.")
        else:
            evidence.append(f"Data Throughput Healthy: Downlink throughput ({thr:.2f} Mbps) supports active user demand.")

        if pkt >= 3.0:
            evidence.append(f"Critical Packet Drop Rate: Packet loss ({pkt:.1f}%) exceeds carrier-grade 1.0% tolerance, confirming packet discards.")
        elif pkt >= 1.2:
            evidence.append(f"Elevated Frame Drops: Packet loss ({pkt:.1f}%) indicates intermittent buffer overflow.")

        if anomaly.get("is_anomaly"):
            evidence.append(f"Multidimensional Statistical Outlier: Isolation Forest flagged multidimensional anomaly (score: {anomaly.get('anomaly_score', 0):.4f}).")

        # 3. Possible Root Causes (Distinguishing Confirmed Degradation vs Potential Hypotheses)
        causes = []
        if sig <= -95.0:
            causes.append({
                "category": "Confirmed Metric Degradation (Empirically Observed)",
                "subsystem": "RF Transmission / Feeder",
                "cause": f"Observed RF receive signal of {sig:.1f} dBm confirms physical down-fade or severe path attenuation.",
                "verification_required": "Empirical telemetry confirmed via BTS radio measurement."
            })
            causes.append({
                "category": "Potential Root Cause / Hypothesis (Requires Field Verification)",
                "subsystem": "Antenna & Mast Hardware",
                "cause": "Mechanical tilt slippage due to high rural wind load, or coaxial jumper cable moisture ingress at connector junction.",
                "verification_required": "Tower climb inspection with site master VSWR sweep and mechanical inclinometer check."
            })

        if lat >= 100.0 or pkt >= 2.5:
            causes.append({
                "category": "Confirmed Metric Degradation (Empirically Observed)",
                "subsystem": "Microwave Backhaul Transport",
                "cause": f"Elevated round-trip delay of {lat:.1f} ms and {pkt:.1f}% packet drop rate confirm backhaul transport congestion or frame discards.",
                "verification_required": "Empirical transport measurement verified across network hop."
            })
            causes.append({
                "category": "Potential Root Cause / Hypothesis (Requires Field Verification)",
                "subsystem": "Microwave / Optical Interface",
                "cause": "Microwave link misalignment causing modulation downshift, or optical fiber SFP transceiver degradation with incremental CRC errors.",
                "verification_required": "Review microwave radio Receive Signal Level (RSL) logs and inspect SFP transceiver DDM Rx optical power."
            })

        if thr <= 5.0 and users >= 200:
            causes.append({
                "category": "Potential Root Cause / Hypothesis (Requires Field Verification)",
                "subsystem": "Sector Air-Interface Capacity",
                "cause": f"High subscriber concurrency ({users} devices) exhausting Physical Resource Blocks (PRBs) on {node['technology']} sector carrier.",
                "verification_required": "Review Baseband Unit (BBU) PRB utilization counters and scheduling grants in OSS."
            })

        if weather in ['Rain', 'Storm']:
            causes.append({
                "category": "Potential Root Cause / Hypothesis (Requires Field Verification)",
                "subsystem": "Atmospheric Propagation",
                "cause": f"Severe precipitation ({weather}) inducing localized rain fade on 15-23 GHz microwave link and atmospheric scattering.",
                "verification_required": "Correlate telemetry attenuation curve against Doppler weather radar logs."
            })

        if not causes:
            causes.append({
                "category": "Confirmed Metric Baseline",
                "subsystem": "Overall Base Station",
                "cause": "All primary radio and transport telemetry metrics reside within nominal 3GPP release baselines.",
                "verification_required": "Routine automated polling active."
            })

        # 4. Prioritized Maintenance Recommendations
        recs = []
        if condition == "Critical":
            recs.append({
                "priority": "P1 - Critical Emergency",
                "subsystem": "Physical RF & Backhaul",
                "recommendation": "Dispatch Tier-2 field emergency crew for on-site hardware inspection and microwave link verification.",
                "sla_window": "Immediate dispatch within 4 hours"
            })
            recs.append({
                "priority": "P2 - Urgent Engineering",
                "subsystem": "Transport NOC",
                "recommendation": "Perform remote microwave radio loopback and reroute secondary backhaul carrier if protected ring exists.",
                "sla_window": "Within 2 hours"
            })
        elif condition == "Low":
            recs.append({
                "priority": "P2 - Preventative Intervention",
                "subsystem": "Antenna & Radio Alignment",
                "recommendation": "Schedule tower mast climb to inspect antenna mechanical tilt, connector weatherproofing, and cable sweep.",
                "sla_window": "Within 24 to 48 hours"
            })
        else:
            recs.append({
                "priority": "Routine Monitoring",
                "subsystem": "Site Support & Backup Power",
                "recommendation": "Maintain standard 5-second telemetry polling. Verify monthly diesel generator and solar battery cycle.",
                "sla_window": "Next scheduled monthly maintenance audit"
            })

        # 5. Technician Inspection Checklist
        checklist = []
        if condition == "Critical" or sig < -90.0:
            checklist.append("Inspect mechanical azimuth orientation and downtilt brackets for slippage on antenna mast.")
            checklist.append("Conduct RF coaxial jumper cable sweep with Anritsu/Bird SiteMaster to detect VSWR > 1.3 or water ingress.")
        if condition == "Critical" or lat > 90.0:
            checklist.append("Verify microwave dish alignment, radome cleanliness, and radio frequency RSL margins against link budget.")
            checklist.append("Inspect Baseband Unit (BBU) optical fiber patch cables and clean SFP transceiver ferrule faces.")
            checklist.append("Execute Bit Error Rate (BER) Ethernet loopback test from tower cabinet to regional gateway switch.")
        checklist.append("Check site backup battery voltage (nominal 48V DC float) and verify inverter operational status.")
        checklist.append("Inspect tower earthing/grounding busbar and surge protection devices (SPDs) for lightning discharge marks.")

        # 6. Uncertainty and Limitations
        uncertainty = {
            "data_limitations": "Analysis based on calibrated 5-second simulated telemetry pipeline. Physical dry-contact alarm traps, optical power DDM metrics, and BER counters require live on-site test set verification.",
            "distinction_note": "Observed metric degradation is empirical fact; cited physical component defects (e.g. coaxial moisture, dish misalignment) are engineering hypotheses requiring physical confirmation.",
            "model_confidence_note": f"Model confidence ({conf_str}) reflects Random Forest classification certainty on the 5-metric feature vector; it does not constitute a deterministic hardware end-of-life forecasting model."
        }

        return {
            "current_condition_analysis": condition_analysis,
            "supporting_telemetry_evidence": evidence,
            "possible_root_causes": causes,
            "prioritized_maintenance_recommendations": recs,
            "technician_inspection_checklist": checklist,
            "uncertainty_and_limitations": uncertainty
        }

    def _format_human_readable_explanation(self, structured: dict, provider: str) -> str:
        """Formats the structured diagnosis into clean markdown text for the dashboard view."""
        causes_formatted = []
        for c in structured.get("possible_root_causes", []):
            cat = c.get("category", "Hypothesis")
            sub = c.get("subsystem", "Subsystem")
            desc = c.get("cause", "")
            verif = c.get("verification_required", "")
            causes_formatted.append(f"  • [{cat}] {sub}: {desc}\n    ↳ Verification Required: {verif}")

        causes_text = "\n".join(causes_formatted)

        recs_formatted = []
        for r in structured.get("prioritized_maintenance_recommendations", []):
            prio = r.get("priority", "Routine")
            sub = r.get("subsystem", "General")
            rec = r.get("recommendation", "")
            sla = r.get("sla_window", "Standard")
            recs_formatted.append(f"  • [{prio}] {sub}: {rec} (SLA: {sla})")

        recs_text = "\n".join(recs_formatted)

        checks_text = "\n".join([f"  {idx+1}. {m}" for idx, m in enumerate(structured.get("technician_inspection_checklist", []))])
        evidence_text = "\n".join([f"  • {e}" for e in structured.get("supporting_telemetry_evidence", [])])
        uncertainty = structured.get("uncertainty_and_limitations", {})

        return (
            f"--- GenAI Telemetry Diagnosis ({provider}) ---\n\n"
            f"1. Current Condition Analysis:\n{structured.get('current_condition_analysis', '')}\n\n"
            f"2. Supporting Telemetry Evidence:\n{evidence_text}\n\n"
            f"3. Possible Root Causes (Confirmed vs Hypotheses):\n{causes_text}\n\n"
            f"4. Prioritized Maintenance Recommendations:\n{recs_text}\n\n"
            f"5. Technician Inspection Checklist:\n{checks_text}\n\n"
            f"6. Uncertainty & Limitations:\n"
            f"  • Data Limitations: {uncertainty.get('data_limitations', '')}\n"
            f"  • Fault Distinction: {uncertainty.get('distinction_note', '')}\n"
            f"  • Model Scope: {uncertainty.get('model_confidence_note', '')}\n"
            f"(Note: Evaluation derived from simulated dataset measurements for monitoring validation; not an actual live network outage.)"
        )

    def _format_short_recommendation(self, structured: dict, condition: str, locality: str, tech: str, tower_id: str) -> str:
        if condition == "Critical":
            return f"🚨 [CRITICAL ACTION] {locality} ({tower_id}): Dispatched Tier-2 Field Crew for immediate on-site hardware inspection."
        elif condition == "Low":
            return f"⚠️ [PREVENTATIVE AUDIT] {locality} ({tower_id}): Schedule preventative RF & link verification within 48 hours."
        return f"✅ [NORMAL STATUS] {locality} ({tower_id}): Operating within healthy 3GPP baselines. Routine monitoring active."
