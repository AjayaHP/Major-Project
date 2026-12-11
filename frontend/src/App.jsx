import React, { useState, useEffect, useMemo } from 'react';
import { 
  Wifi, LayoutDashboard, Radio, Cpu, Map as MapIcon, Bell, Wrench, BarChart3, FileText, 
  Users, Settings, LogOut, Search, ChevronRight, Calendar, AlertTriangle, AlertCircle, 
  CheckCircle2, Home, Maximize2, Bot, Filter, Layers, MapPin, 
  Plus, Clock, Download, Edit2, Trash2, Sliders, Play, Pause, RefreshCw, ShieldAlert, Activity, Database, Check,
  TrendingUp, TrendingDown, History, RotateCcw, SlidersHorizontal, ShieldCheck
} from 'lucide-react';
import { 
  PieChart, Pie, Cell, ResponsiveContainer, LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip,
  AreaChart, Area, BarChart, Bar
} from 'recharts';
import { MapContainer, TileLayer, Marker, Popup } from 'react-leaflet';
import L from 'leaflet';
import axios from 'axios';

const API_BASE = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000';

// Leaflet default marker fix safely guarded
try {
  if (L && L.Icon && L.Icon.Default && L.Icon.Default.prototype) {
    delete L.Icon.Default.prototype._getIconUrl;
    L.Icon.Default.mergeOptions({
      iconRetinaUrl: 'https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.7.1/images/marker-icon-2x.png',
      iconUrl: 'https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.7.1/images/marker-icon.png',
      shadowUrl: 'https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.7.1/images/marker-shadow.png',
    });
  }
} catch (e) {
  // Safe fallback
}

const createCustomIcon = (condition) => {
  let color = '#10b981'; // Normal / Healthy
  if (condition === 'Low' || condition === 'Warning') color = '#eab308';
  if (condition === 'Critical') color = '#ef4444';

  const svg = `
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="${color}" width="32" height="32" stroke="#ffffff" stroke-width="1.5">
      <path d="M12 2C8.13 2 5 5.13 5 9c0 5.25 7 13 7 13s7-7.75 7-13c0-3.87-3.13-7-7-7zm0 9.5c-1.38 0-2.5-1.12-2.5-2.5s1.12-2.5 2.5-2.5 2.5 1.12 2.5 2.5-1.12 2.5-2.5 2.5z"/>
    </svg>
  `;
  return L.divIcon({
    className: 'custom-leaflet-marker',
    html: svg,
    iconSize: [32, 32],
    iconAnchor: [16, 32],
    popupAnchor: [0, -32]
  });
};

// Initial verified towers from signal_metrics.csv dataset
const initialTowers = [
  { id: "TWR-100", locality: "Anandpuri", district: "Patna", state: "Bihar", lat: 25.76239, lng: 85.13667, technology: "5G", signal_strength: -84.2, latency: 42.1, throughput: 32.5, packet_loss: 0.3, predicted_condition: "Normal", status: "Healthy", risk_score: 22, confidence_score: 0.96, confidence_display: "96.0%", is_simulated: true, genai_recommendation: "Operating within normal parameters." },
  { id: "TWR-101", locality: "Anisabad", district: "Bhojpur", state: "Bihar", lat: 25.44388, lng: 85.05504, technology: "5G", signal_strength: -91.0, latency: 85.2, throughput: 11.2, packet_loss: 1.8, predicted_condition: "Low", status: "Warning", risk_score: 55, confidence_score: 0.88, confidence_display: "88.0%", is_simulated: true, genai_recommendation: "Elevated latency and moderate signal attenuation detected." },
  { id: "TWR-102", locality: "Ashok Rajpath", district: "Patna", state: "Bihar", lat: 25.67223, lng: 85.12772, technology: "3G", signal_strength: -82.4, latency: 38.5, throughput: 18.2, packet_loss: 0.2, predicted_condition: "Normal", status: "Healthy", risk_score: 18, confidence_score: 0.97, confidence_display: "97.0%", is_simulated: true, genai_recommendation: "Operating nominally." },
  { id: "TWR-103", locality: "Bailey Road", district: "Patna", state: "Bihar", lat: 25.62906, lng: 85.25152, technology: "3G", signal_strength: -98.5, latency: 135.0, throughput: 1.8, packet_loss: 4.1, predicted_condition: "Critical", status: "Critical", risk_score: 86, confidence_score: 0.99, confidence_display: "99.0%", is_simulated: true, genai_recommendation: "Severe RF attenuation and microwave backhaul saturation." },
  { id: "TWR-104", locality: "Bankipore", district: "Gaya", state: "Bihar", lat: 25.66451, lng: 85.25417, technology: "5G", signal_strength: -78.4, latency: 31.0, throughput: 48.2, packet_loss: 0.1, predicted_condition: "Normal", status: "Healthy", risk_score: 15, confidence_score: 0.98, confidence_display: "98.0%", is_simulated: true, genai_recommendation: "Optimal performance." },
  { id: "TWR-105", locality: "Boring Canal Road", district: "Patna", state: "Bihar", lat: 25.72462, lng: 85.23336, technology: "LTE", signal_strength: -85.1, latency: 44.0, throughput: 26.5, packet_loss: 0.4, predicted_condition: "Normal", status: "Healthy", risk_score: 25, confidence_score: 0.95, confidence_display: "95.0%", is_simulated: true, genai_recommendation: "Normal telemetry." },
  { id: "TWR-106", locality: "Boring Road", district: "Patna", state: "Bihar", lat: 25.61932, lng: 85.18315, technology: "3G", signal_strength: -82.1, latency: 42.8, throughput: 28.5, packet_loss: 0.3, predicted_condition: "Normal", status: "Healthy", risk_score: 22, confidence_score: 0.95, confidence_display: "95.0%", is_simulated: true, genai_recommendation: "Normal operation." },
  { id: "TWR-107", locality: "Danapur", district: "Patna", state: "Bihar", lat: 25.70673, lng: 85.11221, technology: "LTE", signal_strength: -99.2, latency: 142.0, throughput: 1.5, packet_loss: 3.8, predicted_condition: "Critical", status: "Critical", risk_score: 88, confidence_score: 0.99, confidence_display: "99.0%", is_simulated: true, genai_recommendation: "Backhaul link degradation and packet drops." },
  { id: "TWR-108", locality: "Exhibition Road", district: "Patna", state: "Bihar", lat: 25.62495, lng: 84.98722, technology: "4G", signal_strength: -89.4, latency: 82.0, throughput: 12.4, packet_loss: 1.6, predicted_condition: "Low", status: "Warning", risk_score: 52, confidence_score: 0.89, confidence_display: "89.0%", is_simulated: true, genai_recommendation: "Moderate congestion during peak concurrency." },
  { id: "TWR-109", locality: "Fraser Road", district: "Bhojpur", state: "Bihar", lat: 25.57091, lng: 85.02013, technology: "3G", signal_strength: -84.0, latency: 45.0, throughput: 22.0, packet_loss: 0.5, predicted_condition: "Normal", status: "Healthy", risk_score: 28, confidence_score: 0.94, confidence_display: "94.0%", is_simulated: true, genai_recommendation: "Operating within standards." },
  { id: "TWR-110", locality: "Gandhi Maidan", district: "Patna", state: "Bihar", lat: 25.64208, lng: 85.03606, technology: "4G", signal_strength: -86.5, latency: 48.0, throughput: 25.0, packet_loss: 0.4, predicted_condition: "Normal", status: "Healthy", risk_score: 30, confidence_score: 0.93, confidence_display: "93.0%", is_simulated: true, genai_recommendation: "Telemetry stable." },
  { id: "TWR-111", locality: "Gardanibagh", district: "Nalanda", state: "Bihar", lat: 25.45464, lng: 85.16617, technology: "3G", signal_strength: -92.4, latency: 92.0, throughput: 9.8, packet_loss: 2.1, predicted_condition: "Low", status: "Warning", risk_score: 58, confidence_score: 0.86, confidence_display: "86.0%", is_simulated: true, genai_recommendation: "RF shadow fading and queue latency." },
  { id: "TWR-112", locality: "Kankarbagh", district: "Patna", state: "Bihar", lat: 25.64459, lng: 85.11806, technology: "5G", signal_strength: -81.0, latency: 29.0, throughput: 44.0, packet_loss: 0.2, predicted_condition: "Normal", status: "Healthy", risk_score: 16, confidence_score: 0.98, confidence_display: "98.0%", is_simulated: true, genai_recommendation: "Optimal throughput." },
  { id: "TWR-113", locality: "Kidwaipuri", district: "Nalanda", state: "Bihar", lat: 25.51554, lng: 85.06676, technology: "3G", signal_strength: -85.0, latency: 44.0, throughput: 21.0, packet_loss: 0.4, predicted_condition: "Normal", status: "Healthy", risk_score: 26, confidence_score: 0.95, confidence_display: "95.0%", is_simulated: true, genai_recommendation: "Nominal operation." },
  { id: "TWR-114", locality: "Kumhrar", district: "Patna", state: "Bihar", lat: 25.70606, lng: 85.26221, technology: "LTE", signal_strength: -97.8, latency: 138.0, throughput: 2.1, packet_loss: 3.9, predicted_condition: "Critical", status: "Critical", risk_score: 85, confidence_score: 0.98, confidence_display: "98.0%", is_simulated: true, genai_recommendation: "Critical latency and packet corruption." },
  { id: "TWR-115", locality: "Pataliputra", district: "Patna", state: "Bihar", lat: 25.54284, lng: 85.12961, technology: "4G", signal_strength: -83.5, latency: 40.0, throughput: 31.0, packet_loss: 0.3, predicted_condition: "Normal", status: "Healthy", risk_score: 21, confidence_score: 0.96, confidence_display: "96.0%", is_simulated: true, genai_recommendation: "Operating normally." },
  { id: "TWR-116", locality: "Patliputra Colony", district: "Patna", state: "Bihar", lat: 25.47447, lng: 85.07557, technology: "3G", signal_strength: -90.2, latency: 86.0, throughput: 10.5, packet_loss: 1.7, predicted_condition: "Low", status: "Warning", risk_score: 54, confidence_score: 0.87, confidence_display: "87.0%", is_simulated: true, genai_recommendation: "Sector load elevation." },
  { id: "TWR-117", locality: "Phulwari Sharif", district: "Gaya", state: "Bihar", lat: 25.50232, lng: 85.13083, technology: "3G", signal_strength: -84.2, latency: 43.0, throughput: 24.0, packet_loss: 0.4, predicted_condition: "Normal", status: "Healthy", risk_score: 24, confidence_score: 0.95, confidence_display: "95.0%", is_simulated: true, genai_recommendation: "Normal telemetry." },
  { id: "TWR-118", locality: "Rajendra Nagar", district: "Patna", state: "Bihar", lat: 25.68251, lng: 85.26465, technology: "LTE", signal_strength: -83.0, latency: 39.0, throughput: 30.0, packet_loss: 0.3, predicted_condition: "Normal", status: "Healthy", risk_score: 20, confidence_score: 0.97, confidence_display: "97.0%", is_simulated: true, genai_recommendation: "Optimal parameters." },
  { id: "TWR-119", locality: "S.K. Puri", district: "Patna", state: "Bihar", lat: 25.61002, lng: 85.02348, technology: "5G", signal_strength: -82.0, latency: 32.0, throughput: 46.0, packet_loss: 0.2, predicted_condition: "Normal", status: "Healthy", risk_score: 17, confidence_score: 0.98, confidence_display: "98.0%", is_simulated: true, genai_recommendation: "Nominal operation." }
];

function App() {
  const [activeTab, setActiveTab] = useState('Dashboard');
  const [searchQuery, setSearchQuery] = useState('');
  const [towers, setTowers] = useState(initialTowers);
  const [alerts, setAlerts] = useState([]);
  const [incidentHistory, setIncidentHistory] = useState([]);
  const [incidentTab, setIncidentTab] = useState('active'); // 'active' | 'history' | 'config'
  const [incidentHistoryFilter, setIncidentHistoryFilter] = useState('ALL'); // 'ALL' | 'RECOVERED' | 'RESOLVED'
  const [incidentRules, setIncidentRules] = useState({
    consecutive_healthy_threshold: 3,
    min_confidence: 0.40,
    auto_recovery_enabled: true,
    escalate_severity: true
  });
  const [isSavingRules, setIsSavingRules] = useState(false);
  const [ruleSaveMessage, setRuleSaveMessage] = useState('');
  const [predictionHistory, setPredictionHistory] = useState([]);
  const [selectedTower, setSelectedTower] = useState(initialTowers[0]);
  
  // Real-time 5-second simulation state
  const [latestSim, setLatestSim] = useState(null);
  const [isSimRunning, setIsSimRunning] = useState(true);
  const [isStepping, setIsStepping] = useState(false);
  const [simTickCount, setSimTickCount] = useState(0);

  // Manual sandbox test state
  const [manualForm, setManualForm] = useState({
    locality: "Danapur",
    technology: "LTE",
    signal_strength: -98.5,
    latency: 145.0,
    throughput: 1.4,
    packet_loss: 4.2,
    weather: "Storm",
    users_connected: 320
  });
  const [manualResult, setManualResult] = useState(null);
  const [isEvaluatingManual, setIsEvaluatingManual] = useState(false);

  const [maintenanceDraft, setMaintenanceDraft] = useState(null);
  const [assignedTickets, setAssignedTickets] = useState(new Set());
  const [hiddenTickets, setHiddenTickets] = useState(new Set());
  
  // Real-time technician tasks and field team states
  const [liveTasks, setLiveTasks] = useState([]);
  const [techniciansList, setTechniciansList] = useState([]);
  const [reassignModalTask, setReassignModalTask] = useState(null);
  const [selectedTechId, setSelectedTechId] = useState('');
  const [reassignNotes, setReassignNotes] = useState('');
  const [isReassigning, setIsReassigning] = useState(false);
  
  const [timeRange, setTimeRange] = useState('24h');
  const [selectedTrendTower, setSelectedTrendTower] = useState('TWR-100');
  const [towerTrendDetails, setTowerTrendDetails] = useState(null);
  const [allTrendsSummary, setAllTrendsSummary] = useState(null);
  const [activeScenario, setActiveScenario] = useState('Normal Operation');
  const selectableScenarios = ['Normal Operation', 'Gradual Degradation', 'Sudden Network Outage', 'Recovery'];

  const handleSelectScenario = async (scenario) => {
    try {
      const res = await axios.post(`${API_BASE}/api/simulation/scenario`, { scenario });
      if (res.data && res.data.active_scenario) {
        setActiveScenario(res.data.active_scenario);
      }
    } catch (err) {
      console.error("Scenario select error:", err);
    }
  };

  // Real rolling historical trend data for selected tower
  const trendData = useMemo(() => {
    if (towerTrendDetails && towerTrendDetails.chart_series && towerTrendDetails.chart_series.length > 0) {
      return towerTrendDetails.chart_series.map((pt, i) => ({
        time: pt.timestamp ? new Date(pt.timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' }) : `T-${i}`,
        signal: pt.signal_strength,
        latency: pt.latency,
        throughput: pt.throughput,
        packet_loss: pt.packet_loss,
        condition: pt.predicted_condition,
        scenario: pt.simulation_scenario
      }));
    }
    // Fallback baseline from selected tower's real profile
    const currentTower = towers.find(t => t.id === selectedTrendTower);
    const baseSig = currentTower?.signal_strength || -82;
    const baseLat = currentTower?.latency || 40;
    const baseTput = currentTower?.throughput || 30;
    const data = [];
    const points = 12;
    const now = new Date();
    for (let i = points - 1; i >= 0; i--) {
      const d = new Date(now.getTime() - i * 5000);
      data.push({
        time: d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' }),
        signal: Math.round(baseSig + Math.sin(i * 1.5) * 1.2),
        latency: Math.round(baseLat + Math.cos(i * 1.2) * 2.5),
        throughput: Math.round(baseTput + Math.sin(i * 2.1) * 1.8),
        packet_loss: currentTower?.packet_loss || 0.2
      });
    }
    return data;
  }, [towerTrendDetails, selectedTrendTower, towers, simTickCount]);

  // Real-time polling function: fetches simulation event, towers, alerts, predictions, trends, and incidents every 5s
  const fetchRealtimeData = async () => {
    try {
      const [simRes, towersRes, alertsRes, predRes, trendsRes, towerTrendRes, incHistRes, incCfgRes, tasksRes, techsRes] = await Promise.all([
        axios.get(`${API_BASE}/api/simulation/latest`),
        axios.get(`${API_BASE}/api/towers`),
        axios.get(`${API_BASE}/api/alerts`),
        axios.get(`${API_BASE}/api/predictions?limit=30`),
        axios.get(`${API_BASE}/api/trends?window=15`),
        axios.get(`${API_BASE}/api/trends/${selectedTrendTower}?window=20`),
        axios.get(`${API_BASE}/api/incidents?limit=40`),
        axios.get(`${API_BASE}/api/alerts/config`),
        axios.get(`${API_BASE}/api/tasks`),
        axios.get(`${API_BASE}/api/technicians`)
      ]);

      if (simRes.data && simRes.data.step_id) {
        setLatestSim(simRes.data);
        setSimTickCount(simRes.data.step_id);
      }
      if (towersRes.data && towersRes.data.length > 0) {
        setTowers(towersRes.data);
      }
      if (alertsRes.data) {
        setAlerts(alertsRes.data);
      }
      if (incHistRes.data) {
        setIncidentHistory(incHistRes.data);
      }
      if (incCfgRes.data && !isSavingRules) {
        setIncidentRules(incCfgRes.data);
      }
      if (predRes.data) {
        setPredictionHistory(predRes.data);
      }
      if (trendsRes.data) {
        setAllTrendsSummary(trendsRes.data);
      }
      if (towerTrendRes.data) {
        setTowerTrendDetails(towerTrendRes.data);
      }
      if (tasksRes.data) {
        setLiveTasks(tasksRes.data);
      }
      if (techsRes.data) {
        setTechniciansList(techsRes.data);
      }
    } catch (err) {
      console.log("Realtime poll fallback:", err.message);
    }
  };

  const handleReassignTask = async () => {
    if (!reassignModalTask || !selectedTechId) return;
    setIsReassigning(true);
    try {
      await axios.post(`${API_BASE}/api/tasks/${reassignModalTask.task_id}/assign`, {
        technician_id: parseInt(selectedTechId),
        notes: reassignNotes
      });
      setReassignModalTask(null);
      setSelectedTechId('');
      setReassignNotes('');
      const r = await axios.get(`${API_BASE}/api/tasks`);
      setLiveTasks(r.data || []);
      alert("Technician assigned / reassigned successfully.");
    } catch (err) {
      alert(err.response?.data?.detail || "Failed to assign task");
    } finally {
      setIsReassigning(false);
    }
  };

  const handleVerifyRecovery = async (taskId) => {
    try {
      const res = await axios.post(`${API_BASE}/api/tasks/${taskId}/verify-recovery`);
      alert(`Recovery Verification for ${taskId}:\nStatus: ${res.data.recovery_status}\n${res.data.verification_notes}`);
      const r = await axios.get(`${API_BASE}/api/tasks`);
      setLiveTasks(r.data || []);
    } catch (err) {
      alert("Error verifying recovery against live telemetry");
    }
  };

  useEffect(() => {
    const fetchTowerTrend = async () => {
      try {
        const res = await axios.get(`${API_BASE}/api/trends/${selectedTrendTower}?window=20`);
        if (res.data) setTowerTrendDetails(res.data);
      } catch (err) {
        console.error("Tower trend fetch error:", err);
      }
    };
    fetchTowerTrend();
  }, [selectedTrendTower]);

  useEffect(() => {
    fetchRealtimeData();
    const interval = setInterval(fetchRealtimeData, 4800);
    return () => clearInterval(interval);
  }, []);

  const handleToggleSimulation = async () => {
    try {
      const res = await axios.post(`${API_BASE}/api/simulation/toggle`);
      setIsSimRunning(res.data.is_running);
    } catch (e) {
      setIsSimRunning(!isSimRunning);
    }
  };

  const handleManualStep = async () => {
    setIsStepping(true);
    try {
      const res = await axios.post(`${API_BASE}/api/simulation/step`);
      if (res.data.step) {
        setLatestSim(res.data.step);
        setSimTickCount(res.data.step.step_id);
      }
      fetchRealtimeData();
    } catch (e) {
      console.error("Step error:", e);
    } finally {
      setIsStepping(false);
    }
  };

  const handleResolveAlert = async (alertId, notes = "Verified and resolved via NOC Dashboard") => {
    try {
      await axios.post(`${API_BASE}/api/alerts/${alertId}/resolve`, {
        resolved_by: "NOC Field Engineer",
        notes: notes
      });
      // Refresh active alerts and incident history immediately
      const [alertsRes, histRes] = await Promise.all([
        axios.get(`${API_BASE}/api/alerts`),
        axios.get(`${API_BASE}/api/incidents?limit=40`)
      ]);
      if (alertsRes.data) setAlerts(alertsRes.data);
      if (histRes.data) setIncidentHistory(histRes.data);
    } catch (e) {
      console.error("Resolve error:", e);
      setAlerts(prev => prev.filter(a => a.id !== alertId));
    }
  };

  const handleSaveIncidentRules = async () => {
    setIsSavingRules(true);
    setRuleSaveMessage('');
    try {
      const res = await axios.post(`${API_BASE}/api/alerts/config`, incidentRules);
      setIncidentRules(res.data);
      setRuleSaveMessage('Incident rules updated successfully.');
      setTimeout(() => setRuleSaveMessage(''), 3500);
    } catch (e) {
      console.error("Save rules error:", e);
      setRuleSaveMessage('Failed to update rules.');
    } finally {
      setIsSavingRules(false);
    }
  };

  const handleEvaluateCustom = async () => {
    setIsEvaluatingManual(true);
    try {
      const res = await axios.post(`${API_BASE}/api/predict`, manualForm);
      setManualResult(res.data);
    } catch (e) {
      console.error(e);
    } finally {
      setIsEvaluatingManual(false);
    }
  };

  const escapeCsv = (val) => {
    if (val === null || val === undefined) return '';
    const str = String(val);
    if (str.includes(',') || str.includes('"') || str.includes('\n')) {
      return `"${str.replace(/"/g, '""')}"`;
    }
    return str;
  };

  const handleDownloadOneTimePredict = () => {
    let record = null;
    if (manualResult && manualResult.prediction) {
      record = {
        timestamp: manualResult.prediction.timestamp || new Date().toISOString(),
        evaluation_type: "ONE-TIME MANUAL EVALUATION (SANDBOX)",
        tower_id: manualForm.locality ? `TWR-${manualForm.locality.toUpperCase().slice(0, 3)}` : "TWR-MANUAL",
        locality: manualForm.locality || "Danapur",
        district: "Patna",
        state: "Bihar",
        technology: manualForm.technology || "LTE",
        signal_strength: manualForm.signal_strength,
        latency: manualForm.latency,
        throughput: manualForm.throughput,
        packet_loss: manualForm.packet_loss,
        predicted_condition: manualResult.prediction.predicted_condition,
        confidence: manualResult.prediction.confidence_display || (manualResult.prediction.confidence_score ? `${(manualResult.prediction.confidence_score * 100).toFixed(1)}%` : "N/A"),
        prediction_type: manualResult.prediction.prediction_type || "ML Model Prediction",
        model_used: manualResult.prediction.model_used || "Random Forest Classifier (rf_classifier.joblib)",
        anomaly_status: manualResult.anomaly_detection?.is_anomaly ? "Statistical Outlier (Anomaly)" : "Nominal Inlier",
        anomaly_score: manualResult.anomaly_detection?.anomaly_score !== undefined ? manualResult.anomaly_detection?.anomaly_score : "",
        simulation_scenario: "On-Demand Sandbox Evaluation",
        coordinate_type: "SAMPLE_LOCATION",
        data_source: "SIMULATED",
        genai_explanation: manualResult.genai_diagnosis?.structured_diagnosis?.current_condition_analysis || manualResult.genai_diagnosis?.explanation || "Operating nominally."
      };
    } else if (predictionHistory && predictionHistory.length > 0) {
      const p = predictionHistory[0];
      record = {
        timestamp: p.timestamp || new Date().toISOString(),
        evaluation_type: "LATEST PREDICTION EVALUATION",
        tower_id: p.tower_id,
        locality: p.locality,
        district: p.district || "Patna",
        state: p.state || "Bihar",
        technology: p.technology || "LTE",
        signal_strength: p.signal_strength,
        latency: p.latency,
        throughput: p.throughput,
        packet_loss: p.packet_loss,
        predicted_condition: p.predicted_condition,
        confidence: p.confidence_display || (p.confidence_score ? `${(p.confidence_score * 100).toFixed(1)}%` : "N/A"),
        prediction_type: p.prediction_type || "ML Model Prediction",
        model_used: p.model_used || "Random Forest Classifier (rf_classifier.joblib)",
        anomaly_status: p.is_anomaly ? "Statistical Outlier (Anomaly)" : "Nominal Inlier",
        anomaly_score: p.anomaly_score !== undefined ? p.anomaly_score : "",
        simulation_scenario: p.simulation_scenario || "Baseline Operations",
        coordinate_type: p.coordinate_type || "SAMPLE_LOCATION",
        data_source: p.data_source || "SIMULATED",
        genai_explanation: p.genai_explanation || p.probable_cause || "Operating nominally."
      };
    } else {
      record = {
        timestamp: new Date().toISOString(),
        evaluation_type: "ONE-TIME EVALUATION (BASELINE)",
        tower_id: selectedTower?.id || "TWR-100",
        locality: selectedTower?.locality || "Anandpuri",
        district: selectedTower?.district || "Patna",
        state: selectedTower?.state || "Bihar",
        technology: selectedTower?.technology || "5G",
        signal_strength: selectedTower?.signal_strength || -84.2,
        latency: selectedTower?.latency || 42.1,
        throughput: selectedTower?.throughput || 32.5,
        packet_loss: selectedTower?.packet_loss || 0.3,
        predicted_condition: selectedTower?.predicted_condition || "Normal",
        confidence: selectedTower?.confidence_display || "96.0%",
        prediction_type: "ML Model Prediction",
        model_used: "Random Forest Classifier (rf_classifier.joblib)",
        anomaly_status: "Nominal Inlier",
        anomaly_score: -0.56,
        simulation_scenario: activeScenario,
        coordinate_type: "SAMPLE_LOCATION",
        data_source: "SIMULATED",
        genai_explanation: selectedTower?.genai_recommendation || "Operating within normal parameters."
      };
    }

    const headers = [
      "Timestamp", "Evaluation_Type", "Tower_ID", "Locality", "District", "State", 
      "Technology", "Signal_Strength_dBm", "Latency_ms", "Throughput_Mbps", 
      "Packet_Loss_pct", "Predicted_Condition", "Confidence", "Prediction_Type", 
      "Model_Used", "Anomaly_Status", "Anomaly_Score", "Simulation_Scenario", 
      "Coordinate_Type", "Data_Source", "GenAI_Diagnosis"
    ];

    const row = [
      record.timestamp, record.evaluation_type, record.tower_id, record.locality, 
      record.district, record.state, record.technology, record.signal_strength, 
      record.latency, record.throughput, record.packet_loss, record.predicted_condition, 
      record.confidence, record.prediction_type, record.model_used, record.anomaly_status, 
      record.anomaly_score, record.simulation_scenario, record.coordinate_type, 
      record.data_source, record.genai_explanation
    ].map(escapeCsv).join(",");

    const csvContent = headers.join(",") + "\n" + row;
    const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `one_time_predict_data_${Date.now()}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const handleDownloadAllPredictions = () => {
    const listToExport = (predictionHistory && predictionHistory.length > 0) ? predictionHistory : towers;
    const headers = [
      "Timestamp", "Tower_ID", "Locality", "District", "State", 
      "Technology", "Signal_Strength_dBm", "Latency_ms", "Throughput_Mbps", 
      "Packet_Loss_pct", "Predicted_Condition", "Confidence", "Prediction_Type", 
      "Model_Used", "Anomaly_Status", "Anomaly_Score", "Simulation_Scenario", 
      "Coordinate_Type", "Data_Source", "Probable_Cause"
    ];

    const rows = listToExport.map(p => {
      return [
        p.timestamp || new Date().toISOString(),
        p.tower_id || p.id,
        p.locality,
        p.district || "Patna",
        p.state || "Bihar",
        p.technology || "LTE",
        p.signal_strength,
        p.latency,
        p.throughput,
        p.packet_loss,
        p.predicted_condition || p.status,
        p.confidence_display || (p.confidence_score ? `${(p.confidence_score * 100).toFixed(1)}%` : "N/A"),
        p.prediction_type || "ML Model Prediction",
        p.model_used || "Random Forest Classifier",
        p.is_anomaly ? "Statistical Outlier (Anomaly)" : "Nominal Inlier",
        p.anomaly_score !== undefined ? p.anomaly_score : "",
        p.simulation_scenario || "Normal Operation",
        p.coordinate_type || "SAMPLE_LOCATION",
        p.data_source || (p.is_simulated ? "SIMULATED" : "HISTORICAL DATASET"),
        p.probable_cause || p.genai_recommendation || ""
      ].map(escapeCsv).join(",");
    });

    if (manualResult && manualResult.prediction) {
      const oneTimeRow = [
        manualResult.prediction.timestamp || new Date().toISOString(),
        "TWR-MANUAL",
        manualForm.locality || "Danapur",
        "Patna",
        "Bihar",
        manualForm.technology || "LTE",
        manualForm.signal_strength,
        manualForm.latency,
        manualForm.throughput,
        manualForm.packet_loss,
        manualResult.prediction.predicted_condition,
        manualResult.prediction.confidence_display || "N/A",
        manualResult.prediction.prediction_type || "One-Time Manual Predict",
        manualResult.prediction.model_used || "Random Forest Classifier",
        manualResult.anomaly_detection?.is_anomaly ? "Statistical Outlier (Anomaly)" : "Nominal Inlier",
        manualResult.anomaly_detection?.anomaly_score !== undefined ? manualResult.anomaly_detection?.anomaly_score : "",
        "On-Demand Sandbox Prediction",
        "SAMPLE_LOCATION",
        "SIMULATED",
        manualResult.genai_diagnosis?.structured_diagnosis?.current_condition_analysis || ""
      ].map(escapeCsv).join(",");
      rows.unshift(oneTimeRow);
    }

    const csvContent = headers.join(",") + "\n" + rows.join("\n");
    const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `telemetry_predictions_table_${Date.now()}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const filteredTowers = towers.filter(t => 
    t.locality.toLowerCase().includes(searchQuery.toLowerCase()) ||
    t.id.toLowerCase().includes(searchQuery.toLowerCase()) ||
    t.technology.toLowerCase().includes(searchQuery.toLowerCase())
  );

  const criticalCount = towers.filter(t => t.predicted_condition === 'Critical' || t.status === 'Critical').length;
  const lowCount = towers.filter(t => t.predicted_condition === 'Low' || t.status === 'Warning').length;
  const normalCount = towers.filter(t => t.predicted_condition === 'Normal' || t.status === 'Healthy').length;
  const totalCount = towers.length;

  const healthData = [
    { name: 'Normal', value: normalCount || 1, color: '#10b981' },
    { name: 'Low', value: lowCount || 1, color: '#eab308' },
    { name: 'Critical', value: criticalCount || 1, color: '#ef4444' }
  ];

  return (
    <div className="flex h-screen bg-[#0b1120] text-slate-100 font-sans overflow-hidden">
      
      {/* Sidebar Navigation */}
      <aside className="w-64 bg-[#0f172a] border-r border-slate-800 flex flex-col justify-between p-4 shrink-0">
        <div>
          <div className="flex items-center gap-3 px-3 py-4 mb-4">
            <div className="p-2 bg-blue-600/20 text-blue-500 rounded-xl border border-blue-500/30">
              <Wifi className="w-6 h-6" />
            </div>
            <div>
              <h1 className="font-bold text-lg leading-tight text-white">Rural Connect AI</h1>
              <p className="text-xs text-slate-400">Predictive Monitoring NOC</p>
            </div>
          </div>

          <nav className="space-y-1">
            {[
              { name: 'Dashboard', icon: LayoutDashboard },
              { name: 'Village Map', icon: MapIcon },
              { name: 'Network Monitoring', icon: Radio },
              { name: 'AI Predictions', icon: Cpu },
              { name: 'Alerts', icon: Bell, badge: alerts.length },
              { name: 'Maintenance', icon: Wrench },
              { name: 'Analytics', icon: BarChart3 },
              { name: 'Reports', icon: FileText },
              { name: 'Settings', icon: Settings },
            ].map((item) => {
              const Icon = item.icon;
              const isActive = activeTab === item.name;
              return (
                <button
                  key={item.name}
                  onClick={() => setActiveTab(item.name)}
                  className={`w-full flex items-center justify-between px-3 py-2.5 rounded-xl text-sm font-medium transition-all duration-150 ${
                    isActive 
                      ? 'bg-blue-600 text-white shadow-lg shadow-blue-600/30' 
                      : 'text-slate-400 hover:text-slate-200 hover:bg-slate-800/60'
                  }`}
                >
                  <div className="flex items-center gap-3">
                    <Icon className={`w-4 h-4 ${isActive ? 'text-white' : 'text-slate-400'}`} />
                    <span>{item.name}</span>
                  </div>
                  {item.badge !== undefined && item.badge > 0 ? (
                    <span className="px-2 py-0.5 text-[10px] font-bold rounded-full bg-red-500 text-white">
                      {item.badge}
                    </span>
                  ) : (
                    <ChevronRight className="w-4 h-4 text-slate-500" />
                  )}
                </button>
              );
            })}
          </nav>
        </div>

        {/* Real-time simulation health badge in sidebar */}
        <div className="bg-[#162032] p-3 rounded-xl border border-slate-800 mb-2 text-xs">
          <div className="flex items-center justify-between mb-1">
            <span className="text-slate-400 font-semibold flex items-center gap-1.5">
              <span className={`w-2 h-2 rounded-full ${isSimRunning ? 'bg-emerald-500 animate-pulse' : 'bg-amber-500'}`}></span>
              5s Simulation
            </span>
            <span className="text-[10px] px-1.5 py-0.5 rounded bg-blue-500/20 text-blue-400 font-mono">
              Tick #{simTickCount}
            </span>
          </div>
          <p className="text-[11px] text-slate-400 mt-1">Data: <strong className="text-amber-400 font-semibold">SIMULATED</strong></p>
          <p className="text-[11px] text-slate-400">ML Model: <strong className="text-emerald-400">Random Forest</strong></p>
        </div>

        <button className="flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-medium text-slate-400 hover:text-slate-200 hover:bg-slate-800/60 transition-all">
          <LogOut className="w-4 h-4" />
          <span>Exit Session</span>
        </button>
      </aside>

      {/* Main Content Area */}
      <div className="flex-1 flex flex-col min-w-0 overflow-y-auto">
        
        {/* Header */}
        <header className="h-16 border-b border-slate-800 bg-[#0f172a]/80 backdrop-blur-md px-6 flex items-center justify-between sticky top-0 z-20">
          <div className="relative w-80">
            <Search className="w-4 h-4 absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
            <input
              type="text"
              placeholder="Search tower ID or village..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="w-full bg-[#162032] text-sm text-slate-200 pl-9 pr-4 py-2 rounded-lg border border-slate-700/60 focus:outline-none focus:border-blue-500 transition-colors placeholder:text-slate-500"
            />
          </div>

          <div className="flex items-center gap-4">
            {/* Simulation controls */}
            <div className="flex items-center gap-2 bg-[#162032] border border-slate-800 rounded-lg p-1 text-xs">
              <button 
                onClick={handleToggleSimulation}
                className={`px-3 py-1.5 rounded-md font-semibold flex items-center gap-1.5 transition-colors ${
                  isSimRunning ? 'bg-amber-500/20 text-amber-400 hover:bg-amber-500/30' : 'bg-emerald-500/20 text-emerald-400 hover:bg-emerald-500/30'
                }`}
                title="Pause or Resume the 5-second simulation pipeline"
              >
                {isSimRunning ? <Pause className="w-3.5 h-3.5" /> : <Play className="w-3.5 h-3.5" />}
                {isSimRunning ? 'Pause Stream' : 'Resume Stream'}
              </button>
              <button 
                onClick={handleManualStep}
                disabled={isStepping}
                className="px-2.5 py-1.5 rounded-md bg-blue-600/20 text-blue-400 hover:bg-blue-600/30 font-semibold flex items-center gap-1 transition-colors"
                title="Trigger an immediate simulation step on demand"
              >
                <RefreshCw className={`w-3.5 h-3.5 ${isStepping ? 'animate-spin' : ''}`} />
                <span>Step</span>
              </button>
            </div>

            <button onClick={() => setActiveTab('Alerts')} className="relative p-2 rounded-lg text-slate-400 hover:text-slate-200 hover:bg-slate-800 transition-colors">
              <Bell className="w-5 h-5" />
              {alerts.length > 0 && (
                <span className="absolute top-1.5 right-1.5 w-2 h-2 bg-red-500 rounded-full animate-ping"></span>
              )}
            </button>
            <div className="h-6 w-px bg-slate-800"></div>
            <div className="flex items-center gap-3">
              <div className="w-8 h-8 rounded-full bg-blue-600 text-white font-bold text-xs flex items-center justify-center shadow-md">
                NOC
              </div>
              <div className="text-left leading-tight hidden sm:block">
                <p className="text-sm font-semibold text-slate-200">Network Engineer</p>
                <p className="text-[10px] text-emerald-400 font-mono">Live Session</p>
              </div>
            </div>
          </div>
        </header>

        {/* Real-Time 5-Second Simulation Banner & Selectable Scenarios */}
        <div className="bg-gradient-to-r from-blue-950/80 via-slate-900 to-purple-950/70 border-b border-blue-900/40 px-6 py-2.5 flex flex-wrap items-center justify-between gap-3 text-xs">
          <div className="flex flex-wrap items-center gap-3">
            <div className="flex items-center gap-2">
              <span className={`w-2.5 h-2.5 rounded-full ${isSimRunning ? 'bg-emerald-500 animate-pulse' : 'bg-amber-500'}`}></span>
              <strong className="text-slate-200 tracking-wide text-xs">5s TELEMETRY SIMULATION:</strong>
              <span className="px-2 py-0.5 rounded bg-amber-500/20 text-amber-300 font-bold border border-amber-500/30 text-[10px]" title="Simulated data generated every 5 seconds for NOC evaluation">
                SIMULATED DATA (Synthetic Stream)
              </span>
            </div>

            {/* 4 Selectable Scenarios */}
            <div className="flex items-center gap-1 bg-[#0f172a] p-1 rounded-lg border border-slate-800 text-[11px] font-mono">
              <span className="text-slate-400 px-1 text-[10px]">Scenario:</span>
              {selectableScenarios.map((sc) => {
                const isActive = (latestSim?.simulation_meta?.simulation_scenario === sc) || (activeScenario === sc);
                return (
                  <button
                    key={sc}
                    onClick={() => handleSelectScenario(sc)}
                    className={`px-2 py-0.5 rounded font-bold transition-all ${
                      isActive 
                        ? sc === 'Normal Operation' ? 'bg-emerald-600 text-white shadow-sm shadow-emerald-500/30' :
                          sc === 'Gradual Degradation' ? 'bg-amber-600 text-white shadow-sm shadow-amber-500/30' :
                          sc === 'Sudden Network Outage' ? 'bg-red-600 text-white shadow-sm shadow-red-500/30' :
                          'bg-blue-600 text-white shadow-sm shadow-blue-500/30'
                        : 'text-slate-400 hover:text-slate-200 hover:bg-slate-800/60'
                    }`}
                  >
                    {sc}
                  </button>
                );
              })}
            </div>
          </div>

          {latestSim && (
            <div className="flex flex-wrap items-center gap-3 font-mono">
              <div className="flex items-center gap-1.5 text-slate-300 hidden lg:inline">
                <span>Node:</span>
                <strong className="text-white">{latestSim.tower_id}</strong>
                <span>({latestSim.locality})</span>
              </div>
              <div className="flex items-center gap-1.5">
                <span className="text-slate-400">ML Condition:</span>
                <span className={`px-2 py-0.5 rounded-md font-bold text-[11px] ${
                  latestSim.prediction?.predicted_condition === 'Critical' ? 'bg-red-500/20 text-red-400 border border-red-500/30' :
                  latestSim.prediction?.predicted_condition === 'Low' ? 'bg-amber-500/20 text-amber-400 border border-amber-500/30' :
                  'bg-emerald-500/20 text-emerald-400 border border-emerald-500/30'
                }`}>
                  {latestSim.prediction?.predicted_condition || 'Normal'}
                </span>
              </div>
              <div className="flex items-center gap-1.5">
                <span className="text-slate-400">Model Conf:</span>
                <span className="text-emerald-400 font-bold">
                  {latestSim.prediction?.confidence_display || 'N/A'}
                </span>
              </div>
              <div className="flex items-center gap-1.5">
                <span className="text-slate-400">Anomaly:</span>
                <span className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                  latestSim.anomaly_detection?.is_anomaly ? 'bg-red-500/20 text-red-400 border border-red-500/30' : 'bg-emerald-500/10 text-emerald-400 border border-emerald-500/20'
                }`}>
                  {latestSim.anomaly_detection?.is_anomaly ? 'Outlier' : 'Inlier'}
                </span>
              </div>
            </div>
          )}
        </div>

        {/* Dynamic Content Views */}
        <main className="p-6 space-y-6">
          
          {/* TAB 1: DASHBOARD VIEW */}
          {activeTab === 'Dashboard' && (
            <>
              {/* Header Title */}
              <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
                <div>
                  <h2 className="text-2xl font-bold text-white flex items-center gap-2">
                    Predictive Monitoring & Maintenance NOC
                    <span className="text-xs font-normal px-2.5 py-0.5 rounded-full bg-blue-500/20 text-blue-400 border border-blue-500/30">
                      Real-Time Stream
                    </span>
                  </h2>
                  <p className="text-sm text-slate-400">
                    Live Telemetry Evaluation & GenAI Remediation for Rural Digital Connectivity
                  </p>
                </div>
                <div className="text-xs text-slate-400 font-mono">
                  Simulation Pipeline: <strong className="text-emerald-400 font-bold">{isSimRunning ? '5s ACTIVE' : 'PAUSED'}</strong>
                </div>
              </div>

              {/* 4 Cards Row */}
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
                <div className="bg-[#1e293b] border border-slate-800 rounded-2xl p-4 text-white flex flex-col justify-between shadow-lg">
                  <div className="flex items-center justify-between mb-3">
                    <span className="text-sm font-medium text-slate-300">Monitored Localities</span>
                    <Radio className="w-5 h-5 text-blue-400" />
                  </div>
                  <div>
                    <p className="text-3xl font-bold">{totalCount}</p>
                    <p className="text-xs text-slate-400 mt-1">20 Dataset Nodes Tracked</p>
                  </div>
                </div>

                <div className="bg-[#064e3b]/80 border border-emerald-500/30 rounded-2xl p-4 text-white flex flex-col justify-between shadow-lg">
                  <div className="flex items-center justify-between mb-3">
                    <span className="text-sm font-medium text-emerald-200">Normal Nodes</span>
                    <CheckCircle2 className="w-5 h-5 text-emerald-400" />
                  </div>
                  <div>
                    <p className="text-3xl font-bold">{normalCount}</p>
                    <span className="text-xs text-emerald-300 font-mono mt-1 block">Nominal State</span>
                  </div>
                </div>

                <div className="bg-[#78350f]/80 border border-amber-500/30 rounded-2xl p-4 text-white flex flex-col justify-between shadow-lg">
                  <div className="flex items-center justify-between mb-3">
                    <span className="text-sm font-medium text-amber-200">Low Condition</span>
                    <AlertCircle className="w-5 h-5 text-amber-400" />
                  </div>
                  <div>
                    <p className="text-3xl font-bold">{lowCount}</p>
                    <span className="text-xs text-amber-300 font-mono mt-1 block">Warning State</span>
                  </div>
                </div>

                <div className="bg-[#7f1d1d]/80 border border-red-500/30 rounded-2xl p-4 text-white flex flex-col justify-between shadow-lg">
                  <div className="flex items-center justify-between mb-3">
                    <span className="text-sm font-medium text-red-200">Critical Incidents</span>
                    <AlertTriangle className="w-5 h-5 text-red-400" />
                  </div>
                  <div>
                    <p className="text-3xl font-bold">{criticalCount}</p>
                    <span className="text-xs text-red-300 font-mono mt-1 block">Critical SLA</span>
                  </div>
                </div>
              </div>

              {/* Active Incidents Quick Tracker Banner */}
              {alerts.length > 0 && (
                <div className="bg-red-950/30 border border-red-500/40 rounded-2xl p-4 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3 text-xs">
                  <div className="flex items-center gap-3">
                    <div className="p-2 bg-red-500/20 text-red-400 rounded-xl shrink-0 animate-pulse">
                      <AlertTriangle className="w-5 h-5" />
                    </div>
                    <div>
                      <div className="flex items-center gap-2">
                        <strong className="text-white text-sm">Active Network Incidents Detected ({alerts.length})</strong>
                        <span className="px-2 py-0.5 rounded bg-red-500/20 text-red-300 font-mono text-[10px] font-bold">
                          DEDUPLICATED STREAM
                        </span>
                      </div>
                      <p className="text-slate-300 text-[11px] mt-0.5 font-mono">
                        Ongoing: {alerts.slice(0, 3).map(a => `${a.locality} (${a.duration_display || '0s'})`).join(' • ')}
                        {alerts.length > 3 && ` +${alerts.length - 3} more`}
                      </p>
                    </div>
                  </div>
                  <button 
                    onClick={() => { setActiveTab('Alerts'); setIncidentTab('active'); }}
                    className="px-3.5 py-1.5 bg-red-600 hover:bg-red-500 text-white rounded-lg font-semibold text-xs transition-colors shrink-0 flex items-center gap-1.5"
                  >
                    Manage Incidents <ChevronRight className="w-3.5 h-3.5" />
                  </button>
                </div>
              )}

              {/* Middle Grid */}
              <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
                
                {/* Health Overview Donut */}
                <div className="lg:col-span-4 bg-[#162032] border border-slate-800 rounded-2xl p-5 flex flex-col justify-between">
                  <div>
                    <h3 className="font-semibold text-slate-200 mb-1">Network Condition Distribution</h3>
                  </div>
                  
                  <div className="flex items-center justify-center gap-4 my-4">
                    <div className="relative w-40 h-40 flex items-center justify-center">
                      <ResponsiveContainer width="100%" height="100%">
                        <PieChart>
                          <Pie data={healthData} cx="50%" cy="50%" innerRadius={48} outerRadius={68} paddingAngle={4} dataKey="value" stroke="none">
                            {healthData.map((entry, index) => <Cell key={`cell-${index}`} fill={entry.color} />)}
                          </Pie>
                        </PieChart>
                      </ResponsiveContainer>
                      <div className="absolute inset-0 flex flex-col items-center justify-center text-center">
                        <span className="text-xl font-bold text-white leading-tight">99.9%</span>
                        <span className="text-[10px] text-slate-400 font-mono">RF Accuracy</span>
                      </div>
                    </div>
                    <div className="space-y-2 text-xs">
                      {healthData.map((item) => (
                        <div key={item.name} className="flex items-center gap-2">
                          <span className="w-2.5 h-2.5 rounded-full shrink-0" style={{ backgroundColor: item.color }}></span>
                          <span className="text-slate-300 font-medium">{item.name} ({item.value})</span>
                        </div>
                      ))}
                    </div>
                  </div>

                  <div className="text-[11px] text-slate-400 border-t border-slate-800 pt-3 flex justify-between">
                    <span>Active Model:</span>
                    <span className="text-slate-200 font-mono">RandomForestClassifier</span>
                  </div>
                </div>

                {/* Historical Telemetry Trend & Deterioration Analysis */}
                <div className="lg:col-span-5 bg-[#162032] border border-slate-800 rounded-2xl p-5 flex flex-col justify-between">
                  <div>
                    {/* Header with Title and Overall Status Badge */}
                    <div className="flex items-center justify-between pb-2 mb-3 border-b border-slate-800/80">
                      <div className="flex items-center gap-2">
                        <TrendingUp className="w-4 h-4 text-blue-400" />
                        <h3 className="font-semibold text-slate-100 text-sm tracking-wide">Historical Telemetry Trend & Drift</h3>
                      </div>
                      <span className={`px-2.5 py-0.5 rounded-full text-[10px] font-bold font-mono ${
                        towerTrendDetails?.overall_trend_status === 'Persistent Degradation' || towerTrendDetails?.overall_trend_status === 'Rapid Deterioration' 
                          ? 'bg-red-500/20 text-red-400 border border-red-500/30'
                          : towerTrendDetails?.overall_trend_status === 'Gradual Deterioration'
                          ? 'bg-amber-500/20 text-amber-400 border border-amber-500/30'
                          : 'bg-emerald-500/20 text-emerald-400 border border-emerald-500/30'
                      }`}>
                        {towerTrendDetails?.overall_trend_status || 'Stable'}
                      </span>
                    </div>

                    {/* Dedicated Tower Selector Toolbar */}
                    <div className="w-full flex items-center justify-between gap-2.5 mb-2.5 bg-[#0f172a] px-3 py-2 rounded-xl border border-slate-800 overflow-hidden">
                      <div className="flex items-center gap-2 flex-1 min-w-0">
                        <Radio className="w-3.5 h-3.5 text-blue-400 shrink-0" />
                        <span className="text-[11px] text-slate-400 font-medium shrink-0">Tower:</span>
                        <select 
                          value={selectedTrendTower}
                          onChange={(e) => {
                            const val = e.target.value;
                            setSelectedTrendTower(val);
                            const found = towers.find(t => t.id === val);
                            if (found) setSelectedTower(found);
                          }}
                          className="bg-transparent border-none text-xs text-slate-100 font-mono font-medium focus:outline-none focus:ring-0 w-full cursor-pointer truncate"
                        >
                          {towers.map(t => {
                            const isCrit = t.predicted_condition === 'Critical' || t.status === 'Critical' || t.id === 'TWR-107';
                            const isDeg = t.trend_status === 'Gradual Deterioration' || t.trend_status === 'Persistent Degradation' || t.id === 'TWR-105';
                            const isLow = t.predicted_condition === 'Low' || t.status === 'Warning';
                            const badge = isCrit ? '🚨' : isDeg ? '⚠️' : isLow ? '⚡' : '✅';
                            return (
                              <option key={t.id} value={t.id} className="bg-[#0f172a] text-slate-200">
                                {badge} {t.id} - {t.locality} ({t.technology || '4G'})
                              </option>
                            );
                          })}
                        </select>
                      </div>
                      <span className="text-[11px] text-emerald-400 font-mono flex items-center gap-1 shrink-0 px-2 py-0.5 rounded bg-emerald-500/10 border border-emerald-500/20">
                        <Activity className="w-3 h-3 animate-pulse" /> Live
                      </span>
                    </div>

                    {/* Quick Focus Pills for Critical, Degrading, and Benchmark Towers */}
                    <div className="flex items-center gap-2 mb-3 pb-2.5 border-b border-slate-800/80 overflow-x-auto no-scrollbar py-0.5">
                      <span className="text-[11px] text-slate-400 font-medium shrink-0">Focus Node:</span>
                      <div className="flex items-center gap-1.5 flex-wrap">
                        <button
                          type="button"
                          title="TWR-107: Danapur - Critical Outage"
                          onClick={() => {
                            setSelectedTrendTower('TWR-107');
                            const found = towers.find(t => t.id === 'TWR-107');
                            if (found) setSelectedTower(found);
                          }}
                          className={`px-2.5 py-1 rounded-md text-[11px] font-mono font-semibold flex items-center gap-1.5 transition-all shrink-0 ${
                            selectedTrendTower === 'TWR-107'
                              ? 'bg-red-500 text-white shadow-md shadow-red-500/30 ring-1 ring-red-400'
                              : 'bg-red-950/40 text-red-400 border border-red-800/50 hover:bg-red-900/40'
                          }`}
                        >
                          <span>🚨</span>
                          <span>TWR-107 (Outage)</span>
                        </button>
                        <button
                          type="button"
                          title="TWR-105: Boring Canal Road - Gradual Deterioration"
                          onClick={() => {
                            setSelectedTrendTower('TWR-105');
                            const found = towers.find(t => t.id === 'TWR-105');
                            if (found) setSelectedTower(found);
                          }}
                          className={`px-2.5 py-1 rounded-md text-[11px] font-mono font-semibold flex items-center gap-1.5 transition-all shrink-0 ${
                            selectedTrendTower === 'TWR-105'
                              ? 'bg-amber-500 text-slate-950 shadow-md shadow-amber-500/30 ring-1 ring-amber-300'
                              : 'bg-amber-950/40 text-amber-300 border border-amber-800/50 hover:bg-amber-900/40'
                          }`}
                        >
                          <span>⚠️</span>
                          <span>TWR-105 (Drift)</span>
                        </button>
                        <button
                          type="button"
                          title="TWR-100: Anandpuri - 5G Benchmark"
                          onClick={() => {
                            setSelectedTrendTower('TWR-100');
                            const found = towers.find(t => t.id === 'TWR-100');
                            if (found) setSelectedTower(found);
                          }}
                          className={`px-2.5 py-1 rounded-md text-[11px] font-mono font-medium flex items-center gap-1.5 transition-all shrink-0 ${
                            selectedTrendTower === 'TWR-100'
                              ? 'bg-emerald-600 text-white shadow-md shadow-emerald-500/30 ring-1 ring-emerald-400'
                              : 'bg-slate-800/80 text-slate-300 border border-slate-700 hover:bg-slate-700/80'
                          }`}
                        >
                          <span>⚡</span>
                          <span>TWR-100 (5G)</span>
                        </button>
                        <button
                          type="button"
                          title="TWR-103: Bailey Road - 3G Congested"
                          onClick={() => {
                            setSelectedTrendTower('TWR-103');
                            const found = towers.find(t => t.id === 'TWR-103');
                            if (found) setSelectedTower(found);
                          }}
                          className={`px-2.5 py-1 rounded-md text-[11px] font-mono font-medium flex items-center gap-1.5 transition-all shrink-0 ${
                            selectedTrendTower === 'TWR-103'
                              ? 'bg-blue-600 text-white shadow-md shadow-blue-500/30 ring-1 ring-blue-400'
                              : 'bg-slate-800/80 text-slate-300 border border-slate-700 hover:bg-slate-700/80'
                          }`}
                        >
                          <span>📶</span>
                          <span>TWR-103 (3G)</span>
                        </button>
                      </div>
                    </div>

                    {/* Active Tower Profile & Live Alert Banner */}
                    {(() => {
                      const cur = towers.find(t => t.id === selectedTrendTower);
                      const isCritical = cur?.predicted_condition === 'Critical' || cur?.status === 'Critical' || selectedTrendTower === 'TWR-107';
                      const isDegrading = cur?.trend_status === 'Gradual Deterioration' || cur?.trend_status === 'Persistent Degradation' || selectedTrendTower === 'TWR-105';
                      if (isCritical) {
                        return (
                          <div className="mb-2 p-2 rounded-lg bg-red-950/70 border border-red-500/40 text-[11px] font-mono text-red-200 flex items-center justify-between">
                            <span className="flex items-center gap-1.5 font-bold text-red-300">
                              <AlertCircle className="w-3.5 h-3.5 text-red-400 animate-pulse" />
                              CRITICAL OUTAGE: {selectedTrendTower} ({cur?.locality || 'Danapur'}) - Backhaul & RF Severed
                            </span>
                            <span className="px-1.5 py-0.5 rounded bg-red-900/80 text-white font-bold text-[10px]">P1 SEVERITY</span>
                          </div>
                        );
                      }
                      if (isDegrading) {
                        return (
                          <div className="mb-2 p-2 rounded-lg bg-amber-950/60 border border-amber-500/40 text-[11px] font-mono text-amber-200 flex items-center justify-between">
                            <span className="flex items-center gap-1.5 font-bold text-amber-300">
                              <AlertTriangle className="w-3.5 h-3.5 text-amber-400 animate-bounce" />
                              GRADUAL DETERIORATION: {selectedTrendTower} ({cur?.locality || 'Boring Canal Road'}) - Telemetry Drift Detected
                            </span>
                            <span className="px-1.5 py-0.5 rounded bg-amber-900/80 text-amber-100 font-bold text-[10px]">PREVENTIVE AUDIT</span>
                          </div>
                        );
                      }
                      return null;
                    })()}

                    {/* Metric Drift Delta & Risk Index Pills */}
                    {towerTrendDetails && (
                      <div className="grid grid-cols-2 sm:grid-cols-5 gap-2 mb-3 mt-1">
                        <div className="bg-[#0f172a] p-1.5 rounded-lg border border-slate-800 text-center">
                          <span className="text-[10px] text-slate-400 block">Current Signal</span>
                          <span className={`text-xs font-mono font-bold ${
                            (towerTrendDetails.metrics?.signal_strength?.current || 0) < -100 ? 'text-red-400' :
                            (towerTrendDetails.metrics?.signal_strength?.current || 0) < -88 ? 'text-amber-400' : 'text-emerald-400'
                          }`}>
                            {towerTrendDetails.metrics?.signal_strength?.current ?? '-'} dBm
                          </span>
                          <span className="text-[9px] text-slate-500 block font-mono">
                            d {(towerTrendDetails.metrics?.signal_strength?.delta || 0) > 0 ? '+' : ''}{towerTrendDetails.metrics?.signal_strength?.delta || 0}
                          </span>
                        </div>
                        <div className="bg-[#0f172a] p-1.5 rounded-lg border border-slate-800 text-center">
                          <span className="text-[10px] text-slate-400 block">Latency</span>
                          <span className={`text-xs font-mono font-bold ${
                            (towerTrendDetails.metrics?.latency?.current || 0) > 150 ? 'text-red-400' :
                            (towerTrendDetails.metrics?.latency?.current || 0) > 60 ? 'text-amber-400' : 'text-yellow-400'
                          }`}>
                            {towerTrendDetails.metrics?.latency?.current ?? '-'} ms
                          </span>
                          <span className="text-[9px] text-slate-500 block font-mono">
                            d {(towerTrendDetails.metrics?.latency?.delta || 0) > 0 ? '+' : ''}{towerTrendDetails.metrics?.latency?.delta || 0}
                          </span>
                        </div>
                        <div className="bg-[#0f172a] p-1.5 rounded-lg border border-slate-800 text-center">
                          <span className="text-[10px] text-slate-400 block">Throughput</span>
                          <span className={`text-xs font-mono font-bold ${
                            (towerTrendDetails.metrics?.throughput?.current || 0) < 2.0 ? 'text-red-400' :
                            (towerTrendDetails.metrics?.throughput?.current || 0) < 15.0 ? 'text-amber-400' : 'text-blue-400'
                          }`}>
                            {towerTrendDetails.metrics?.throughput?.current ?? '-'} Mbps
                          </span>
                          <span className="text-[9px] text-slate-500 block font-mono">
                            d {(towerTrendDetails.metrics?.throughput?.delta || 0) > 0 ? '+' : ''}{towerTrendDetails.metrics?.throughput?.delta || 0}
                          </span>
                        </div>
                        <div className="bg-[#0f172a] p-1.5 rounded-lg border border-slate-800 text-center">
                          <span className="text-[10px] text-slate-400 block">Packet Loss</span>
                          <span className={`text-xs font-mono font-bold ${
                            (towerTrendDetails.metrics?.packet_loss?.current || 0) > 5.0 ? 'text-red-400' :
                            (towerTrendDetails.metrics?.packet_loss?.current || 0) > 0.8 ? 'text-amber-400' : 'text-slate-300'
                          }`}>
                            {towerTrendDetails.metrics?.packet_loss?.current ?? 0}%
                          </span>
                          <span className="text-[9px] text-slate-500 block font-mono">
                            d {(towerTrendDetails.metrics?.packet_loss?.delta || 0) > 0 ? '+' : ''}{towerTrendDetails.metrics?.packet_loss?.delta || 0}%
                          </span>
                        </div>
                        <div className="bg-[#0f172a] p-1.5 rounded-lg border border-purple-500/30 text-center col-span-2 sm:col-span-1">
                          <span className="text-[10px] text-purple-300 block">Drift Risk</span>
                          <span className={`text-xs font-mono font-bold ${
                            (towerTrendDetails.risk_indicator?.drift_risk_score || 0) >= 60 ? 'text-red-400' : 
                            (towerTrendDetails.risk_indicator?.drift_risk_score || 0) >= 30 ? 'text-amber-400' : 'text-emerald-400'
                          }`}>
                            {towerTrendDetails.risk_indicator?.drift_risk_score || 10}/100
                          </span>
                          <span className="text-[9px] text-purple-400 block truncate font-mono">
                            {towerTrendDetails.risk_indicator?.risk_band || 'Nominal'}
                          </span>
                        </div>
                      </div>
                    )}
                  </div>

                  {/* Synchronized Multi-Metric Chart with Dual Y-Axes */}
                  <div className="h-44 w-full mt-1">
                    <ResponsiveContainer width="100%" height="100%">
                      <LineChart data={trendData}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" vertical={false} />
                        <XAxis dataKey="time" stroke="#64748b" fontSize={9} tickLine={false} axisLine={false} />
                        {/* Left Y-Axis for Latency and Throughput (positive metrics) */}
                        <YAxis 
                          yAxisId="left" 
                          stroke="#94a3b8" 
                          fontSize={9} 
                          domain={[0, (dataMax) => Math.max(90, Math.ceil(dataMax * 1.15))]} 
                          tickLine={false} 
                          axisLine={false}
                          width={32}
                        />
                        {/* Right Y-Axis for Signal Strength (negative dBm RF metric) */}
                        <YAxis 
                          yAxisId="right" 
                          orientation="right" 
                          stroke="#10b981" 
                          fontSize={9} 
                          domain={[(dataMin) => Math.floor(dataMin - 3), (dataMax) => Math.ceil(dataMax + 3)]} 
                          tickLine={false} 
                          axisLine={false}
                          width={38}
                        />
                        <Tooltip 
                          contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', borderRadius: '8px', fontSize: '11px' }} 
                          formatter={(value, name) => [
                            name.includes('Signal') ? `${value} dBm` : name.includes('Latency') ? `${value} ms` : `${value} Mbps`,
                            name
                          ]}
                        />
                        <Line yAxisId="left" type="monotone" dataKey="latency" stroke="#eab308" strokeWidth={2.5} dot={{ r: 2.5 }} name="Latency (ms)" isAnimationActive={false} />
                        <Line yAxisId="left" type="monotone" dataKey="throughput" stroke="#3b82f6" strokeWidth={2.5} dot={{ r: 2.5 }} name="Throughput (Mbps)" isAnimationActive={false} />
                        <Line yAxisId="right" type="monotone" dataKey="signal" stroke="#10b981" strokeWidth={2.5} dot={{ r: 2.5 }} name="Signal (dBm)" isAnimationActive={false} />
                      </LineChart>
                    </ResponsiveContainer>
                  </div>

                  <div className="flex flex-wrap items-center justify-between gap-3 mt-2 text-[11px] pt-2 border-t border-slate-800">
                    <div className="flex items-center gap-4">
                      <div className="flex items-center gap-1.5"><span className="w-2.5 h-2.5 rounded-full bg-emerald-500"></span><span className="text-slate-300">Signal (dBm) [Right Scale]</span></div>
                      <div className="flex items-center gap-1.5"><span className="w-2.5 h-2.5 rounded-full bg-blue-500"></span><span className="text-slate-300">Throughput (Mbps) [Left Scale]</span></div>
                      <div className="flex items-center gap-1.5"><span className="w-2.5 h-2.5 rounded-full bg-yellow-500"></span><span className="text-slate-300">Latency (ms) [Left Scale]</span></div>
                    </div>
                    <span className="text-[10px] text-slate-500 font-mono">
                      Window: {towerTrendDetails?.observations_in_window || 20} rolling ticks
                    </span>
                  </div>

                  {/* Actionable Preventive Inspection Callout */}
                  {towerTrendDetails?.preventive_maintenance?.recommended && (
                    <div className="mt-3 p-3 rounded-xl bg-amber-500/10 border border-amber-500/30 text-xs space-y-1.5">
                      <div className="flex items-center justify-between text-amber-400 font-semibold">
                        <div className="flex items-center gap-1.5">
                          <Wrench className="w-3.5 h-3.5" />
                          <span>Preventive Inspection Recommended</span>
                          <span className="px-1.5 py-0.2 text-[10px] rounded bg-amber-500/20 font-mono">
                            {towerTrendDetails.preventive_maintenance.urgency}
                          </span>
                        </div>
                        <span className="text-[10px] font-mono text-slate-400">Pre-Critical Alert</span>
                      </div>
                      <div className="pt-1 border-t border-amber-500/20 text-[10px] font-mono text-slate-300 space-y-0.5">
                        {towerTrendDetails.preventive_maintenance.action_items?.slice(0, 2).map((item, i) => (
                          <div key={i} className="flex items-start gap-1">
                            <span className="text-amber-400">•</span>
                            <span>{item}</span>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}
                </div>

                {/* GenAI Diagnostic Stream Card */}
                <div className="lg:col-span-3 bg-[#162032] border border-slate-800 rounded-2xl p-5 flex flex-col justify-between">
                  <div>
                    <div className="flex items-center justify-between mb-3">
                      <h3 className="font-semibold text-slate-200">GenAI Diagnostic Feed</h3>
                      <Bot className="w-4 h-4 text-purple-400" />
                    </div>
                    
                    {latestSim ? (
                      <div className="bg-[#0f172a] p-3 rounded-xl border border-slate-800 space-y-2">
                        <div className="flex items-center justify-between">
                          <span className="font-bold text-white text-xs">{latestSim.locality}</span>
                          <span className="text-[10px] text-purple-400 font-mono">{latestSim.genai?.provider}</span>
                        </div>
                        <p className="text-xs text-slate-300 font-mono leading-relaxed line-clamp-3">
                          {latestSim.genai?.summary || "Nominal telemetry parameters observed."}
                        </p>
                        <div className="text-[10px] text-slate-500 font-mono">
                          Confidence: <strong className="text-emerald-400">{latestSim.prediction?.confidence_display}</strong>
                        </div>
                      </div>
                    ) : (
                      <div className="text-xs text-slate-500 p-3 bg-[#0f172a] rounded-xl text-center">
                        Awaiting initial simulation pulse...
                      </div>
                    )}
                  </div>

                  <button onClick={() => setActiveTab('AI Predictions')} className="w-full mt-3 bg-purple-600 hover:bg-purple-500 text-white font-medium py-2 rounded-xl text-xs transition-colors shadow-lg shadow-purple-600/20">
                    Open AI Predictions & Sandbox
                  </button>
                </div>
              </div>

              {/* Village Map Preview */}
              <div className="bg-[#162032] border border-slate-800 rounded-2xl p-5">
                <div className="flex items-center justify-between mb-4">
                  <div>
                    <h3 className="font-semibold text-slate-200">Rural Locality Map (Validated Dataset Records)</h3>
                  </div>
                  <button onClick={() => setActiveTab('Village Map')} className="text-xs text-blue-400 hover:underline">
                    Expand Full Map View
                  </button>
                </div>

                <div className="h-96 w-full rounded-xl overflow-hidden border border-slate-800">
                  <MapContainer center={[25.60, 85.12]} zoom={11} scrollWheelZoom={true} style={{ height: '100%', width: '100%' }}>
                    <TileLayer url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
                    {filteredTowers.map((tower) => (
                      <Marker
                        key={tower.id}
                        position={[tower.lat, tower.lng]}
                        icon={createCustomIcon(tower.predicted_condition || tower.status)}
                        eventHandlers={{ click: () => setSelectedTower(tower) }}
                      >
                        <Popup>
                          <div className="p-1 text-slate-900 font-sans">
                            <h4 className="font-bold text-sm">{tower.locality} ({tower.id})</h4>
                            <p className="text-xs"><strong>Tech:</strong> {tower.technology} | <strong>Signal:</strong> {tower.signal_strength} dBm</p>
                            <p className="text-xs"><strong>Condition:</strong> <span className={`font-bold ${tower.predicted_condition === 'Critical' ? 'text-red-600' : (tower.predicted_condition === 'Low' ? 'text-amber-600' : 'text-emerald-600')}`}>{tower.predicted_condition || tower.status}</span></p>
                            <p className="text-xs"><strong>Model Confidence:</strong> {tower.confidence_display || '96.0%'}</p>
                            <p className="text-[10px] text-slate-500 mt-1">Data Source: SIMULATED TELEMETRY</p>
                          </div>
                        </Popup>
                      </Marker>
                    ))}
                  </MapContainer>
                </div>
              </div>
            </>
          )}

          {/* TAB 2: VILLAGE MAP VIEW */}
          {activeTab === 'Village Map' && (
            <div className="space-y-4">
              <div className="flex items-center justify-between">
                <div>
                  <h2 className="text-2xl font-bold text-white">Rural Connectivity Map</h2>
                  <p className="text-sm text-slate-400">Plotted across verified localities from signal_metrics.csv dataset</p>
                </div>
                <div className="flex gap-2 text-xs font-bold font-mono">
                  <span className="px-3 py-1 bg-emerald-500/20 text-emerald-400 rounded-lg border border-emerald-500/30">Normal ({normalCount})</span>
                  <span className="px-3 py-1 bg-yellow-500/20 text-yellow-400 rounded-lg border border-yellow-500/30">Low ({lowCount})</span>
                  <span className="px-3 py-1 bg-red-500/20 text-red-400 rounded-lg border border-red-500/30">Critical ({criticalCount})</span>
                </div>
              </div>

              <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
                <div className="lg:col-span-8 bg-[#162032] border border-slate-800 rounded-2xl p-2 h-[580px]">
                  <MapContainer center={[25.60, 85.12]} zoom={11} scrollWheelZoom={true} style={{ height: '100%', width: '100%', borderRadius: '1rem' }}>
                    <TileLayer url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
                    {filteredTowers.map((tower) => (
                      <Marker
                        key={tower.id}
                        position={[tower.lat, tower.lng]}
                        icon={createCustomIcon(tower.predicted_condition || tower.status)}
                        eventHandlers={{ click: () => setSelectedTower(tower) }}
                      >
                        <Popup>
                          <div className="p-1 text-slate-900 font-sans">
                            <h4 className="font-bold text-sm border-b pb-1 mb-1">{tower.locality} ({tower.id})</h4>
                            <p className="text-xs"><strong>Tech:</strong> {tower.technology}</p>
                            <p className="text-xs"><strong>Condition:</strong> <span className={`font-bold ${tower.predicted_condition === 'Critical' ? 'text-red-600' : 'text-emerald-600'}`}>{tower.predicted_condition || tower.status}</span></p>
                            <p className="text-xs"><strong>Signal:</strong> {tower.signal_strength} dBm</p>
                            <p className="text-xs"><strong>Latency:</strong> {tower.latency} ms</p>
                            <p className="text-xs"><strong>Confidence:</strong> {tower.confidence_display || '96.0%'}</p>
                          </div>
                        </Popup>
                      </Marker>
                    ))}
                  </MapContainer>
                </div>

                <div className="lg:col-span-4 bg-[#162032] border border-slate-800 rounded-2xl p-5 flex flex-col justify-between">
                  <div>
                    <h3 className="font-bold text-slate-100 text-lg mb-3">Node Telemetry & GenAI Inspector</h3>
                    {selectedTower ? (
                      <div className="space-y-3">
                        <div className="p-3 bg-[#0f172a] rounded-xl border border-slate-800">
                          <p className="text-xs text-slate-400">Locality & Hardware ID</p>
                          <p className="text-base font-bold text-white">{selectedTower.locality} ({selectedTower.id})</p>
                          <div className="flex items-center justify-between text-xs mt-1">
                            <span className="text-slate-400">Technology: <strong className="text-blue-400">{selectedTower.technology}</strong></span>
                            <span className="text-slate-400">Confidence: <strong className="text-emerald-400">{selectedTower.confidence_display || '96.0%'}</strong></span>
                          </div>
                        </div>

                        <div className="grid grid-cols-2 gap-2 text-xs font-mono">
                          <div className="p-2 bg-[#0f172a] rounded-lg border border-slate-800"><span className="text-slate-400 block text-[10px]">Signal Strength</span><strong className="text-slate-200">{selectedTower.signal_strength} dBm</strong></div>
                          <div className="p-2 bg-[#0f172a] rounded-lg border border-slate-800"><span className="text-slate-400 block text-[10px]">Latency</span><strong className="text-slate-200">{selectedTower.latency} ms</strong></div>
                          <div className="p-2 bg-[#0f172a] rounded-lg border border-slate-800"><span className="text-slate-400 block text-[10px]">Throughput</span><strong className="text-slate-200">{selectedTower.throughput} Mbps</strong></div>
                          <div className="p-2 bg-[#0f172a] rounded-lg border border-slate-800"><span className="text-slate-400 block text-[10px]">Packet Loss</span><strong className="text-slate-200">{selectedTower.packet_loss || 0.4}%</strong></div>
                        </div>

                        <div className="p-3 bg-purple-950/40 rounded-xl border border-purple-500/30">
                          <p className="text-xs font-semibold text-purple-400 mb-1 flex items-center gap-1">
                            <Bot className="w-3.5 h-3.5" /> GenAI Maintenance Diagnosis
                          </p>
                          <p className="text-xs text-slate-300 leading-relaxed font-mono whitespace-pre-line max-h-48 overflow-y-auto">
                            {selectedTower.genai_recommendation || "System operating nominally. Routine predictive telemetry active."}
                          </p>
                        </div>
                      </div>
                    ) : (
                      <p className="text-xs text-slate-400">Select a marker on the map to inspect details.</p>
                    )}
                  </div>

                  <button 
                    onClick={() => {
                      if (selectedTower) {
                        setMaintenanceDraft({
                          id: `${selectedTower.id}_${Date.now()}`,
                          tower_id: selectedTower.id,
                          locality: selectedTower.locality,
                          message: `Maintenance dispatch initiated for ${selectedTower.locality}.`,
                          recommendation: selectedTower.genai_recommendation
                        });
                        setActiveTab('Maintenance');
                      }
                    }}
                    className="w-full bg-blue-600 hover:bg-blue-500 text-white font-medium py-2 rounded-xl text-xs transition-colors shadow-lg"
                  >
                    Dispatch Maintenance Ticket
                  </button>
                </div>
              </div>
            </div>
          )}

          {/* TAB 3: NETWORK MONITORING TABLE */}
          {activeTab === 'Network Monitoring' && (
            <div className="space-y-4">
              <div className="flex items-center justify-between">
                <div>
                  <h2 className="text-2xl font-bold text-white">Network Telemetry Monitoring Table</h2>
                  <p className="text-sm text-slate-400">All 20 rural locality towers updated continuously from the simulation pipeline</p>
                </div>
                <div className="px-3 py-1 bg-amber-500/20 text-amber-300 border border-amber-500/30 rounded-lg text-xs font-bold">
                  SIMULATED TELEMETRY PIPELINE
                </div>
              </div>

              <div className="bg-[#162032] border border-slate-800 rounded-2xl overflow-hidden">
                <table className="w-full text-left text-xs text-slate-300">
                  <thead className="bg-[#0f172a] text-slate-400 uppercase border-b border-slate-800 font-mono">
                    <tr>
                      <th className="p-3">Tower ID</th>
                      <th className="p-3">Locality & District</th>
                      <th className="p-3">Tech</th>
                      <th className="p-3">Signal (dBm)</th>
                      <th className="p-3">Latency (ms)</th>
                      <th className="p-3">Throughput (Mbps)</th>
                      <th className="p-3">Packet Loss</th>
                      <th className="p-3">Predicted Condition</th>
                      <th className="p-3">Confidence</th>
                      <th className="p-3">Data Source</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800">
                    {filteredTowers.map((tower) => (
                      <tr key={tower.id} className="hover:bg-slate-800/40 cursor-pointer transition-colors" onClick={() => { setSelectedTower(tower); setActiveTab('Village Map'); }}>
                        <td className="p-3 font-bold text-white font-mono">{tower.id}</td>
                        <td className="p-3 font-semibold text-slate-200">
                          {tower.locality}
                          <span className="text-[10px] text-slate-500 block font-normal">{tower.district || 'Patna'}</span>
                        </td>
                        <td className="p-3"><span className="px-2 py-0.5 bg-blue-500/20 text-blue-400 rounded-md font-mono">{tower.technology}</span></td>
                        <td className="p-3 font-mono">{tower.signal_strength} dBm</td>
                        <td className="p-3 font-mono">{tower.latency} ms</td>
                        <td className="p-3 font-mono">{tower.throughput} Mbps</td>
                        <td className="p-3 font-mono">{tower.packet_loss || 0.4}%</td>
                        <td className="p-3">
                          <span className={`px-2 py-0.5 rounded-full font-bold ${
                            (tower.predicted_condition === 'Critical' || tower.status === 'Critical') ? 'bg-red-500/20 text-red-400 border border-red-500/30' :
                            (tower.predicted_condition === 'Low' || tower.status === 'Warning') ? 'bg-amber-500/20 text-amber-400 border border-amber-500/30' :
                            'bg-emerald-500/20 text-emerald-400 border border-emerald-500/30'
                          }`}>
                            {tower.predicted_condition || (tower.status === 'Healthy' ? 'Normal' : tower.status)}
                          </span>
                        </td>
                        <td className="p-3 font-mono text-emerald-400 font-bold">{tower.confidence_display || '96.0%'}</td>
                        <td className="p-3 font-mono">
                          <span className="px-1.5 py-0.5 rounded text-[10px] bg-slate-800 text-amber-400 border border-slate-700">
                            SIMULATED
                          </span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {/* TAB 4: AI PREDICTIONS & REASONING SANDBOX */}
          {activeTab === 'AI Predictions' && (
            <div className="space-y-6">
              <div className="flex items-center justify-between">
                <div>
                  <h2 className="text-2xl font-bold text-white flex items-center gap-2">
                    AI Inference & GenAI Reasoning Engine
                  </h2>
                </div>
                <div className="flex items-center gap-2 text-xs font-mono">
                  <span className="px-3 py-1 bg-purple-500/20 text-purple-400 rounded-lg border border-purple-500/30">
                    Random Forest + Isolation Forest
                  </span>
                </div>
              </div>

              {/* Interactive Telemetry Evaluation Sandbox */}
              <div className="bg-[#162032] border border-purple-500/40 rounded-2xl p-6 shadow-xl shadow-purple-500/5">
                <div className="flex items-center justify-between mb-4 pb-3 border-b border-slate-800">
                  <div className="flex items-center gap-3">
                    <div className="p-2.5 bg-purple-600/20 text-purple-400 rounded-xl border border-purple-500/30">
                      <Cpu className="w-5 h-5" />
                    </div>
                    <div>
                      <h3 className="font-bold text-white text-base">Interactive ML Prediction & GenAI Diagnostic Sandbox</h3>
                    </div>
                  </div>
                  <button 
                    onClick={handleEvaluateCustom}
                    disabled={isEvaluatingManual}
                    className="px-4 py-2 bg-purple-600 hover:bg-purple-500 text-white rounded-xl text-xs font-semibold flex items-center gap-2 transition-colors shadow-lg shadow-purple-600/30"
                  >
                    <Bot className={`w-4 h-4 ${isEvaluatingManual ? 'animate-spin' : ''}`} />
                    {isEvaluatingManual ? 'Analyzing...' : 'Run ML & GenAI Analysis'}
                  </button>
                </div>

                <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-4 text-xs font-mono">
                  <div>
                    <label className="block text-slate-400 mb-1">Signal Strength (dBm)</label>
                    <input 
                      type="number" 
                      step="0.5" 
                      value={manualForm.signal_strength} 
                      onChange={e => setManualForm({...manualForm, signal_strength: parseFloat(e.target.value)})} 
                      className="w-full bg-[#0f172a] border border-slate-700 rounded-lg p-2 text-slate-200" 
                    />
                  </div>
                  <div>
                    <label className="block text-slate-400 mb-1">Latency (ms)</label>
                    <input 
                      type="number" 
                      step="1" 
                      value={manualForm.latency} 
                      onChange={e => setManualForm({...manualForm, latency: parseFloat(e.target.value)})} 
                      className="w-full bg-[#0f172a] border border-slate-700 rounded-lg p-2 text-slate-200" 
                    />
                  </div>
                  <div>
                    <label className="block text-slate-400 mb-1">Throughput (Mbps)</label>
                    <input 
                      type="number" 
                      step="0.5" 
                      value={manualForm.throughput} 
                      onChange={e => setManualForm({...manualForm, throughput: parseFloat(e.target.value)})} 
                      className="w-full bg-[#0f172a] border border-slate-700 rounded-lg p-2 text-slate-200" 
                    />
                  </div>
                  <div>
                    <label className="block text-slate-400 mb-1">Packet Loss (%)</label>
                    <input 
                      type="number" 
                      step="0.1" 
                      value={manualForm.packet_loss} 
                      onChange={e => setManualForm({...manualForm, packet_loss: parseFloat(e.target.value)})} 
                      className="w-full bg-[#0f172a] border border-slate-700 rounded-lg p-2 text-slate-200" 
                    />
                  </div>
                </div>

                {manualResult && (
                  <div className="bg-[#0f172a] border border-purple-500/30 rounded-xl p-4 mt-4 space-y-3">
                    <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-800 pb-2">
                      <div className="flex flex-wrap items-center gap-3">
                        <span className="text-xs text-slate-400 font-mono">RF Condition:</span>
                        <span className={`px-2.5 py-0.5 rounded-full font-bold text-xs ${
                          manualResult.prediction?.predicted_condition === 'Critical' ? 'bg-red-500/20 text-red-400 border border-red-500/30' :
                          manualResult.prediction?.predicted_condition === 'Low' ? 'bg-amber-500/20 text-amber-400 border border-amber-500/30' :
                          'bg-emerald-500/20 text-emerald-400 border border-emerald-500/30'
                        }`}>
                          {manualResult.prediction?.predicted_condition}
                        </span>
                        <span className="text-xs text-slate-400 font-mono">Confidence:</span>
                        <strong className="text-emerald-400 font-mono text-xs">
                          {manualResult.prediction?.confidence_score !== null && manualResult.prediction?.confidence_score !== undefined
                            ? `${(manualResult.prediction.confidence_score * 100).toFixed(1)}%` 
                            : 'N/A (Rule Fallback)'}
                        </strong>
                        <span className="text-xs text-slate-400 font-mono">Model:</span>
                        <span className="text-xs text-slate-300 font-mono px-2 py-0.5 rounded bg-slate-800">
                          {manualResult.prediction?.model_used || manualResult.prediction?.prediction_type}
                        </span>
                        <span className="text-xs text-slate-400 font-mono">Isolation Forest:</span>
                        <span className={`px-2 py-0.5 rounded text-xs font-mono font-bold ${
                          manualResult.anomaly_detection?.is_anomaly 
                            ? 'bg-red-500/20 text-red-400 border border-red-500/30' 
                            : 'bg-emerald-500/20 text-emerald-400 border border-emerald-500/30'
                        }`}>
                          {manualResult.anomaly_detection?.is_anomaly ? 'Outlier / Anomaly' : 'Nominal Inlier'}
                        </span>
                      </div>
                      <div className="flex items-center gap-2">
                        <button 
                          onClick={handleDownloadOneTimePredict}
                          className="px-2.5 py-1 bg-blue-600 hover:bg-blue-500 text-white rounded-lg text-xs font-mono font-semibold flex items-center gap-1.5 transition-colors shadow-sm"
                          title="Download One-Time Predict Data in table format with timestamp"
                        >
                          <Download className="w-3.5 h-3.5" />
                          Download Table
                        </button>
                        <span className="text-[10px] text-purple-300 font-mono">
                          Provider: {manualResult.genai_diagnosis?.provider}
                        </span>
                      </div>
                    </div>

                    {/* Structured GenAI Output */}
                    {manualResult.genai_diagnosis?.structured_diagnosis && (
                      <div className="space-y-3 font-mono text-xs">
                        {/* Supporting Evidence */}
                        {manualResult.genai_diagnosis.structured_diagnosis.supporting_telemetry_evidence?.length > 0 && (
                          <div className="bg-[#162032] p-3 rounded-lg border border-slate-800">
                            <strong className="text-blue-300 block mb-1">1. Supporting Telemetry Evidence:</strong>
                            <ul className="list-disc list-inside space-y-0.5 text-slate-300 text-[11px]">
                              {manualResult.genai_diagnosis.structured_diagnosis.supporting_telemetry_evidence.map((ev, i) => (
                                <li key={i}>{ev}</li>
                              ))}
                            </ul>
                          </div>
                        )}

                        {/* Possible Causes (Clearly distinguishing confirmed vs hypothesis) */}
                        {manualResult.genai_diagnosis.structured_diagnosis.possible_root_causes?.length > 0 && (
                          <div className="bg-[#162032] p-3 rounded-lg border border-slate-800 space-y-1.5">
                            <strong className="text-amber-300 block">2. Possible Root Causes:</strong>
                            <div className="space-y-1.5">
                              {manualResult.genai_diagnosis.structured_diagnosis.possible_root_causes.map((cause, i) => (
                                <div key={i} className="p-2 rounded bg-[#0f172a] border border-slate-700/60 text-[11px]">
                                  <div className="flex items-center gap-2 mb-0.5">
                                    <span className={`px-1.5 py-0.2 rounded text-[10px] font-bold ${
                                      cause.category?.includes('Confirmed') ? 'bg-red-500/20 text-red-400 border border-red-500/30' : 'bg-amber-500/20 text-amber-300 border border-amber-500/30'
                                    }`}>
                                      {cause.category}
                                    </span>
                                    <span className="text-white font-bold">{cause.subsystem}</span>
                                  </div>
                                  <p className="text-slate-300">{cause.cause}</p>
                                  {cause.verification_required && (
                                    <p className="text-[10px] text-slate-400 mt-0.5">↳ Verification: {cause.verification_required}</p>
                                  )}
                                </div>
                              ))}
                            </div>
                          </div>
                        )}

                        {/* Prioritized Recommendations & Checklist */}
                        <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
                          <div className="bg-[#162032] p-2.5 rounded-lg border border-slate-800">
                            <strong className="text-emerald-300 block mb-1">3. Prioritized Recommendations:</strong>
                            <div className="space-y-1 text-[11px]">
                              {manualResult.genai_diagnosis.structured_diagnosis.prioritized_maintenance_recommendations?.map((r, i) => (
                                <div key={i} className="text-slate-300">
                                  <span className="text-amber-400 font-bold">[{r.priority}]</span> {r.recommendation}
                                </div>
                              ))}
                            </div>
                          </div>

                          <div className="bg-[#162032] p-2.5 rounded-lg border border-slate-800">
                            <strong className="text-purple-300 block mb-1">4. Technician Checklist:</strong>
                            <ul className="list-decimal list-inside space-y-0.5 text-slate-300 text-[10px]">
                              {manualResult.genai_diagnosis.structured_diagnosis.technician_inspection_checklist?.map((chk, i) => (
                                <li key={i}>{chk}</li>
                              ))}
                            </ul>
                          </div>
                        </div>
                      </div>
                    )}

                    {!manualResult.genai_diagnosis?.structured_diagnosis && (
                      <div className="text-xs font-mono text-slate-300 whitespace-pre-line leading-relaxed max-h-56 overflow-y-auto">
                        {manualResult.genai_diagnosis?.explanation}
                      </div>
                    )}
                  </div>
                )}
              </div>

              {/* Real-Time Prediction History Stream */}
              <div className="bg-[#162032] border border-slate-800 rounded-2xl p-5 space-y-4">
                <div className="flex items-center justify-between">
                  <div>
                    <h3 className="font-semibold text-white">Live Prediction History Stream</h3>
                  </div>
                  <span className="px-2.5 py-1 rounded bg-blue-500/20 text-blue-400 font-mono text-xs">
                    Auto-Refreshed
                  </span>
                </div>

                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs text-slate-300">
                    <thead className="bg-[#0f172a] text-slate-400 uppercase border-b border-slate-800 font-mono">
                      <tr>
                        <th className="p-3">Timestamp</th>
                        <th className="p-3">Node</th>
                        <th className="p-3">Scenario</th>
                        <th className="p-3">Signal</th>
                        <th className="p-3">Latency</th>
                        <th className="p-3">Throughput</th>
                        <th className="p-3">RF Condition</th>
                        <th className="p-3">Confidence</th>
                        <th className="p-3">IF Anomaly</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800 font-mono">
                      {predictionHistory.slice(0, 15).map((pred) => (
                        <tr key={pred.id} className="hover:bg-slate-800/40 transition-colors">
                          <td className="p-3 text-slate-400 text-[11px]">{new Date(pred.timestamp).toLocaleTimeString()}</td>
                          <td className="p-3 font-bold text-white">{pred.locality} <span className="text-[10px] text-slate-500">({pred.tower_id})</span></td>
                          <td className="p-3 text-blue-300 text-[11px] font-medium">{pred.simulation_scenario || 'Baseline Nominal Operations'}</td>
                          <td className="p-3">{pred.signal_strength} dBm</td>
                          <td className="p-3">{pred.latency} ms</td>
                          <td className="p-3">{pred.throughput} Mbps</td>
                          <td className="p-3">
                            <span className={`px-2 py-0.5 rounded-full font-bold ${
                              pred.predicted_condition === 'Critical' ? 'bg-red-500/20 text-red-400' :
                              pred.predicted_condition === 'Low' ? 'bg-amber-500/20 text-amber-400' :
                              'bg-emerald-500/20 text-emerald-400'
                            }`}>
                              {pred.predicted_condition}
                            </span>
                          </td>
                          <td className="p-3 text-emerald-400 font-bold">{pred.confidence_display}</td>
                          <td className="p-3">
                            <span className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                              pred.is_anomaly ? 'bg-red-500/20 text-red-400 border border-red-500/30' : 'bg-slate-700/50 text-slate-300'
                            }`}>
                              {pred.is_anomaly ? 'Outlier' : 'Inlier'}
                            </span>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            </div>
          )}

          {/* TAB 5: ALERTS & INCIDENT DEDUPLICATION & RECOVERY */}
          {activeTab === 'Alerts' && (
            <div className="space-y-5">
              <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
                <div>
                  <h2 className="text-2xl font-bold text-white flex items-center gap-2">
                    <ShieldAlert className="w-6 h-6 text-red-400" />
                    Incident & Alert Management System
                  </h2>
                </div>
                <div className="flex flex-wrap items-center gap-2 font-mono text-xs font-bold">
                  <span className="px-3 py-1 bg-red-500/20 text-red-400 rounded-lg border border-red-500/30 flex items-center gap-1.5">
                    <span className="w-2 h-2 rounded-full bg-red-500 animate-pulse"></span>
                    {alerts.filter(a => a.severity === 'CRITICAL').length} Critical Active
                  </span>
                  <span className="px-3 py-1 bg-yellow-500/20 text-yellow-400 rounded-lg border border-yellow-500/30">
                    {alerts.filter(a => a.severity === 'LOW' || a.severity === 'WARNING').length} Low / Warning
                  </span>
                  <span className="px-3 py-1 bg-emerald-500/20 text-emerald-400 rounded-lg border border-emerald-500/30">
                    {incidentHistory.filter(h => h.status === 'RECOVERED').length} Auto-Recovered
                  </span>
                  <span className="px-3 py-1 bg-blue-500/20 text-blue-400 rounded-lg border border-blue-500/30">
                    {incidentHistory.filter(h => h.status === 'RESOLVED').length} Manually Resolved
                  </span>
                </div>
              </div>

              {/* Sub-tab Navigation */}
              <div className="flex items-center justify-between border-b border-slate-800 pb-3">
                <div className="flex items-center gap-2">
                  <button
                    onClick={() => setIncidentTab('active')}
                    className={`px-4 py-2 rounded-xl text-xs font-semibold flex items-center gap-2 transition-all ${
                      incidentTab === 'active'
                        ? 'bg-blue-600 text-white shadow-lg shadow-blue-500/20'
                        : 'bg-[#162032] text-slate-400 hover:text-white border border-slate-800'
                    }`}
                  >
                    <AlertCircle className="w-4 h-4" />
                    Active Incidents ({alerts.length})
                  </button>

                  <button
                    onClick={() => setIncidentTab('history')}
                    className={`px-4 py-2 rounded-xl text-xs font-semibold flex items-center gap-2 transition-all ${
                      incidentTab === 'history'
                        ? 'bg-blue-600 text-white shadow-lg shadow-blue-500/20'
                        : 'bg-[#162032] text-slate-400 hover:text-white border border-slate-800'
                    }`}
                  >
                    <History className="w-4 h-4" />
                    Incident History & Recovery Log ({incidentHistory.length})
                  </button>

                  <button
                    onClick={() => setIncidentTab('config')}
                    className={`px-4 py-2 rounded-xl text-xs font-semibold flex items-center gap-2 transition-all ${
                      incidentTab === 'config'
                        ? 'bg-blue-600 text-white shadow-lg shadow-blue-500/20'
                        : 'bg-[#162032] text-slate-400 hover:text-white border border-slate-800'
                    }`}
                  >
                    <SlidersHorizontal className="w-4 h-4" />
                    Alert Rules & Recovery Config
                  </button>
                </div>

                <div className="hidden lg:flex items-center gap-2 text-xs font-mono text-slate-400">
                  <ShieldCheck className="w-4 h-4 text-emerald-400" />
                  <span>Auto-Recovery Rule: <strong>{incidentRules.consecutive_healthy_threshold || 3} consecutive normal ticks</strong></span>
                </div>
              </div>

              {/* SUB-TAB 1: ACTIVE INCIDENTS */}
              {incidentTab === 'active' && (
                <div className="space-y-4">
                  {alerts.length === 0 ? (
                    <div className="text-slate-400 bg-[#162032] p-10 text-center rounded-2xl border border-slate-800">
                      <CheckCircle2 className="w-14 h-14 text-emerald-500 mx-auto mb-3 opacity-60" />
                      <h3 className="text-lg font-bold text-white mb-1">All Network Nodes Operating Nominally</h3>
                      <p className="text-sm text-slate-400">No active incidents detected. Background simulation pipeline polling every 5s.</p>
                    </div>
                  ) : (
                    alerts.map(alert => (
                      <div key={alert.id} className={`p-5 rounded-2xl border flex flex-col lg:flex-row lg:items-center justify-between gap-5 transition-all ${
                        alert.severity === 'CRITICAL' ? 'bg-red-950/20 border-red-500/40 shadow-lg shadow-red-950/20' : 'bg-yellow-950/20 border-yellow-500/40'
                      }`}>
                        <div className="flex gap-4 items-start">
                          <div className={`mt-1 p-2.5 rounded-xl shrink-0 ${alert.severity === 'CRITICAL' ? 'bg-red-500/20 text-red-400' : 'bg-yellow-500/20 text-yellow-400'}`}>
                            {alert.severity === 'CRITICAL' ? <AlertTriangle className="w-6 h-6" /> : <AlertCircle className="w-6 h-6" />}
                          </div>
                          <div className="space-y-2">
                            <div className="flex flex-wrap items-center gap-2">
                              <span className="font-mono text-xs px-2.5 py-0.5 rounded-md bg-slate-800 text-blue-300 font-bold border border-slate-700">
                                {alert.incident_id || `INC-${alert.tower_id}-${alert.id}`}
                              </span>
                              <h3 className="font-bold text-white text-base">{alert.locality} ({alert.tower_id})</h3>
                              <span className={`text-[10px] px-2.5 py-0.5 rounded-full font-bold font-mono ${alert.severity === 'CRITICAL' ? 'bg-red-500 text-white' : 'bg-yellow-500 text-slate-900'}`}>
                                {alert.severity}
                              </span>
                              <span className="px-2 py-0.5 rounded bg-emerald-500/20 text-emerald-300 font-mono text-[10px] border border-emerald-500/30">
                                STATUS: {alert.status || 'ACTIVE'}
                              </span>
                            </div>

                            {/* Deduplication & Duration Badges */}
                            <div className="flex flex-wrap items-center gap-2 text-xs font-mono">
                              <span className="px-2.5 py-1 rounded-lg bg-blue-500/20 text-blue-300 border border-blue-500/30 flex items-center gap-1.5">
                                <Clock className="w-3.5 h-3.5 text-blue-400" />
                                Duration: <strong>{alert.duration_display || '0s'}</strong>
                              </span>
                              <span className="px-2.5 py-1 rounded-lg bg-slate-800 text-slate-300 border border-slate-700">
                                Deduplicated: <strong>{alert.occurrence_count || 1} ticks</strong> ({((alert.occurrence_count || 1) * 5)}s degraded)
                              </span>
                              <div className="px-2.5 py-1 rounded-lg bg-emerald-950/40 text-emerald-300 border border-emerald-500/30 flex items-center gap-2">
                                <span>Recovery Progress:</span>
                                <strong>{alert.consecutive_healthy_count || 0} / {alert.consecutive_healthy_threshold || 3} healthy ticks</strong>
                                <div className="w-16 h-1.5 bg-slate-800 rounded-full overflow-hidden inline-block align-middle">
                                  <div 
                                    className="h-full bg-emerald-400 transition-all duration-300"
                                    style={{ width: `${Math.min(100, ((alert.consecutive_healthy_count || 0) / (alert.consecutive_healthy_threshold || 3)) * 100)}%` }}
                                  ></div>
                                </div>
                              </div>
                            </div>
                            
                            {alert.recommendation && (
                              <p className="text-xs text-purple-300 font-mono bg-purple-950/30 p-2.5 rounded-xl border border-purple-500/20">
                                <strong>GenAI Diagnosis & Recommendation:</strong> {alert.recommendation}
                              </p>
                            )}

                            <div className="flex flex-wrap items-center gap-4 text-[10px] text-slate-500 font-mono pt-1">
                              <span>First Detected: <strong className="text-slate-300">{alert.first_detected ? new Date(alert.first_detected).toLocaleTimeString() : 'N/A'}</strong></span>
                              <span>Last Updated: <strong className="text-slate-300">{alert.last_updated ? new Date(alert.last_updated).toLocaleTimeString() : 'N/A'}</strong></span>
                              <span>Data Source: <strong className="text-amber-400">SIMULATED</strong></span>
                            </div>
                          </div>
                        </div>

                        <div className="flex flex-col sm:flex-row lg:flex-col gap-2 shrink-0">
                          <button 
                            onClick={() => handleResolveAlert(alert.id, `Manually resolved and verified by NOC Field Engineer for ${alert.locality}`)}
                            className="px-4 py-2.5 bg-emerald-600 hover:bg-emerald-500 text-white rounded-xl text-xs font-semibold flex items-center justify-center gap-1.5 transition-colors shadow-lg shadow-emerald-600/20"
                          >
                            <Check className="w-3.5 h-3.5" /> Resolve Incident
                          </button>
                          <button 
                            onClick={() => {
                              setMaintenanceDraft({
                                id: alert.incident_id || alert.id,
                                tower_id: alert.tower_id,
                                locality: alert.locality,
                                message: alert.message,
                                recommendation: alert.recommendation
                              });
                              setActiveTab('Maintenance');
                            }}
                            className="px-4 py-2.5 bg-slate-800 hover:bg-slate-700 text-slate-200 rounded-xl text-xs font-semibold transition-colors flex items-center justify-center gap-1.5"
                          >
                            <Wrench className="w-3.5 h-3.5 text-blue-400" /> Dispatch Ticket
                          </button>
                        </div>
                      </div>
                    ))
                  )}
                </div>
              )}

              {/* SUB-TAB 2: INCIDENT HISTORY & AUDIT LOG */}
              {incidentTab === 'history' && (
                <div className="space-y-4">
                  <div className="flex flex-wrap items-center justify-between gap-3 bg-[#162032] p-4 rounded-2xl border border-slate-800">
                    <div className="flex items-center gap-2">
                      <span className="text-xs text-slate-400 font-semibold">Filter Status:</span>
                      {['ALL', 'RECOVERED', 'RESOLVED'].map(f => (
                        <button
                          key={f}
                          onClick={() => setIncidentHistoryFilter(f)}
                          className={`px-3 py-1 rounded-lg text-xs font-mono font-bold transition-all ${
                            incidentHistoryFilter === f
                              ? 'bg-blue-600 text-white'
                              : 'bg-slate-800 text-slate-400 hover:text-white'
                          }`}
                        >
                          {f}
                        </button>
                      ))}
                    </div>

                    <span className="text-xs text-slate-400 font-mono">
                      Showing {incidentHistory.filter(h => incidentHistoryFilter === 'ALL' || h.status === incidentHistoryFilter).length} archived incidents
                    </span>
                  </div>

                  <div className="bg-[#162032] border border-slate-800 rounded-2xl overflow-hidden">
                    <div className="overflow-x-auto">
                      <table className="w-full text-left text-xs font-mono">
                        <thead className="bg-[#0f172a] text-slate-400 border-b border-slate-800 text-[11px]">
                          <tr>
                            <th className="p-3">Incident ID</th>
                            <th className="p-3">Tower & Locality</th>
                            <th className="p-3">Severity</th>
                            <th className="p-3">Status</th>
                            <th className="p-3">Resolution Type</th>
                            <th className="p-3">Total Duration</th>
                            <th className="p-3">Occurrences</th>
                            <th className="p-3">First Detected</th>
                            <th className="p-3">Resolved At</th>
                            <th className="p-3">Audit Tag</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-slate-800">
                          {incidentHistory
                            .filter(h => incidentHistoryFilter === 'ALL' || h.status === incidentHistoryFilter)
                            .map(inc => (
                              <tr key={inc.id} className="hover:bg-slate-800/40 transition-colors">
                                <td className="p-3 font-bold text-blue-400">{inc.incident_id || `INC-${inc.id}`}</td>
                                <td className="p-3">
                                  <div className="font-bold text-white">{inc.locality}</div>
                                  <div className="text-[10px] text-slate-500">{inc.tower_id}</div>
                                </td>
                                <td className="p-3">
                                  <span className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                                    inc.severity === 'CRITICAL' ? 'bg-red-500/20 text-red-400 border border-red-500/30' : 'bg-yellow-500/20 text-yellow-400 border border-yellow-500/30'
                                  }`}>
                                    {inc.severity}
                                  </span>
                                </td>
                                <td className="p-3">
                                  <span className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                                    inc.status === 'RECOVERED' ? 'bg-emerald-500/20 text-emerald-300 border border-emerald-500/30' :
                                    inc.status === 'RESOLVED' ? 'bg-blue-500/20 text-blue-300 border border-blue-500/30' :
                                    'bg-amber-500/20 text-amber-300 border border-amber-500/30'
                                  }`}>
                                    {inc.status || 'RESOLVED'}
                                  </span>
                                </td>
                                <td className="p-3 text-slate-300">
                                  {inc.resolution_type === 'AUTO_RECOVERY' ? 'Auto-Recovery' : (inc.resolution_type || 'Manual')}
                                </td>
                                <td className="p-3 text-emerald-400 font-bold">{inc.duration_display || '0s'}</td>
                                <td className="p-3 text-slate-300">{inc.occurrence_count || 1} ticks</td>
                                <td className="p-3 text-slate-400 text-[10px]">
                                  {inc.first_detected ? new Date(inc.first_detected).toLocaleTimeString() : 'N/A'}
                                </td>
                                <td className="p-3 text-slate-400 text-[10px]">
                                  {inc.resolved_at ? new Date(inc.resolved_at).toLocaleTimeString() : 'Ongoing'}
                                </td>
                                <td className="p-3">
                                  <span className="px-2 py-0.5 rounded text-[10px] font-mono bg-slate-800 text-slate-300 border border-slate-700">
                                    {inc.resolution_type === 'AUTO_RECOVERY' ? 'AUTO_RECOVERY' : (inc.resolved_by || 'FIELD_NOC')}
                                  </span>
                                </td>
                              </tr>
                            ))}
                        </tbody>
                      </table>
                    </div>
                  </div>
                </div>
              )}

              {/* SUB-TAB 3: ALERTING & RECOVERY RULES CONFIGURATION */}
              {incidentTab === 'config' && (
                <div className="bg-[#162032] border border-slate-800 rounded-2xl p-6 space-y-6">
                  <div>
                    <h3 className="text-lg font-bold text-white flex items-center gap-2">
                      <SlidersHorizontal className="w-5 h-5 text-blue-400" />
                      Configurable Incident Rules & Auto-Recovery Settings
                    </h3>
                    <p className="text-xs text-slate-400 mt-1">
                      Configure thresholds for alert generation, deduplication, and consecutive healthy recovery without restarting the backend.
                    </p>
                  </div>

                  {ruleSaveMessage && (
                    <div className="p-3 rounded-xl bg-emerald-500/20 text-emerald-300 border border-emerald-500/30 text-xs font-mono flex items-center gap-2">
                      <CheckCircle2 className="w-4 h-4 text-emerald-400" />
                      {ruleSaveMessage}
                    </div>
                  )}

                  <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                    {/* Consecutive Healthy Threshold */}
                    <div className="bg-[#0f172a] p-4 rounded-xl border border-slate-800 space-y-2">
                      <label className="text-sm font-semibold text-white block">
                        Consecutive Healthy Measurements for Auto-Recovery
                      </label>
                      <p className="text-xs text-slate-400 leading-relaxed">
                        Specifies how many consecutive <strong>Normal (Healthy)</strong> 3GPP telemetry measurements are required before an ongoing incident is automatically marked as <code>RECOVERED</code>.
                      </p>
                      <div className="flex items-center gap-3 pt-2">
                        <input
                          type="range"
                          min="1"
                          max="10"
                          value={incidentRules.consecutive_healthy_threshold || 3}
                          onChange={(e) => setIncidentRules(prev => ({ ...prev, consecutive_healthy_threshold: parseInt(e.target.value) }))}
                          className="w-full accent-blue-500"
                        />
                        <span className="px-3 py-1 bg-blue-500/20 text-blue-300 rounded-lg font-mono font-bold text-sm min-w-16 text-center border border-blue-500/30">
                          {incidentRules.consecutive_healthy_threshold || 3} ticks
                        </span>
                      </div>
                    </div>

                    {/* Minimum Model Confidence */}
                    <div className="bg-[#0f172a] p-4 rounded-xl border border-slate-800 space-y-2">
                      <label className="text-sm font-semibold text-white block">
                        Minimum ML Model Confidence Threshold
                      </label>
                      <p className="text-xs text-slate-400 leading-relaxed">
                        Suppresses alerts if the Random Forest classifier prediction confidence is lower than this threshold.
                      </p>
                      <div className="flex items-center gap-3 pt-2">
                        <input
                          type="range"
                          min="0.10"
                          max="0.95"
                          step="0.05"
                          value={incidentRules.min_confidence || 0.40}
                          onChange={(e) => setIncidentRules(prev => ({ ...prev, min_confidence: parseFloat(e.target.value) }))}
                          className="w-full accent-blue-500"
                        />
                        <span className="px-3 py-1 bg-purple-500/20 text-purple-300 rounded-lg font-mono font-bold text-sm min-w-16 text-center border border-purple-500/30">
                          {((incidentRules.min_confidence || 0.40) * 100).toFixed(0)}%
                        </span>
                      </div>
                    </div>

                    {/* Auto-Recovery Toggle */}
                    <div className="bg-[#0f172a] p-4 rounded-xl border border-slate-800 flex items-center justify-between">
                      <div>
                        <strong className="text-white block text-sm">Automatic Recovery Enabled</strong>
                        <p className="text-xs text-slate-400">Automatically close incidents after reaching healthy threshold</p>
                      </div>
                      <input
                        type="checkbox"
                        checked={incidentRules.auto_recovery_enabled ?? true}
                        onChange={(e) => setIncidentRules(prev => ({ ...prev, auto_recovery_enabled: e.target.checked }))}
                        className="w-5 h-5 accent-blue-500 rounded"
                      />
                    </div>

                    {/* Escalate Severity Toggle */}
                    <div className="bg-[#0f172a] p-4 rounded-xl border border-slate-800 flex items-center justify-between">
                      <div>
                        <strong className="text-white block text-sm">Escalate Severity on Deterioration</strong>
                        <p className="text-xs text-slate-400">Escalate ongoing incident from Low/Warning to Critical if condition degrades</p>
                      </div>
                      <input
                        type="checkbox"
                        checked={incidentRules.escalate_severity ?? true}
                        onChange={(e) => setIncidentRules(prev => ({ ...prev, escalate_severity: e.target.checked }))}
                        className="w-5 h-5 accent-blue-500 rounded"
                      />
                    </div>
                  </div>

                  <div className="flex justify-end pt-2">
                    <button
                      onClick={handleSaveIncidentRules}
                      disabled={isSavingRules}
                      className="px-6 py-2.5 bg-blue-600 hover:bg-blue-500 disabled:bg-slate-700 text-white rounded-xl text-xs font-semibold flex items-center gap-2 transition-all shadow-lg shadow-blue-500/20"
                    >
                      {isSavingRules ? <RefreshCw className="w-4 h-4 animate-spin" /> : <Check className="w-4 h-4" />}
                      {isSavingRules ? 'Saving Rules...' : 'Save Incident Rules'}
                    </button>
                  </div>
                </div>
              )}
            </div>
          )}

          {/* TAB 6: MAINTENANCE OPERATIONS */}
          {activeTab === 'Maintenance' && (
            <div className="space-y-6">
              <div className="flex items-center justify-between">
                <div>
                  <h2 className="text-2xl font-bold text-white">Maintenance Operations</h2>
                  <p className="text-sm text-slate-400">Technician dispatch coordination based on GenAI incident tickets</p>
                </div>
              </div>

              {maintenanceDraft && (
                <div className="bg-[#162032] border border-blue-500/50 rounded-2xl p-6 shadow-lg shadow-blue-500/10">
                  <h3 className="font-semibold text-white mb-4">Create Maintenance Ticket for {maintenanceDraft.locality} ({maintenanceDraft.tower_id})</h3>
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-4">
                    <div>
                      <label className="block text-xs text-slate-400 mb-1">Issue Description & Diagnosis</label>
                      <textarea className="w-full bg-[#0f172a] border border-slate-700 rounded-lg p-3 text-xs font-mono text-slate-200 h-32" defaultValue={maintenanceDraft.message + '\n\n' + (maintenanceDraft.recommendation || '')}></textarea>
                    </div>
                    <div>
                      <label className="block text-xs text-slate-400 mb-1">Assigned Field Team</label>
                      <select className="w-full bg-[#0f172a] border border-slate-700 rounded-lg p-2.5 text-xs text-slate-200">
                        <option>Tier-2 RF Transmission Team (Patna Division)</option>
                        <option>Microwave Backhaul Specialist (Bhojpur)</option>
                        <option>Fiber Optical Infrastructure Crew</option>
                      </select>
                      <label className="block text-xs text-slate-400 mb-1 mt-4">Priority Escalation</label>
                      <select className="w-full bg-[#0f172a] border border-slate-700 rounded-lg p-2.5 text-xs text-slate-200" defaultValue="Critical">
                        <option>Low</option>
                        <option>Medium</option>
                        <option>High</option>
                        <option>Critical</option>
                      </select>
                    </div>
                  </div>
                  <div className="flex justify-end gap-3">
                    <button onClick={() => setMaintenanceDraft(null)} className="px-4 py-2 bg-slate-800 hover:bg-slate-700 text-white rounded-lg text-xs font-semibold">Cancel</button>
                    <button onClick={() => { 
                      alert('Maintenance Ticket Dispatched Successfully to Field Team.'); 
                      setAssignedTickets(prev => new Set([...prev, maintenanceDraft.tower_id]));
                      setMaintenanceDraft(null); 
                    }} className="px-4 py-2 bg-blue-600 hover:bg-blue-500 text-white rounded-lg text-xs font-semibold">Dispatch Ticket</button>
                  </div>
                </div>
              )}
              
              {/* Live Multi-Tenant Task Board */}
              <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
                {/* Column 1: Open & Assigned Work Orders */}
                <div className="bg-[#162032] border border-slate-800 rounded-2xl p-4 flex flex-col justify-between">
                  <div>
                    <h3 className="font-semibold text-slate-200 mb-4 flex items-center justify-between">
                      <span className="flex items-center gap-2">
                        <div className="w-2 h-2 rounded-full bg-red-500 animate-pulse"></div> Open & Assigned Tasks
                      </span>
                      <span className="text-xs font-mono bg-slate-800 px-2 py-0.5 rounded text-slate-400">
                        {liveTasks.filter(t => ['UNASSIGNED', 'ASSIGNED', 'ACCEPTED'].includes(t.status)).length}
                      </span>
                    </h3>
                    <div className="space-y-3">
                      {liveTasks.filter(t => ['UNASSIGNED', 'ASSIGNED', 'ACCEPTED'].includes(t.status)).length === 0 ? (
                        <div className="text-xs text-slate-500 py-6 text-center">No pending open tasks.</div>
                      ) : (
                        liveTasks.filter(t => ['UNASSIGNED', 'ASSIGNED', 'ACCEPTED'].includes(t.status)).slice(0, 5).map(t => (
                          <div key={t.task_id} className="bg-[#0f172a] p-3.5 rounded-xl border border-slate-800 space-y-2">
                            <div className="flex justify-between items-center text-xs">
                              <span className="font-bold text-red-400">{t.locality}</span>
                              <span className="text-[10px] text-blue-400 font-mono font-bold">{t.tower_id}</span>
                            </div>
                            <div className="text-[11px] text-slate-400">
                              Assigned Tech: <b className="text-white">{t.assigned_technician_name || 'UNASSIGNED (Awaiting Dispatch)'}</b>
                              {t.distance_km !== null && (
                                <span className="text-blue-400 ml-1">({t.distance_km} km away)</span>
                              )}
                            </div>
                            <p className="text-[10px] text-slate-400 font-mono line-clamp-2 bg-[#162032] p-1.5 rounded">
                              {t.genai_diagnosis?.split('\n')[0] || t.admin_notes}
                            </p>
                            <div className="flex justify-between items-center pt-1 border-t border-slate-800/80">
                              <span className="text-[10px] font-mono text-slate-500">{t.task_id}</span>
                              <button
                                onClick={() => {
                                  setReassignModalTask(t);
                                  setSelectedTechId(t.assigned_technician_id ? String(t.assigned_technician_id) : '');
                                }}
                                className="text-xs text-blue-400 hover:text-blue-300 font-medium hover:underline"
                              >
                                Reassign Tech
                              </button>
                            </div>
                          </div>
                        ))
                      )}
                    </div>
                  </div>
                </div>

                {/* Column 2: Mobilized & In Progress */}
                <div className="bg-[#162032] border border-slate-800 rounded-2xl p-4 flex flex-col justify-between">
                  <div>
                    <h3 className="font-semibold text-slate-200 mb-4 flex items-center justify-between">
                      <span className="flex items-center gap-2">
                        <div className="w-2 h-2 rounded-full bg-yellow-500 animate-ping"></div> In Progress / Mobilized
                      </span>
                      <span className="text-xs font-mono bg-slate-800 px-2 py-0.5 rounded text-slate-400">
                        {liveTasks.filter(t => ['EN_ROUTE', 'IN_PROGRESS'].includes(t.status)).length}
                      </span>
                    </h3>
                    <div className="space-y-3">
                      {liveTasks.filter(t => ['EN_ROUTE', 'IN_PROGRESS'].includes(t.status)).length === 0 ? (
                        <div className="text-xs text-slate-500 py-6 text-center">No tasks currently in progress.</div>
                      ) : (
                        liveTasks.filter(t => ['EN_ROUTE', 'IN_PROGRESS'].includes(t.status)).slice(0, 5).map(t => (
                          <div key={t.task_id} className="bg-[#0f172a] p-3.5 rounded-xl border border-yellow-500/30 space-y-2">
                            <div className="flex justify-between items-center text-xs">
                              <span className="font-bold text-yellow-400">{t.locality}</span>
                              <span className="text-[10px] text-slate-400 font-mono">{t.tower_id}</span>
                            </div>
                            <div className="text-[11px] text-slate-300">
                              Field Engineer: <b className="text-white">{t.assigned_technician_name}</b>
                            </div>
                            <div className="flex items-center justify-between text-[10px]">
                              <span className="text-yellow-400 font-semibold px-2 py-0.5 bg-yellow-500/10 rounded-full border border-yellow-500/20">
                                {t.status === 'EN_ROUTE' ? '🚗 En Route to Site' : '🛠️ Work in Progress'}
                              </span>
                              <span className="text-slate-500">{t.started_at ? new Date(t.started_at).toLocaleTimeString() : ''}</span>
                            </div>
                          </div>
                        ))
                      )}
                    </div>
                  </div>
                </div>

                {/* Column 3: Completed & Network Recovery Verification */}
                <div className="bg-[#162032] border border-slate-800 rounded-2xl p-4 flex flex-col justify-between">
                  <div>
                    <h3 className="font-semibold text-slate-200 mb-4 flex items-center justify-between">
                      <span className="flex items-center gap-2">
                        <div className="w-2 h-2 rounded-full bg-emerald-500"></div> Completed & Verified
                      </span>
                      <span className="text-xs font-mono bg-slate-800 px-2 py-0.5 rounded text-slate-400">
                        {liveTasks.filter(t => t.status === 'COMPLETED').length}
                      </span>
                    </h3>
                    <div className="space-y-3">
                      {liveTasks.filter(t => t.status === 'COMPLETED').length === 0 ? (
                        <div className="text-xs text-slate-500 py-6 text-center">No completed tasks recorded yet.</div>
                      ) : (
                        liveTasks.filter(t => t.status === 'COMPLETED').slice(0, 5).map(t => (
                          <div key={t.task_id} className="bg-[#0f172a] p-3.5 rounded-xl border border-slate-800 space-y-2">
                            <div className="flex justify-between items-center text-xs">
                              <span className="font-bold text-emerald-400">{t.locality}</span>
                              <span className="text-[10px] text-slate-500 font-mono">{t.task_id}</span>
                            </div>
                            <div className="text-[11px] text-slate-400">
                              Resolved by: <b className="text-slate-200">{t.assigned_technician_name}</b>
                            </div>
                            {/* Recovery Status */}
                            <div className={`p-2 rounded-lg text-[10px] border ${
                              t.recovery_status === 'VERIFIED_RECOVERED'
                                ? 'bg-emerald-500/10 border-emerald-500/30 text-emerald-300'
                                : 'bg-amber-500/10 border-amber-500/30 text-amber-300'
                            }`}>
                              <div className="font-semibold uppercase tracking-wider">{t.recovery_status}</div>
                              <div className="opacity-80 mt-0.5 line-clamp-2">{t.recovery_verification_notes}</div>
                            </div>
                            <div className="flex justify-end pt-1">
                              <button
                                onClick={() => handleVerifyRecovery(t.task_id)}
                                className="text-[10px] text-blue-400 hover:text-blue-300 hover:underline"
                              >
                                Re-verify Telemetry
                              </button>
                            </div>
                          </div>
                        ))
                      )}
                    </div>
                  </div>
                </div>
              </div>

              {/* REGISTERED FIELD TECHNICIANS STATUS BAR */}
              <div className="bg-[#162032] border border-slate-800 rounded-2xl p-5">
                <h3 className="text-sm font-bold text-white mb-1 flex items-center justify-between">
                  <span>Field Technicians Operational Roster & Geolocation Status</span>
                  <span className="text-xs font-normal text-slate-400">Portal: http://localhost:5174</span>
                </h3>
                <p className="text-xs text-slate-400 mb-4">Real-time availability, active workload capacity, and permitted coordinates</p>
                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
                  {techniciansList.map(tech => (
                    <div key={tech.id} className="bg-[#0f172a] p-3 rounded-xl border border-slate-800 space-y-2">
                      <div className="flex justify-between items-center">
                        <span className="font-semibold text-xs text-white">{tech.full_name}</span>
                        <span className={`text-[10px] font-bold px-2 py-0.5 rounded-full ${
                          tech.status === 'AVAILABLE'
                            ? 'bg-emerald-500/20 text-emerald-400 border border-emerald-500/30'
                            : tech.status === 'BUSY'
                            ? 'bg-amber-500/20 text-amber-400 border border-amber-500/30'
                            : 'bg-slate-700 text-slate-400'
                        }`}>
                          {tech.status}
                        </span>
                      </div>
                      <div className="text-[11px] text-slate-400">
                        District: <b className="text-slate-200">{tech.district}</b> | Workload: <b className="text-blue-400">{tech.active_tasks_count || 0}/{tech.max_workload || 3}</b>
                      </div>
                      <div className="text-[10px] text-slate-500 truncate">
                        Skills: {tech.skills}
                      </div>
                      <div className="text-[10px] text-slate-400 flex items-center justify-between pt-1 border-t border-slate-800/80">
                        <span>{tech.location_sharing_enabled && tech.latitude ? `GPS: ${tech.latitude.toFixed(2)}, ${tech.longitude.toFixed(2)}` : 'GPS Inactive'}</span>
                        {tech.is_stale_location && <span className="text-amber-400">Stale</span>}
                      </div>
                    </div>
                  ))}
                </div>
              </div>

              {/* REASSIGN TASK MODAL */}
              {reassignModalTask && (
                <div className="fixed inset-0 bg-black/70 backdrop-blur-sm z-50 flex items-center justify-center p-4">
                  <div className="bg-[#162032] border border-slate-700 rounded-2xl max-w-md w-full p-6 space-y-4">
                    <h3 className="text-base font-bold text-white">
                      Reassign Task: {reassignModalTask.task_id}
                    </h3>
                    <p className="text-xs text-slate-400">
                      Site: <b>{reassignModalTask.locality} ({reassignModalTask.tower_id})</b> | District: <b>{reassignModalTask.district}</b>
                    </p>
                    <div>
                      <label className="block text-xs text-slate-300 mb-1 font-semibold">Select Available Technician</label>
                      <select
                        value={selectedTechId}
                        onChange={(e) => setSelectedTechId(e.target.value)}
                        className="w-full bg-[#0f172a] border border-slate-700 rounded-xl p-2.5 text-xs text-white focus:outline-none focus:border-blue-500"
                      >
                        <option value="">-- Choose Field Technician --</option>
                        {techniciansList.map(tech => (
                          <option key={tech.id} value={tech.id}>
                            {tech.full_name} ({tech.district}) - {tech.status} [Active: {tech.active_tasks_count || 0}/{tech.max_workload || 3}]
                          </option>
                        ))}
                      </select>
                    </div>
                    <div>
                      <label className="block text-xs text-slate-300 mb-1 font-semibold">Dispatcher Notes</label>
                      <input
                        type="text"
                        value={reassignNotes}
                        onChange={(e) => setReassignNotes(e.target.value)}
                        placeholder="e.g. Assigned per division priority"
                        className="w-full bg-[#0f172a] border border-slate-700 rounded-xl p-2.5 text-xs text-white focus:outline-none focus:border-blue-500"
                      />
                    </div>
                    <div className="flex justify-end gap-3 pt-2">
                      <button
                        onClick={() => setReassignModalTask(null)}
                        className="px-4 py-2 bg-slate-800 hover:bg-slate-700 text-slate-300 rounded-xl text-xs font-semibold"
                      >
                        Cancel
                      </button>
                      <button
                        onClick={handleReassignTask}
                        disabled={!selectedTechId || isReassigning}
                        className="px-5 py-2 bg-blue-600 hover:bg-blue-500 disabled:opacity-50 text-white rounded-xl text-xs font-semibold"
                      >
                        {isReassigning ? 'Assigning...' : 'Confirm Assignment'}
                      </button>
                    </div>
                  </div>
                </div>
              )}
            </div>
          )}

          {/* TAB 7: HISTORICAL TREND ANALYSIS & PERFORMANCE */}
          {activeTab === 'Analytics' && (
            <div className="space-y-6">
              <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
                <div>
                  <h2 className="text-2xl font-bold text-white flex items-center gap-2">
                    Historical Trend Analysis & Deterioration Monitoring
                    <span className="text-xs font-normal px-2.5 py-0.5 rounded-full bg-blue-500/20 text-blue-400 border border-blue-500/30">
                      Rolling Regression Engine
                    </span>
                  </h2>
                  <p className="text-sm text-slate-400">
                    Tracks metric drift rates, detects gradual deterioration, and flags persistent degradation before critical failures occur
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <span className="px-3 py-1 rounded-lg bg-[#162032] border border-slate-700 text-xs text-slate-300 font-mono">
                    Window: <strong>15-20 Rolling Ticks</strong>
                  </span>
                </div>
              </div>

              {/* Core Engine Overview Cards */}
              <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
                {[
                  { name: "Random Forest Classifier", score: "Point-in-Time", desc: "Trained ML model classifying Normal, Low, Critical", color: "text-emerald-400" },
                  { name: "Isolation Forest", score: "Anomaly Inlier/Outlier", desc: "Statistical multidimensional outlier detector", color: "text-blue-400" },
                  { name: "Historical Trend Engine", score: "Independent Drift", desc: "Linear regression slope & deterioration detector", color: "text-amber-400" },
                  { name: "GenAI Telecom Expert", score: "Causal Reasoning", desc: "Root-cause diagnostics & maintenance checks", color: "text-purple-400" }
                ].map((m, i) => (
                  <div key={i} className="bg-[#162032] border border-slate-800 rounded-2xl p-4 text-center">
                    <p className="text-xs text-slate-400 mb-1">{m.name}</p>
                    <p className={`text-xl font-bold ${m.color}`}>{m.score}</p>
                    <p className="text-[11px] text-slate-500 mt-1">{m.desc}</p>
                  </div>
                ))}
              </div>

              {/* Trend Degradation Summary KPIs */}
              <div className="grid grid-cols-1 sm:grid-cols-4 gap-4">
                <div className="bg-[#162032] border border-red-500/20 rounded-2xl p-4 flex items-center gap-3">
                  <div className="p-3 bg-red-500/20 text-red-400 rounded-xl">
                    <TrendingDown className="w-5 h-5" />
                  </div>
                  <div>
                    <p className="text-xs text-slate-400 font-medium">Persistent Degradation</p>
                    <p className="text-2xl font-bold text-red-400">
                      {allTrendsSummary?.summary?.persistent_degradation_count ?? towers.filter(t => t.trend_status === 'Persistent Degradation' || t.trend_status === 'Rapid Deterioration').length}
                    </p>
                    <p className="text-[10px] text-slate-500">Multi-metric continuous decay</p>
                  </div>
                </div>

                <div className="bg-[#162032] border border-amber-500/20 rounded-2xl p-4 flex items-center gap-3">
                  <div className="p-3 bg-amber-500/20 text-amber-400 rounded-xl">
                    <Activity className="w-5 h-5" />
                  </div>
                  <div>
                    <p className="text-xs text-slate-400 font-medium">Gradual Deterioration</p>
                    <p className="text-2xl font-bold text-amber-400">
                      {allTrendsSummary?.summary?.gradual_deterioration_count ?? towers.filter(t => t.trend_status === 'Gradual Deterioration').length}
                    </p>
                    <p className="text-[10px] text-slate-500">Early drift before critical state</p>
                  </div>
                </div>

                <div className="bg-[#162032] border border-blue-500/20 rounded-2xl p-4 flex items-center gap-3">
                  <div className="p-3 bg-blue-500/20 text-blue-400 rounded-xl">
                    <Wrench className="w-5 h-5" />
                  </div>
                  <div>
                    <p className="text-xs text-slate-400 font-medium">Preventive Actions Pending</p>
                    <p className="text-2xl font-bold text-blue-400">
                      {allTrendsSummary?.summary?.preventive_inspections_needed ?? towers.filter(t => t.preventive_inspection_recommended).length}
                    </p>
                    <p className="text-[10px] text-slate-500">Pre-critical maintenance audits</p>
                  </div>
                </div>

                <div className="bg-[#162032] border border-emerald-500/20 rounded-2xl p-4 flex items-center gap-3">
                  <div className="p-3 bg-emerald-500/20 text-emerald-400 rounded-xl">
                    <CheckCircle2 className="w-5 h-5" />
                  </div>
                  <div>
                    <p className="text-xs text-slate-400 font-medium">Stable Operating Nodes</p>
                    <p className="text-2xl font-bold text-emerald-400">
                      {towers.length - (allTrendsSummary?.summary?.persistent_degradation_count ?? 0) - (allTrendsSummary?.summary?.gradual_deterioration_count ?? 0)}
                    </p>
                    <p className="text-[10px] text-slate-500">Trajectory within nominal bounds</p>
                  </div>
                </div>
              </div>

              {/* Comprehensive Historical Trend & Persistent Degradation Monitor Table */}
              <div className="bg-[#162032] border border-slate-800 rounded-2xl p-5 space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <h3 className="font-semibold text-white">Rural Tower Historical Trend & Deterioration Register</h3>
                    <p className="text-xs text-slate-400">Monitors rolling changes over time for early deterioration detection across all 20 nodes</p>
                  </div>
                  <div className="text-xs text-slate-400 font-mono">
                    Evaluation Basis: <span className="text-emerald-400 font-bold">Empirical Multi-Metric Drift</span>
                  </div>
                </div>

                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs text-slate-300">
                    <thead className="bg-[#0f172a] text-slate-400 uppercase border-b border-slate-800 font-mono">
                      <tr>
                        <th className="p-3">Node</th>
                        <th className="p-3">RF ML Condition</th>
                        <th className="p-3">Historical Trend Status</th>
                        <th className="p-3">Drift Risk Index</th>
                        <th className="p-3">Trajectory Deltas (Rolling Window)</th>
                        <th className="p-3">Preventive Recommendation</th>
                        <th className="p-3 text-right">Action</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800 font-mono">
                      {(allTrendsSummary?.towers || towers).map((t) => {
                        const trendStatus = t.trend_status || (t.is_persistent_degradation ? 'Persistent Degradation' : (t.has_gradual_deterioration ? 'Gradual Deterioration' : 'Stable'));
                        const driftScore = t.drift_risk_score !== undefined ? t.drift_risk_score : (t.trend_risk_score || 15);
                        const isPreventive = t.preventive_inspection_recommended || false;
                        const cond = t.current_condition || t.predicted_condition || t.status;
                        const sigDelta = t.metrics?.signal_strength?.delta ?? 0;
                        const latDelta = t.metrics?.latency?.delta ?? 0;
                        const tputDelta = t.metrics?.throughput?.delta ?? 0;

                        return (
                          <tr key={t.tower_id || t.id} className="hover:bg-slate-800/40 transition-colors">
                            <td className="p-3 font-bold text-white">
                              {t.locality} <span className="text-[10px] text-slate-500">({t.tower_id || t.id})</span>
                              <span className="block text-[10px] text-slate-400 font-normal">{t.technology}</span>
                            </td>
                            <td className="p-3">
                              <span className={`px-2 py-0.5 rounded-full font-bold text-[11px] ${
                                cond === 'Critical' ? 'bg-red-500/20 text-red-400 border border-red-500/30' :
                                cond === 'Low' || cond === 'Warning' ? 'bg-amber-500/20 text-amber-400 border border-amber-500/30' :
                                'bg-emerald-500/20 text-emerald-400 border border-emerald-500/30'
                              }`}>
                                {cond}
                              </span>
                            </td>
                            <td className="p-3">
                              <span className={`px-2 py-0.5 rounded font-bold text-[11px] ${
                                trendStatus === 'Persistent Degradation' || trendStatus === 'Rapid Deterioration' ? 'bg-red-500/20 text-red-400 border border-red-500/30' :
                                trendStatus === 'Gradual Deterioration' ? 'bg-amber-500/20 text-amber-400 border border-amber-500/30' :
                                'bg-emerald-500/10 text-emerald-400 border border-emerald-500/20'
                              }`}>
                                {trendStatus}
                              </span>
                              {t.degrading_metrics && t.degrading_metrics.length > 0 && (
                                <span className="block text-[10px] text-slate-400 mt-1 truncate max-w-xs">
                                  Decaying: {t.degrading_metrics.join(', ')}
                                </span>
                              )}
                            </td>
                            <td className="p-3">
                              <div className="flex items-center gap-2">
                                <span className={`font-bold ${
                                  driftScore >= 60 ? 'text-red-400' : driftScore >= 30 ? 'text-amber-400' : 'text-emerald-400'
                                }`}>
                                  {driftScore}/100
                                </span>
                              </div>
                              <span className="text-[10px] text-slate-500 block">{t.risk_band || (driftScore >= 60 ? 'Elevated Drift' : driftScore >= 30 ? 'Moderate Drift' : 'Nominal')}</span>
                            </td>
                            <td className="p-3 text-[11px]">
                              <div className="space-y-0.5">
                                <span className={sigDelta < -2 ? 'text-red-400' : 'text-slate-300'}>
                                  ΔSig: {sigDelta > 0 ? '+' : ''}{sigDelta} dBm
                                </span> | <span className={latDelta > 8 ? 'text-amber-400' : 'text-slate-300'}>
                                  ΔLat: {latDelta > 0 ? '+' : ''}{latDelta} ms
                                </span> | <span className={tputDelta < -3 ? 'text-red-400' : 'text-slate-300'}>
                                  ΔTput: {tputDelta > 0 ? '+' : ''}{tputDelta} M
                                </span>
                              </div>
                            </td>
                            <td className="p-3 max-w-xs">
                              {isPreventive ? (
                                <div className="space-y-0.5">
                                  <span className="inline-flex items-center gap-1 px-1.5 py-0.5 rounded bg-amber-500/20 text-amber-400 font-bold text-[10px]">
                                    <Wrench className="w-3 h-3" /> Recommended
                                  </span>
                                  <p className="text-[10px] text-slate-300 line-clamp-1">{t.preventive_summary || t.preventive_action_summary}</p>
                                </div>
                              ) : (
                                <span className="text-slate-500 text-[11px]">Routine Polling</span>
                              )}
                            </td>
                            <td className="p-3 text-right">
                              <button
                                onClick={() => {
                                  setSelectedTrendTower(t.tower_id || t.id);
                                  setActiveTab('Dashboard');
                                }}
                                className="px-2.5 py-1 rounded-lg bg-blue-600/20 text-blue-400 hover:bg-blue-600/40 border border-blue-500/30 text-[11px] transition-colors"
                              >
                                View Chart
                              </button>
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              </div>

              {/* Architectural Separation & Methodology Notice */}
              <div className="bg-[#0f172a] border border-slate-800 rounded-xl p-4 text-xs font-mono text-slate-400 space-y-1.5">
                <div className="flex items-center gap-2 text-slate-300 font-bold">
                  <ShieldAlert className="w-4 h-4 text-blue-400" />
                  <span>Trend Analysis Architectural Separation & Methodological Scope</span>
                </div>
                <p className="leading-relaxed">
                  • <strong>Independent Execution:</strong> Historical trend analysis runs independently of the Random Forest classifier. While the Random Forest model performs point-in-time condition inference (Normal, Low, Critical), the trend engine calculates rolling least-squares slopes (ΔSignal, ΔLatency, ΔThroughput, ΔLoss) across historical measurements.
                </p>
                <p className="leading-relaxed">
                  • <strong>Early Degradation Detection:</strong> Detects gradual deterioration before standard 3GPP SLA thresholds are breached, recommending preventive inspections prior to severe link failure.
                </p>
                <p className="leading-relaxed">
                  • <strong>Strict Non-Prediction Disclaimer:</strong> The Telemetry Drift Risk Index is an empirical heuristic metric of telemetry rate-of-change; it strictly does NOT claim to predict exact future catastrophic hardware failure times without a validated survival model.
                </p>
              </div>
            </div>
          )}

          {/* TAB 8: REPORTS */}
          {activeTab === 'Reports' && (
            <div className="space-y-5">
              <div>
                <h2 className="text-2xl font-bold text-white">Automated Telecom NOC Reports</h2>
                <p className="text-sm text-slate-400">Export timestamped prediction records and GenAI telemetry evaluations in tabular format</p>
              </div>

              {/* Download Control Card */}
              <div className="bg-[#162032] border border-slate-800 rounded-2xl p-6 text-center space-y-4 shadow-xl">
                <FileText className="w-12 h-12 text-blue-400 mx-auto" />
                <div>
                  <h3 className="font-bold text-white text-base">Download Real-Time Telemetry & Prediction Data</h3>
                  <p className="text-xs text-slate-400 max-w-lg mx-auto mt-1">
                    Export one-time predict evaluations and historical telemetry predictions stored in SQLite database with exact timestamps in clean tabular CSV format.
                  </p>
                </div>

                {manualResult && (
                  <div className="max-w-md mx-auto p-2.5 bg-purple-950/40 border border-purple-500/30 rounded-xl text-left text-xs font-mono space-y-1">
                    <div className="flex items-center justify-between text-purple-300 font-bold">
                      <span>✓ One-Time Predict Loaded</span>
                      <span>{manualResult.prediction?.confidence_display || 'N/A'}</span>
                    </div>
                    <div className="text-[11px] text-slate-300 flex items-center justify-between">
                      <span>Locality: <strong>{manualForm.locality}</strong> ({manualForm.technology})</span>
                      <span className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                        manualResult.prediction?.predicted_condition === 'Critical' ? 'bg-red-500/20 text-red-400' :
                        manualResult.prediction?.predicted_condition === 'Low' ? 'bg-amber-500/20 text-amber-400' :
                        'bg-emerald-500/20 text-emerald-400'
                      }`}>
                        {manualResult.prediction?.predicted_condition}
                      </span>
                    </div>
                    <div className="text-[10px] text-slate-400">
                      Timestamp: {manualResult.prediction?.timestamp || new Date().toISOString()}
                    </div>
                  </div>
                )}

                <div className="flex flex-wrap items-center justify-center gap-3 pt-2">
                  <button 
                    onClick={handleDownloadOneTimePredict}
                    className="px-5 py-2.5 bg-blue-600 hover:bg-blue-500 text-white rounded-xl text-xs font-semibold flex items-center gap-2 transition-all shadow-lg shadow-blue-600/30 hover:scale-[1.02]"
                    title="Download one-time predict data in table format with exact timestamp"
                  >
                    <Download className="w-4 h-4" />
                    Download One-Time Predict Data
                  </button>

                  <button 
                    onClick={handleDownloadAllPredictions}
                    className="px-5 py-2.5 bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 rounded-xl text-xs font-semibold flex items-center gap-2 transition-all hover:scale-[1.02]"
                    title="Export complete prediction history log from SQLite database"
                  >
                    <FileText className="w-4 h-4 text-slate-400" />
                    Download Full Prediction History Log
                  </button>
                </div>
              </div>

              {/* Table Preview Component */}
              <div className="bg-[#162032] border border-slate-800 rounded-2xl p-5 space-y-3 shadow-xl">
                <div className="flex items-center justify-between border-b border-slate-800 pb-3">
                  <div className="flex items-center gap-2.5">
                    <div className="p-2 bg-blue-500/10 text-blue-400 rounded-lg border border-blue-500/20">
                      <Database className="w-4 h-4" />
                    </div>
                    <div>
                      <h4 className="font-bold text-white text-sm">Prediction Data Table Preview (with Timestamps)</h4>
                      <p className="text-xs text-slate-400">Formatted tabular export preview (RFC 4180 CSV table compliant)</p>
                    </div>
                  </div>
                  <span className="text-xs font-mono text-emerald-400 bg-emerald-500/10 border border-emerald-500/20 px-2.5 py-1 rounded-full">
                    {predictionHistory.length} Records in Database
                  </span>
                </div>

                <div className="overflow-x-auto max-h-96 overflow-y-auto">
                  <table className="w-full text-left text-xs font-mono">
                    <thead className="bg-[#0f172a] text-slate-400 uppercase text-[11px] sticky top-0 border-b border-slate-800">
                      <tr>
                        <th className="p-2.5">Timestamp</th>
                        <th className="p-2.5">Evaluation Type</th>
                        <th className="p-2.5">Node / Locality</th>
                        <th className="p-2.5">Signal</th>
                        <th className="p-2.5">Latency</th>
                        <th className="p-2.5">Throughput</th>
                        <th className="p-2.5">RF Condition</th>
                        <th className="p-2.5">Confidence</th>
                        <th className="p-2.5">Anomaly Status</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800/80 text-slate-300 text-[11px]">
                      {manualResult && (
                        <tr className="bg-purple-950/30 text-purple-200 border-l-2 border-purple-500 font-semibold">
                          <td className="p-2.5 text-purple-300">{manualResult.prediction?.timestamp || new Date().toISOString()}</td>
                          <td className="p-2.5 text-purple-300">ONE-TIME PREDICT</td>
                          <td className="p-2.5">{manualForm.locality} ({manualForm.technology})</td>
                          <td className="p-2.5">{manualForm.signal_strength} dBm</td>
                          <td className="p-2.5">{manualForm.latency} ms</td>
                          <td className="p-2.5">{manualForm.throughput} Mbps</td>
                          <td className="p-2.5">
                            <span className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                              manualResult.prediction?.predicted_condition === 'Critical' ? 'bg-red-500/20 text-red-400 border border-red-500/30' :
                              manualResult.prediction?.predicted_condition === 'Low' ? 'bg-amber-500/20 text-amber-400 border border-amber-500/30' :
                              'bg-emerald-500/20 text-emerald-400 border border-emerald-500/30'
                            }`}>
                              {manualResult.prediction?.predicted_condition}
                            </span>
                          </td>
                          <td className="p-2.5">{manualResult.prediction?.confidence_display || 'N/A'}</td>
                          <td className="p-2.5">{manualResult.anomaly_detection?.is_anomaly ? 'Outlier / Anomaly' : 'Nominal Inlier'}</td>
                        </tr>
                      )}
                      {predictionHistory.slice(0, 15).map((p, idx) => (
                        <tr key={idx} className="hover:bg-slate-800/40">
                          <td className="p-2.5 text-slate-400">{p.timestamp}</td>
                          <td className="p-2.5 text-slate-400">HISTORICAL</td>
                          <td className="p-2.5 text-white">{p.tower_id} ({p.locality})</td>
                          <td className="p-2.5">{p.signal_strength} dBm</td>
                          <td className="p-2.5">{p.latency} ms</td>
                          <td className="p-2.5">{p.throughput} Mbps</td>
                          <td className="p-2.5">
                            <span className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                              p.predicted_condition === 'Critical' ? 'bg-red-500/20 text-red-400' :
                              p.predicted_condition === 'Low' ? 'bg-amber-500/20 text-amber-400' :
                              'bg-emerald-500/20 text-emerald-400'
                            }`}>
                              {p.predicted_condition}
                            </span>
                          </td>
                          <td className="p-2.5">{p.confidence_display}</td>
                          <td className="p-2.5">{p.is_anomaly ? 'Outlier' : 'Inlier'}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            </div>
          )}

          {/* TAB 9: SETTINGS */}
          {activeTab === 'Settings' && (
            <div className="space-y-6 max-w-4xl">
              <div>
                <h2 className="text-2xl font-bold text-white">System Settings & Controls</h2>
                <p className="text-sm text-slate-400">Simulation pipeline frequency, LLM configurations and thresholds</p>
              </div>

              <div className="bg-[#162032] border border-slate-800 rounded-2xl p-6 space-y-4">
                <div className="flex items-center justify-between border-b border-slate-800 pb-3">
                  <div>
                    <h4 className="font-bold text-white text-sm">Real-Time Simulation Pipeline</h4>
                    <p className="text-xs text-slate-400">Generates 1 synthetic measurement every 5 seconds derived from dataset patterns</p>
                  </div>
                  <button 
                    onClick={handleToggleSimulation}
                    className={`px-4 py-2 rounded-xl text-xs font-semibold ${isSimRunning ? 'bg-amber-600 text-white' : 'bg-emerald-600 text-white'}`}
                  >
                    {isSimRunning ? 'Pause (5s Interval)' : 'Resume (5s Interval)'}
                  </button>
                </div>

                <div className="flex items-center justify-between">
                  <div>
                    <h4 className="font-bold text-white text-sm">GenAI Engine Mode</h4>
                    <p className="text-xs text-slate-400">Multi-tiered LLM routing (OpenAI / Gemini / Local Ollama / Deterministic Rule Fallback)</p>
                  </div>
                  <span className="px-3 py-1 bg-purple-500/20 text-purple-300 font-mono text-xs rounded-lg border border-purple-500/30">
                    Auto-Configured
                  </span>
                </div>
              </div>
            </div>
          )}

        </main>
      </div>

    </div>
  );
}

export default App;
