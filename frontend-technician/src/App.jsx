import React, { useState, useEffect, useRef } from 'react';
import {
  Wrench, Shield, AlertTriangle, CheckCircle2, Clock, MapPin, Radio,
  Navigation, CheckSquare, Square, LogOut, RefreshCw, Send, AlertCircle,
  Activity, Zap, User, FileText, ChevronRight, Filter, Search, Phone,
  Info, ExternalLink, CornerDownRight
} from 'lucide-react';
import { authApi, taskApi, API_BASE } from './api';

export default function TechnicianApp() {
  const [currentUser, setCurrentUser] = useState(authApi.getStoredUser());
  const [authToken, setAuthToken] = useState(authApi.getToken());

  // Login form state
  const [username, setUsername] = useState('tech_patna1');
  const [password, setPassword] = useState('Tech@2026');
  const [loginError, setLoginError] = useState('');
  const [loginLoading, setLoginLoading] = useState(false);

  // Dashboard state
  const [activeView, setActiveView] = useState('tasks'); // 'tasks' | 'history'
  const [tasks, setTasks] = useState([]);
  const [historyReports, setHistoryReports] = useState([]);
  const [selectedTask, setSelectedTask] = useState(null);
  const [selectedTower, setSelectedTower] = useState(null);
  const [statusFilter, setStatusFilter] = useState('ALL');
  const [severityFilter, setSeverityFilter] = useState('ALL');
  const [searchQuery, setSearchQuery] = useState('');
  const [isLoadingTasks, setIsLoadingTasks] = useState(false);

  // Geolocation state
  const [locationSharing, setLocationSharing] = useState(false);
  const [currentCoords, setCurrentCoords] = useState(null);
  const [locationTimestamp, setLocationTimestamp] = useState(null);
  const [locationError, setLocationError] = useState('');
  const [isStaleLocation, setIsStaleLocation] = useState(false);
  const watchIdRef = useRef(null);

  // Task Completion / Report Form state
  const [reportForm, setReportForm] = useState({
    observations: '',
    actions_performed: '',
    replacement_parts: '',
    post_signal: '',
    post_latency: '',
    post_loss: '',
    supporting_notes: '',
  });
  const [isSubmittingReport, setIsSubmittingReport] = useState(false);
  const [submitSuccess, setSubmitSuccess] = useState('');
  const [checkedChecklist, setCheckedChecklist] = useState({});

  // ---------------------------------------------------------------------------
  // AUTHENTICATION
  // ---------------------------------------------------------------------------

  const handleLogin = async (e) => {
    e.preventDefault();
    setLoginError('');
    setLoginLoading(true);
    try {
      const res = await authApi.login(username, password);
      setCurrentUser(res.user);
      setAuthToken(res.access_token);
      if (res.user.latitude && res.user.longitude) {
        setCurrentCoords({ lat: res.user.latitude, lng: res.user.longitude });
        setLocationSharing(Boolean(res.user.location_sharing_enabled));
      }
    } catch (err) {
      setLoginError(err.response?.data?.detail || 'Login failed. Please check credentials.');
    } finally {
      setLoginLoading(false);
    }
  };

  const handleLogout = async () => {
    stopLocationTracking();
    await authApi.logout();
    setCurrentUser(null);
    setAuthToken(null);
    setSelectedTask(null);
    setTasks([]);
  };

  const quickLoginAs = (u, p) => {
    setUsername(u);
    setPassword(p);
  };

  // ---------------------------------------------------------------------------
  // GEOLOCATION MANAGEMENT
  // ---------------------------------------------------------------------------

  const startLocationTracking = () => {
    if (!navigator.geolocation) {
      setLocationError('Geolocation API is not supported by your browser.');
      return;
    }
    setLocationError('');
    setLocationSharing(true);

    const updatePos = async (pos) => {
      const lat = pos.coords.latitude;
      const lng = pos.coords.longitude;
      const now = new Date();
      setCurrentCoords({ lat, lng, accuracy: pos.coords.accuracy });
      setLocationTimestamp(now);
      setIsStaleLocation(false);

      try {
        await taskApi.updateLocation(lat, lng, true);
        // Refresh tasks to recalculate distances
        loadTasks();
      } catch (err) {
        console.error('Failed to sync location to backend:', err);
      }
    };

    const handlePosError = (err) => {
      console.warn('Geolocation error:', err);
      setLocationError(
        err.code === 1
          ? 'Location permission denied. Using registered baseline coordinates.'
          : 'Unable to retrieve GPS coordinates.'
      );
      setLocationSharing(false);
    };

    navigator.geolocation.getCurrentPosition(updatePos, handlePosError, {
      enableHighAccuracy: true,
      timeout: 10000,
    });

    watchIdRef.current = navigator.geolocation.watchPosition(updatePos, handlePosError, {
      enableHighAccuracy: true,
      maximumAge: 30000,
      timeout: 15000,
    });
  };

  const stopLocationTracking = async () => {
    if (watchIdRef.current !== null) {
      navigator.geolocation.clearWatch(watchIdRef.current);
      watchIdRef.current = null;
    }
    setLocationSharing(false);
    try {
      await taskApi.updateLocation(null, null, false);
    } catch (e) {
      // ignore
    }
  };

  // Check location freshness every 30 seconds
  useEffect(() => {
    const interval = setInterval(() => {
      if (locationTimestamp) {
        const diffSeconds = (new Date() - new Date(locationTimestamp)) / 1000;
        if (diffSeconds > 300) {
          setIsStaleLocation(true);
        }
      }
    }, 30000);
    return () => clearInterval(interval);
  }, [locationTimestamp]);

  // ---------------------------------------------------------------------------
  // DATA FETCHING & SYNCHRONIZATION
  // ---------------------------------------------------------------------------

  const loadTasks = async () => {
    if (!authToken) return;
    try {
      const data = await taskApi.getMyTasks(statusFilter);
      setTasks(data);
    } catch (err) {
      if (err.response?.status === 401) {
        handleLogout();
      }
    }
  };

  const loadHistory = async () => {
    if (!authToken) return;
    try {
      const data = await taskApi.getMyHistory();
      setHistoryReports(data);
    } catch (err) {
      console.error('Failed to load history:', err);
    }
  };

  // Polling loop for real-time synchronization
  useEffect(() => {
    if (!authToken) return;
    loadTasks();
    loadHistory();
    const interval = setInterval(() => {
      loadTasks();
    }, 4000);
    return () => clearInterval(interval);
  }, [authToken, statusFilter]);

  // Load tower detail when task selected
  useEffect(() => {
    if (selectedTask) {
      taskApi.getTaskTower(selectedTask.task_id)
        .then(t => setSelectedTower(t))
        .catch(() => setSelectedTower(null));
    } else {
      setSelectedTower(null);
    }
  }, [selectedTask]);

  // ---------------------------------------------------------------------------
  // TASK LIFECYCLE ACTIONS
  // ---------------------------------------------------------------------------

  const handleAcceptTask = async (taskId) => {
    try {
      const updated = await taskApi.acceptTask(taskId);
      setSelectedTask(updated);
      loadTasks();
    } catch (err) {
      alert(err.response?.data?.detail || 'Failed to accept task.');
    }
  };

  const handleUpdateStatus = async (taskId, newStatus, notes = '') => {
    try {
      const updated = await taskApi.updateStatus(taskId, newStatus, notes);
      setSelectedTask(updated);
      loadTasks();
    } catch (err) {
      alert(err.response?.data?.detail || 'Failed to update task status.');
    }
  };

  const handleSubmitReport = async (e) => {
    e.preventDefault();
    if (!selectedTask) return;
    setIsSubmittingReport(true);
    setSubmitSuccess('');

    try {
      const postMeasurements = {};
      if (reportForm.post_signal) postMeasurements.signal_strength = parseFloat(reportForm.post_signal);
      if (reportForm.post_latency) postMeasurements.latency = parseFloat(reportForm.post_latency);
      if (reportForm.post_loss) postMeasurements.packet_loss = parseFloat(reportForm.post_loss);

      const payload = {
        observations: reportForm.observations,
        actions_performed: reportForm.actions_performed,
        replacement_parts: reportForm.replacement_parts,
        measurements_post_repair: postMeasurements,
        supporting_notes: reportForm.supporting_notes,
      };

      const res = await taskApi.submitReport(selectedTask.task_id, payload);
      setSelectedTask(res.task);
      setSubmitSuccess('Maintenance report submitted successfully.');
      loadTasks();
      loadHistory();
    } catch (err) {
      alert(err.response?.data?.detail || 'Error submitting report.');
    } finally {
      setIsSubmittingReport(false);
    }
  };

  const toggleDutyStatus = async () => {
    if (!currentUser) return;
    const newAvail = !currentUser.is_available;
    const newStatus = newAvail ? 'AVAILABLE' : 'OFF_DUTY';
    try {
      const res = await taskApi.updateDutyStatus(newStatus, newAvail);
      setCurrentUser(prev => ({ ...prev, status: res.status, is_available: res.is_available }));
    } catch (err) {
      alert('Failed to update status');
    }
  };

  // Filter tasks by text search and severity
  const filteredTasks = tasks.filter(t => {
    const matchesSearch = searchQuery === '' ||
      t.locality.toLowerCase().includes(searchQuery.toLowerCase()) ||
      t.tower_id.toLowerCase().includes(searchQuery.toLowerCase()) ||
      t.task_id.toLowerCase().includes(searchQuery.toLowerCase());
    const matchesSeverity = severityFilter === 'ALL' || t.severity === severityFilter;
    return matchesSearch && matchesSeverity;
  });

  // ---------------------------------------------------------------------------
  // RENDER: LOGIN VIEW
  // ---------------------------------------------------------------------------

  if (!authToken || !currentUser) {
    return (
      <div className="min-h-screen bg-[#0b1120] text-slate-100 flex flex-col justify-center items-center px-4 py-8">
        <div className="w-full max-w-md bg-[#162032] border border-slate-800 rounded-3xl p-8 shadow-2xl relative overflow-hidden">
          {/* Subtle glow effect */}
          <div className="absolute -top-24 -left-24 w-48 h-48 bg-blue-500/10 rounded-full blur-3xl pointer-events-none"></div>
          <div className="absolute -bottom-24 -right-24 w-48 h-48 bg-indigo-500/10 rounded-full blur-3xl pointer-events-none"></div>

          <div className="text-center mb-8">
            <div className="w-16 h-16 bg-blue-600/20 border border-blue-500/40 rounded-2xl flex items-center justify-center mx-auto mb-4 shadow-lg shadow-blue-500/20">
              <Wrench className="w-8 h-8 text-blue-400" />
            </div>
            <h1 className="text-2xl font-bold tracking-tight text-white">Technician Field Portal</h1>
            <p className="text-xs text-slate-400 mt-1">Rural Digital Connectivity Predictive Maintenance Network</p>
          </div>

          {loginError && (
            <div className="mb-5 p-3.5 bg-red-500/10 border border-red-500/30 rounded-xl flex items-center gap-2.5 text-xs text-red-300">
              <AlertCircle className="w-4 h-4 text-red-400 shrink-0" />
              <span>{loginError}</span>
            </div>
          )}

          <form onSubmit={handleLogin} className="space-y-4">
            <div>
              <label className="block text-xs font-semibold text-slate-300 mb-1.5">Technician Account ID</label>
              <div className="relative">
                <User className="w-4 h-4 text-slate-500 absolute left-3.5 top-3" />
                <input
                  type="text"
                  required
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  className="w-full bg-[#0f172a] border border-slate-700 focus:border-blue-500 focus:outline-none rounded-xl pl-10 pr-3 py-2.5 text-xs text-white transition-colors"
                  placeholder="e.g. tech_patna1"
                />
              </div>
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-300 mb-1.5">Secure Password</label>
              <div className="relative">
                <Shield className="w-4 h-4 text-slate-500 absolute left-3.5 top-3" />
                <input
                  type="password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="w-full bg-[#0f172a] border border-slate-700 focus:border-blue-500 focus:outline-none rounded-xl pl-10 pr-3 py-2.5 text-xs text-white transition-colors"
                  placeholder="••••••••"
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={loginLoading}
              className="w-full bg-blue-600 hover:bg-blue-500 text-white font-semibold py-2.5 rounded-xl text-xs transition-colors shadow-lg shadow-blue-600/30 flex items-center justify-center gap-2 mt-2 disabled:opacity-50"
            >
              {loginLoading ? <RefreshCw className="w-4 h-4 animate-spin" /> : <Wrench className="w-4 h-4" />}
              <span>Authenticate & Access Tasks</span>
            </button>
          </form>

          {/* Quick Demo Accounts */}
          <div className="mt-8 pt-6 border-t border-slate-800/80">
            <p className="text-[11px] font-semibold text-slate-400 uppercase tracking-wider mb-2.5">
              Verified Registered Field Technicians
            </p>
            <div className="grid grid-cols-2 gap-2">
              <button
                type="button"
                onClick={() => quickLoginAs('tech_patna1', 'Tech@2026')}
                className="p-2 bg-[#0f172a] hover:bg-slate-800 border border-slate-800 rounded-xl text-left transition-colors"
              >
                <div className="text-xs font-semibold text-white">Rajesh Kumar</div>
                <div className="text-[10px] text-blue-400">Patna (RF / 5G)</div>
              </button>
              <button
                type="button"
                onClick={() => quickLoginAs('tech_patna2', 'Tech@2026')}
                className="p-2 bg-[#0f172a] hover:bg-slate-800 border border-slate-800 rounded-xl text-left transition-colors"
              >
                <div className="text-xs font-semibold text-white">Priya Sharma</div>
                <div className="text-[10px] text-purple-400">Patna (Microwave)</div>
              </button>
              <button
                type="button"
                onClick={() => quickLoginAs('tech_bhojpur1', 'Tech@2026')}
                className="p-2 bg-[#0f172a] hover:bg-slate-800 border border-slate-800 rounded-xl text-left transition-colors"
              >
                <div className="text-xs font-semibold text-white">Amit Singh</div>
                <div className="text-[10px] text-emerald-400">Bhojpur (Power/RF)</div>
              </button>
              <button
                type="button"
                onClick={() => quickLoginAs('tech_gaya1', 'Tech@2026')}
                className="p-2 bg-[#0f172a] hover:bg-slate-800 border border-slate-800 rounded-xl text-left transition-colors"
              >
                <div className="text-xs font-semibold text-white">Vikram Verma</div>
                <div className="text-[10px] text-amber-400">Gaya (Fiber/Radio)</div>
              </button>
            </div>
            <p className="text-[10px] text-slate-500 text-center mt-3">Demo Password: <code className="text-slate-400">Tech@2026</code></p>
          </div>
        </div>
      </div>
    );
  }

  // ---------------------------------------------------------------------------
  // RENDER: MAIN TECHNICIAN DASHBOARD
  // ---------------------------------------------------------------------------

  const activeTasksCount = tasks.filter(t => ['ASSIGNED', 'ACCEPTED', 'EN_ROUTE', 'IN_PROGRESS'].includes(t.status)).length;
  const completedCount = tasks.filter(t => t.status === 'COMPLETED').length;
  const criticalCount = tasks.filter(t => t.severity === 'CRITICAL' && t.status !== 'COMPLETED').length;

  return (
    <div className="min-h-screen bg-[#0b1120] text-slate-100 flex flex-col">
      {/* TOP HEADER */}
      <header className="bg-[#0f172a] border-b border-slate-800 px-6 py-3.5 sticky top-0 z-40">
        <div className="max-w-7xl mx-auto flex flex-col md:flex-row md:items-center md:justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 bg-blue-600/20 border border-blue-500/40 rounded-xl flex items-center justify-center shadow-md">
              <Wrench className="w-5 h-5 text-blue-400" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h1 className="text-base font-bold text-white tracking-tight">Technician Operations Portal</h1>
                <span className="text-[10px] px-2 py-0.5 rounded-full bg-blue-500/20 text-blue-400 border border-blue-500/30 font-mono">
                  Port 5174
                </span>
              </div>
              <p className="text-xs text-slate-400">Assigned District: <span className="text-slate-200 font-semibold">{currentUser.district}</span> | Field Operations</p>
            </div>
          </div>

          {/* User Profile, Workload, and Location Controls */}
          <div className="flex items-center gap-3">
            {/* Duty Status */}
            <button
              onClick={toggleDutyStatus}
              title="Click to toggle availability"
              className={`flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-semibold border transition-all ${
                currentUser.status === 'AVAILABLE'
                  ? 'bg-emerald-500/10 border-emerald-500/40 text-emerald-300 hover:bg-emerald-500/20'
                  : currentUser.status === 'BUSY'
                  ? 'bg-amber-500/10 border-amber-500/40 text-amber-300 hover:bg-amber-500/20'
                  : 'bg-slate-800 border-slate-700 text-slate-400 hover:bg-slate-700'
              }`}
            >
              <span className={`w-2 h-2 rounded-full ${
                currentUser.status === 'AVAILABLE' ? 'bg-emerald-400' : currentUser.status === 'BUSY' ? 'bg-amber-400 animate-pulse' : 'bg-slate-500'
              }`}></span>
              <span>{currentUser.status}</span>
            </button>

            {/* Workload Indicator */}
            <div className="hidden sm:flex items-center gap-2 bg-[#162032] border border-slate-800 px-3 py-1.5 rounded-xl text-xs">
              <Activity className="w-3.5 h-3.5 text-blue-400" />
              <span className="text-slate-400">Workload:</span>
              <span className="font-bold text-white">{activeTasksCount} / {currentUser.max_workload || 3}</span>
            </div>

            {/* Technician Profile Card */}
            <div className="flex items-center gap-2 bg-[#162032] border border-slate-800 px-3 py-1.5 rounded-xl">
              <div className="w-7 h-7 rounded-lg bg-blue-600/30 flex items-center justify-center text-blue-300 font-bold text-xs">
                {currentUser.full_name?.charAt(0) || 'T'}
              </div>
              <div className="hidden lg:block text-left text-xs">
                <div className="font-semibold text-slate-200">{currentUser.full_name}</div>
                <div className="text-[10px] text-slate-400 font-mono">@{currentUser.username}</div>
              </div>
            </div>

            {/* Logout */}
            <button
              onClick={handleLogout}
              className="p-2 rounded-xl bg-slate-800 hover:bg-red-500/20 hover:text-red-400 border border-slate-700 text-slate-400 transition-colors"
              title="Sign Out"
            >
              <LogOut className="w-4 h-4" />
            </button>
          </div>
        </div>
      </header>

      {/* SUB-HEADER NAVIGATION & LOCATION STATUS BAR */}
      <div className="bg-[#121b2c] border-b border-slate-800/80 px-6 py-2.5">
        <div className="max-w-7xl mx-auto flex flex-col md:flex-row md:items-center justify-between gap-3 text-xs">
          {/* View Switcher */}
          <div className="flex items-center gap-2">
            <button
              onClick={() => setActiveView('tasks')}
              className={`px-3 py-1.5 rounded-lg font-medium transition-colors ${
                activeView === 'tasks' ? 'bg-blue-600 text-white' : 'text-slate-400 hover:text-white hover:bg-slate-800'
              }`}
            >
              Assigned Tasks ({tasks.length})
            </button>
            <button
              onClick={() => setActiveView('history')}
              className={`px-3 py-1.5 rounded-lg font-medium transition-colors ${
                activeView === 'history' ? 'bg-blue-600 text-white' : 'text-slate-400 hover:text-white hover:bg-slate-800'
              }`}
            >
              My Maintenance History ({historyReports.length})
            </button>
          </div>

          {/* Live Location Sharing Controls */}
          <div className="flex items-center gap-2.5">
            {locationSharing ? (
              <div className="flex items-center gap-2 bg-blue-500/10 border border-blue-500/30 px-3 py-1 rounded-lg text-blue-300">
                <span className="w-2 h-2 rounded-full bg-blue-400 animate-ping"></span>
                <span>Location Sharing Active</span>
                {currentCoords && (
                  <span className="font-mono text-[11px] text-slate-400">
                    ({currentCoords.lat.toFixed(4)}, {currentCoords.lng.toFixed(4)})
                  </span>
                )}
                {isStaleLocation && (
                  <span className="text-[10px] text-amber-400 bg-amber-500/20 px-1.5 py-0.5 rounded ml-1">Stale</span>
                )}
                <button
                  onClick={stopLocationTracking}
                  className="text-slate-400 hover:text-red-400 text-[11px] underline ml-2"
                >
                  Stop
                </button>
              </div>
            ) : (
              <button
                onClick={startLocationTracking}
                className="flex items-center gap-1.5 px-3 py-1 rounded-lg bg-slate-800 hover:bg-blue-600/30 hover:border-blue-500/50 border border-slate-700 text-slate-300 transition-colors"
              >
                <Navigation className="w-3.5 h-3.5 text-blue-400" />
                <span>Enable Browser Geolocation</span>
              </button>
            )}
            {locationError && (
              <span className="text-amber-400 text-[11px] flex items-center gap-1">
                <AlertTriangle className="w-3 h-3" /> {locationError}
              </span>
            )}
          </div>
        </div>
      </div>

      {/* MAIN CONTENT AREA */}
      <main className="flex-1 max-w-7xl w-full mx-auto p-6 space-y-6">
        {/* STATS OVERVIEW CARDS */}
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
          <div className="bg-[#162032] border border-slate-800 rounded-2xl p-4 shadow-sm">
            <div className="flex justify-between items-center text-slate-400 text-xs">
              <span>Active Work Orders</span>
              <Wrench className="w-4 h-4 text-blue-400" />
            </div>
            <div className="text-2xl font-bold text-white mt-2">{activeTasksCount}</div>
            <div className="text-[10px] text-slate-500 mt-1">Maximum limit: {currentUser.max_workload || 3} concurrent</div>
          </div>

          <div className="bg-[#162032] border border-slate-800 rounded-2xl p-4 shadow-sm">
            <div className="flex justify-between items-center text-slate-400 text-xs">
              <span>Critical Incidents</span>
              <AlertTriangle className="w-4 h-4 text-red-400" />
            </div>
            <div className="text-2xl font-bold text-red-400 mt-2">{criticalCount}</div>
            <div className="text-[10px] text-slate-500 mt-1">Requires emergency P1 dispatch</div>
          </div>

          <div className="bg-[#162032] border border-slate-800 rounded-2xl p-4 shadow-sm">
            <div className="flex justify-between items-center text-slate-400 text-xs">
              <span>Tasks Completed</span>
              <CheckCircle2 className="w-4 h-4 text-emerald-400" />
            </div>
            <div className="text-2xl font-bold text-emerald-400 mt-2">{completedCount}</div>
            <div className="text-[10px] text-slate-500 mt-1">Field reports submitted</div>
          </div>

          <div className="bg-[#162032] border border-slate-800 rounded-2xl p-4 shadow-sm">
            <div className="flex justify-between items-center text-slate-400 text-xs">
              <span>Specialized Skills</span>
              <Zap className="w-4 h-4 text-purple-400" />
            </div>
            <div className="text-xs font-semibold text-slate-200 mt-2 line-clamp-1">{currentUser.skills}</div>
            <div className="text-[10px] text-slate-500 mt-1">Matched automatically for dispatch</div>
          </div>
        </div>

        {/* VIEW: ASSIGNED TASKS */}
        {activeView === 'tasks' && (
          <div className="space-y-4">
            {/* Filter and Search Bar */}
            <div className="bg-[#162032] border border-slate-800 rounded-2xl p-4 flex flex-col md:flex-row gap-3 items-center justify-between">
              <div className="flex items-center gap-3 w-full md:w-auto">
                <div className="relative flex-1 md:w-64">
                  <Search className="w-4 h-4 text-slate-500 absolute left-3 top-2.5" />
                  <input
                    type="text"
                    value={searchQuery}
                    onChange={(e) => setSearchQuery(e.target.value)}
                    placeholder="Search village, tower ID..."
                    className="w-full bg-[#0f172a] border border-slate-700 rounded-xl pl-9 pr-3 py-1.5 text-xs text-white focus:outline-none focus:border-blue-500"
                  />
                </div>

                {/* Status Filter */}
                <select
                  value={statusFilter}
                  onChange={(e) => setStatusFilter(e.target.value)}
                  className="bg-[#0f172a] border border-slate-700 rounded-xl px-3 py-1.5 text-xs text-slate-200 focus:outline-none focus:border-blue-500"
                >
                  <option value="ALL">All Statuses</option>
                  <option value="ASSIGNED">Assigned</option>
                  <option value="ACCEPTED">Accepted</option>
                  <option value="EN_ROUTE">En Route</option>
                  <option value="IN_PROGRESS">In Progress</option>
                  <option value="COMPLETED">Completed</option>
                </select>

                {/* Severity Filter */}
                <select
                  value={severityFilter}
                  onChange={(e) => setSeverityFilter(e.target.value)}
                  className="bg-[#0f172a] border border-slate-700 rounded-xl px-3 py-1.5 text-xs text-slate-200 focus:outline-none focus:border-blue-500"
                >
                  <option value="ALL">All Severities</option>
                  <option value="CRITICAL">Critical</option>
                  <option value="LOW">Low Condition</option>
                  <option value="WARNING">Warning</option>
                </select>
              </div>

              <div className="flex items-center gap-2 text-xs text-slate-400">
                <span>Showing {filteredTasks.length} assigned work orders</span>
                <button
                  onClick={loadTasks}
                  className="p-1.5 bg-[#0f172a] hover:bg-slate-800 border border-slate-700 rounded-lg text-slate-300 transition-colors"
                  title="Refresh tasks"
                >
                  <RefreshCw className="w-3.5 h-3.5" />
                </button>
              </div>
            </div>

            {/* Task Cards Grid */}
            {filteredTasks.length === 0 ? (
              <div className="bg-[#162032] border border-slate-800 rounded-2xl p-12 text-center text-slate-400 space-y-3">
                <CheckCircle2 className="w-10 h-10 text-emerald-400 mx-auto" />
                <h3 className="text-base font-semibold text-white">No Assigned Tasks Matching Filters</h3>
                <p className="text-xs max-w-md mx-auto text-slate-400">
                  You are currently up to date on maintenance operations in your service area.
                  New tasks will appear automatically when network alerts trigger dispatch.
                </p>
              </div>
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
                {filteredTasks.map((t) => (
                  <div
                    key={t.task_id}
                    className={`bg-[#162032] border rounded-2xl p-5 space-y-4 hover:border-blue-500/50 transition-all shadow-md flex flex-col justify-between ${
                      t.severity === 'CRITICAL' ? 'border-red-500/30' : 'border-slate-800'
                    }`}
                  >
                    <div>
                      {/* Top Badges */}
                      <div className="flex items-center justify-between gap-2 mb-3">
                        <span className="text-[11px] font-mono text-slate-400 bg-[#0f172a] px-2 py-0.5 rounded-md border border-slate-800">
                          {t.task_id}
                        </span>
                        <div className="flex items-center gap-1.5">
                          <span className={`text-[10px] font-bold px-2 py-0.5 rounded-full ${
                            t.severity === 'CRITICAL'
                              ? 'bg-red-500/20 text-red-400 border border-red-500/30'
                              : 'bg-amber-500/20 text-amber-400 border border-amber-500/30'
                          }`}>
                            {t.severity}
                          </span>
                          <span className={`text-[10px] font-semibold px-2 py-0.5 rounded-full ${
                            t.status === 'COMPLETED'
                              ? 'bg-emerald-500/20 text-emerald-400 border border-emerald-500/30'
                              : t.status === 'IN_PROGRESS'
                              ? 'bg-blue-500/20 text-blue-400 border border-blue-500/30'
                              : t.status === 'ACCEPTED'
                              ? 'bg-purple-500/20 text-purple-400 border border-purple-500/30'
                              : 'bg-slate-700 text-slate-300'
                          }`}>
                            {t.status}
                          </span>
                        </div>
                      </div>

                      {/* Locality & Tower */}
                      <div className="space-y-1">
                        <h3 className="text-base font-bold text-white flex items-center justify-between">
                          <span>{t.locality}</span>
                          <span className="text-xs font-mono text-blue-400 font-semibold">{t.tower_id}</span>
                        </h3>
                        <p className="text-xs text-slate-400 flex items-center gap-1.5">
                          <MapPin className="w-3.5 h-3.5 text-slate-500 shrink-0" />
                          <span>District: {t.district}</span>
                          {t.distance_km !== null && (
                            <span className="text-blue-400 font-semibold font-mono">
                              ({t.distance_km} km away)
                            </span>
                          )}
                        </p>
                      </div>

                      {/* Diagnostic Snippet */}
                      <div className="mt-3 p-2.5 bg-[#0f172a] border border-slate-800/80 rounded-xl">
                        <div className="text-[10px] uppercase font-semibold text-slate-400 tracking-wider mb-1 flex items-center gap-1">
                          <Zap className="w-3 h-3 text-purple-400" /> GenAI Diagnostic Focus
                        </div>
                        <p className="text-xs text-slate-300 line-clamp-2 leading-relaxed">
                          {t.genai_diagnosis?.split('\n')[0] || 'Hardware alignment and link verification required.'}
                        </p>
                      </div>

                      {/* Recovery Status Indicator */}
                      {t.status === 'COMPLETED' && (
                        <div className={`mt-3 p-2.5 rounded-xl border text-xs flex items-center gap-2 ${
                          t.recovery_status === 'VERIFIED_RECOVERED'
                            ? 'bg-emerald-500/10 border-emerald-500/30 text-emerald-300'
                            : 'bg-amber-500/10 border-amber-500/30 text-amber-300'
                        }`}>
                          {t.recovery_status === 'VERIFIED_RECOVERED' ? (
                            <CheckCircle2 className="w-4 h-4 shrink-0 text-emerald-400" />
                          ) : (
                            <Clock className="w-4 h-4 shrink-0 text-amber-400" />
                          )}
                          <div className="text-[11px] leading-tight">
                            <div className="font-semibold">{t.recovery_status}</div>
                            <div className="opacity-80 text-[10px] mt-0.5 line-clamp-1">{t.recovery_verification_notes}</div>
                          </div>
                        </div>
                      )}
                    </div>

                    {/* Action Button */}
                    <button
                      onClick={() => setSelectedTask(t)}
                      className="w-full mt-4 bg-slate-800 hover:bg-blue-600 hover:text-white text-slate-200 border border-slate-700 hover:border-blue-500 font-semibold py-2 rounded-xl text-xs transition-colors flex items-center justify-center gap-1.5 shadow-sm"
                    >
                      <span>Open Task Detail & AI Checklist</span>
                      <ChevronRight className="w-4 h-4" />
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {/* VIEW: MY MAINTENANCE HISTORY */}
        {activeView === 'history' && (
          <div className="space-y-4">
            <div className="bg-[#162032] border border-slate-800 rounded-2xl p-6">
              <h2 className="text-lg font-bold text-white mb-1">My Submitted Maintenance Reports</h2>
              <p className="text-xs text-slate-400 mb-4">Complete audit trail of site interventions and telemetry restorations performed by your account.</p>

              {historyReports.length === 0 ? (
                <div className="text-center py-8 text-slate-500 text-xs">No historical reports submitted yet.</div>
              ) : (
                <div className="space-y-4">
                  {historyReports.map((r) => (
                    <div key={r.report_id} className="bg-[#0f172a] border border-slate-800 rounded-xl p-4 space-y-3">
                      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-slate-800/80 pb-2.5">
                        <div className="flex items-center gap-2">
                          <span className="text-xs font-mono font-bold text-blue-400">{r.report_id}</span>
                          <span className="text-xs text-slate-400">Tower: <b className="text-white">{r.tower_id}</b></span>
                        </div>
                        <span className="text-[11px] text-slate-500">{new Date(r.submitted_at).toLocaleString()}</span>
                      </div>
                      <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
                        <div>
                          <span className="text-[11px] font-semibold text-slate-400 uppercase">Field Observations:</span>
                          <p className="text-slate-200 mt-0.5">{r.observations}</p>
                        </div>
                        <div>
                          <span className="text-[11px] font-semibold text-slate-400 uppercase">Actions Performed:</span>
                          <p className="text-slate-200 mt-0.5">{r.actions_performed}</p>
                        </div>
                      </div>
                      {r.replacement_parts && (
                        <div className="text-xs bg-[#162032] p-2 rounded-lg">
                          <span className="text-[10px] text-slate-400 font-semibold uppercase">Replaced Components: </span>
                          <span className="text-slate-300">{r.replacement_parts}</span>
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        )}
      </main>

      {/* TASK DETAIL & WORKFLOW MODAL */}
      {selectedTask && (
        <div className="fixed inset-0 bg-black/80 backdrop-blur-sm z-50 flex items-center justify-center p-4 overflow-y-auto">
          <div className="bg-[#162032] border border-slate-700 rounded-3xl w-full max-w-4xl max-h-[90vh] overflow-y-auto shadow-2xl p-6 md:p-8 space-y-6">
            {/* Modal Header */}
            <div className="flex items-start justify-between border-b border-slate-800 pb-4">
              <div>
                <div className="flex items-center gap-2 mb-1">
                  <span className="text-xs font-mono bg-blue-500/20 text-blue-400 border border-blue-500/30 px-2 py-0.5 rounded-md font-semibold">
                    {selectedTask.task_id}
                  </span>
                  <span className="text-xs font-mono text-slate-500">Incident: {selectedTask.incident_id}</span>
                </div>
                <h2 className="text-xl font-bold text-white flex items-center gap-2">
                  <span>{selectedTask.locality}</span>
                  <span className="text-sm font-mono text-blue-400">({selectedTask.tower_id})</span>
                </h2>
                <p className="text-xs text-slate-400 mt-0.5">
                  District: {selectedTask.district} | Priority: <b className="text-red-400">{selectedTask.priority}</b> | Status: <b className="text-blue-400">{selectedTask.status}</b>
                </p>
              </div>

              <button
                onClick={() => setSelectedTask(null)}
                className="p-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-300 text-xs font-bold"
              >
                ✕ Close
              </button>
            </div>

            {/* LIVE TELEMETRY SNAPSHOT & COORDINATE INTEGRITY */}
            <div className="bg-[#0f172a] border border-slate-800 rounded-2xl p-4">
              <div className="flex items-center justify-between mb-3">
                <h4 className="text-xs font-semibold text-slate-300 uppercase tracking-wider flex items-center gap-1.5">
                  <Radio className="w-3.5 h-3.5 text-blue-400" /> Live Tower Telemetry & Location Fidelity
                </h4>
                {selectedTower && (
                  <span className="text-[10px] text-slate-500">
                    Coords: {selectedTower.latitude?.toFixed(4)}, {selectedTower.longitude?.toFixed(4)} ({selectedTower.coordinate_type})
                  </span>
                )}
              </div>

              {selectedTower ? (
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
                  <div className="bg-[#162032] p-2.5 rounded-xl border border-slate-800/80">
                    <span className="text-[10px] text-slate-400">Carrier Signal</span>
                    <div className="text-base font-bold text-white mt-1">{selectedTower.signal_strength} dBm</div>
                    <span className="text-[9px] text-slate-500">Nominal: &gt;= -85.0</span>
                  </div>
                  <div className="bg-[#162032] p-2.5 rounded-xl border border-slate-800/80">
                    <span className="text-[10px] text-slate-400">Round-Trip Latency</span>
                    <div className="text-base font-bold text-white mt-1">{selectedTower.latency} ms</div>
                    <span className="text-[9px] text-slate-500">Nominal: &lt;= 50.0</span>
                  </div>
                  <div className="bg-[#162032] p-2.5 rounded-xl border border-slate-800/80">
                    <span className="text-[10px] text-slate-400">Data Throughput</span>
                    <div className="text-base font-bold text-white mt-1">{selectedTower.throughput} Mbps</div>
                    <span className="text-[9px] text-slate-500">Nominal: &gt;= 20.0</span>
                  </div>
                  <div className="bg-[#162032] p-2.5 rounded-xl border border-slate-800/80">
                    <span className="text-[10px] text-slate-400">Straight-Line Distance</span>
                    <div className="text-base font-bold text-blue-400 mt-1">
                      {selectedTower.distance_km !== null ? `${selectedTower.distance_km} km` : 'Location unavailable'}
                    </div>
                    <span className="text-[9px] text-slate-500">From live GPS</span>
                  </div>
                </div>
              ) : (
                <div className="text-xs text-slate-500 py-2">Loading tower telemetry...</div>
              )}
            </div>

            {/* GENAI DIAGNOSTIC REPORT FOR FIELD TECHNICIANS */}
            <div className="bg-gradient-to-br from-[#162032] to-[#121c2d] border border-blue-500/30 rounded-2xl p-5 space-y-4 shadow-lg shadow-blue-500/5">
              <div className="flex items-center justify-between border-b border-slate-800/80 pb-3">
                <div className="flex items-center gap-2">
                  <div className="w-7 h-7 bg-purple-500/20 border border-purple-500/40 rounded-lg flex items-center justify-center">
                    <Zap className="w-4 h-4 text-purple-400" />
                  </div>
                  <div>
                    <h3 className="text-sm font-bold text-white">GenAI Field Technician Diagnostic Brief</h3>
                    <p className="text-[11px] text-slate-400">Empirically derived from calibrated network telemetry and ML inference</p>
                  </div>
                </div>
                <span className="text-[10px] bg-purple-500/20 text-purple-300 border border-purple-500/40 px-2 py-0.5 rounded-full font-mono">
                  Advisory Mode
                </span>
              </div>

              {/* Diagnosis Body */}
              <div className="text-xs text-slate-300 space-y-3 font-sans leading-relaxed whitespace-pre-wrap bg-[#0f172a] p-4 rounded-xl border border-slate-800 font-mono text-[11px]">
                {selectedTask.genai_diagnosis}
              </div>

              {/* Interactive Troubleshooting Checklist */}
              {selectedTask.genai_checklist && selectedTask.genai_checklist.length > 0 && (
                <div className="space-y-2 pt-2">
                  <h4 className="text-xs font-semibold text-slate-300 flex items-center gap-1.5 uppercase tracking-wider">
                    <CheckSquare className="w-3.5 h-3.5 text-blue-400" /> Ordered Troubleshooting Checklist
                  </h4>
                  <div className="space-y-1.5">
                    {selectedTask.genai_checklist.map((item, idx) => (
                      <div
                        key={idx}
                        onClick={() => setCheckedChecklist(prev => ({ ...prev, [idx]: !prev[idx] }))}
                        className={`flex items-start gap-2.5 p-2.5 rounded-xl border cursor-pointer text-xs transition-colors ${
                          checkedChecklist[idx]
                            ? 'bg-emerald-500/10 border-emerald-500/30 text-emerald-200'
                            : 'bg-[#0f172a] border-slate-800 text-slate-300 hover:border-slate-700'
                        }`}
                      >
                        {checkedChecklist[idx] ? (
                          <CheckSquare className="w-4 h-4 text-emerald-400 shrink-0 mt-0.5" />
                        ) : (
                          <Square className="w-4 h-4 text-slate-500 shrink-0 mt-0.5" />
                        )}
                        <span className={checkedChecklist[idx] ? 'line-through opacity-70' : ''}>{item}</span>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>

            {/* TASK LIFECYCLE WORKFLOW CONTROLS */}
            <div className="bg-[#0f172a] border border-slate-800 rounded-2xl p-5 space-y-4">
              <h3 className="text-xs font-bold text-white uppercase tracking-wider flex items-center gap-2">
                <Wrench className="w-4 h-4 text-blue-400" /> Operational Task Progression
              </h3>

              {/* Progression Buttons based on current status */}
              {selectedTask.status === 'ASSIGNED' && (
                <div className="flex flex-col sm:flex-row items-center justify-between gap-3 p-4 bg-blue-500/10 border border-blue-500/30 rounded-xl">
                  <div>
                    <div className="text-xs font-bold text-white">Task Assigned to You</div>
                    <div className="text-[11px] text-slate-400">Accept this work order to commence mobilization to the tower site.</div>
                  </div>
                  <button
                    onClick={() => handleAcceptTask(selectedTask.task_id)}
                    className="w-full sm:w-auto px-5 py-2.5 bg-blue-600 hover:bg-blue-500 text-white font-semibold rounded-xl text-xs transition-colors shadow-lg shadow-blue-600/30"
                  >
                    Accept Work Order
                  </button>
                </div>
              )}

              {selectedTask.status === 'ACCEPTED' && (
                <div className="flex flex-col sm:flex-row items-center justify-between gap-3 p-4 bg-purple-500/10 border border-purple-500/30 rounded-xl">
                  <div>
                    <div className="text-xs font-bold text-white">Work Order Accepted</div>
                    <div className="text-[11px] text-slate-400">Mark yourself en route to broadcast travel status to the NOC.</div>
                  </div>
                  <button
                    onClick={() => handleUpdateStatus(selectedTask.task_id, 'EN_ROUTE', 'Technician mobilized and en route to cell site.')}
                    className="w-full sm:w-auto px-5 py-2.5 bg-purple-600 hover:bg-purple-500 text-white font-semibold rounded-xl text-xs transition-colors shadow-lg shadow-purple-600/30 flex items-center gap-1.5"
                  >
                    <Navigation className="w-3.5 h-3.5" />
                    <span>Mark En Route</span>
                  </button>
                </div>
              )}

              {selectedTask.status === 'EN_ROUTE' && (
                <div className="flex flex-col sm:flex-row items-center justify-between gap-3 p-4 bg-amber-500/10 border border-amber-500/30 rounded-xl">
                  <div>
                    <div className="text-xs font-bold text-white">En Route to Cell Site</div>
                    <div className="text-[11px] text-slate-400">Once on site at the tower coordinates, commence diagnostic and repair work.</div>
                  </div>
                  <button
                    onClick={() => handleUpdateStatus(selectedTask.task_id, 'IN_PROGRESS', 'Arrived at tower site. Physical inspection started.')}
                    className="w-full sm:w-auto px-5 py-2.5 bg-amber-600 hover:bg-amber-500 text-white font-semibold rounded-xl text-xs transition-colors shadow-lg shadow-amber-600/30 flex items-center gap-1.5"
                  >
                    <Wrench className="w-3.5 h-3.5" />
                    <span>Commence Work (In Progress)</span>
                  </button>
                </div>
              )}

              {/* Maintenance Report Form for IN_PROGRESS tasks */}
              {selectedTask.status === 'IN_PROGRESS' && (
                <form onSubmit={handleSubmitReport} className="space-y-4 pt-2">
                  <div className="p-3 bg-blue-500/10 border border-blue-500/20 rounded-xl text-xs text-blue-300">
                    Record your diagnostic findings and hardware maintenance actions performed on site before requesting completion.
                  </div>

                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    <div>
                      <label className="block text-xs font-semibold text-slate-300 mb-1">Diagnostic Observations (What did you find?)</label>
                      <textarea
                        required
                        rows={3}
                        value={reportForm.observations}
                        onChange={(e) => setReportForm(prev => ({ ...prev, observations: e.target.value }))}
                        placeholder="e.g. Coaxial feeder boot weatherproofing cracked. Measured VSWR 1.84. Microwave dish mechanically deflected."
                        className="w-full bg-[#162032] border border-slate-700 rounded-xl p-3 text-xs text-white focus:outline-none focus:border-blue-500 font-sans"
                      />
                    </div>

                    <div>
                      <label className="block text-xs font-semibold text-slate-300 mb-1">Maintenance Actions Performed</label>
                      <textarea
                        required
                        rows={3}
                        value={reportForm.actions_performed}
                        onChange={(e) => setReportForm(prev => ({ ...prev, actions_performed: e.target.value }))}
                        placeholder="e.g. Replaced damaged 1/2-inch RF jumper, applied cold-shrink wrap, swept feeder return loss to 22 dB."
                        className="w-full bg-[#162032] border border-slate-700 rounded-xl p-3 text-xs text-white focus:outline-none focus:border-blue-500 font-sans"
                      />
                    </div>
                  </div>

                  <div className="grid grid-cols-1 sm:grid-cols-4 gap-3">
                    <div className="sm:col-span-2">
                      <label className="block text-xs font-semibold text-slate-300 mb-1">Replacement Parts Swapped</label>
                      <input
                        type="text"
                        value={reportForm.replacement_parts}
                        onChange={(e) => setReportForm(prev => ({ ...prev, replacement_parts: e.target.value }))}
                        placeholder="e.g. RF Coaxial Jumper 2m, LC SFP 10G Transceiver"
                        className="w-full bg-[#162032] border border-slate-700 rounded-xl p-2.5 text-xs text-white focus:outline-none focus:border-blue-500"
                      />
                    </div>
                    <div>
                      <label className="block text-xs font-semibold text-slate-300 mb-1">Post-Test Signal (dBm)</label>
                      <input
                        type="number"
                        step="0.1"
                        value={reportForm.post_signal}
                        onChange={(e) => setReportForm(prev => ({ ...prev, post_signal: e.target.value }))}
                        placeholder="-78.0"
                        className="w-full bg-[#162032] border border-slate-700 rounded-xl p-2.5 text-xs text-white focus:outline-none focus:border-blue-500 font-mono"
                      />
                    </div>
                    <div>
                      <label className="block text-xs font-semibold text-slate-300 mb-1">Post-Test Latency (ms)</label>
                      <input
                        type="number"
                        step="0.1"
                        value={reportForm.post_latency}
                        onChange={(e) => setReportForm(prev => ({ ...prev, post_latency: e.target.value }))}
                        placeholder="32.0"
                        className="w-full bg-[#162032] border border-slate-700 rounded-xl p-2.5 text-xs text-white focus:outline-none focus:border-blue-500 font-mono"
                      />
                    </div>
                  </div>

                  <div className="flex justify-end gap-3 pt-2">
                    <button
                      type="submit"
                      disabled={isSubmittingReport}
                      className="px-6 py-2.5 bg-emerald-600 hover:bg-emerald-500 text-white font-semibold rounded-xl text-xs transition-colors shadow-lg shadow-emerald-600/30 flex items-center gap-2 disabled:opacity-50"
                    >
                      {isSubmittingReport ? <RefreshCw className="w-4 h-4 animate-spin" /> : <Send className="w-4 h-4" />}
                      <span>Submit Maintenance Report & Complete</span>
                    </button>
                  </div>
                </form>
              )}

              {/* Completed Task View & Network Recovery Status */}
              {selectedTask.status === 'COMPLETED' && (
                <div className="space-y-3">
                  <div className="p-4 bg-emerald-500/10 border border-emerald-500/30 rounded-xl flex items-start gap-3">
                    <CheckCircle2 className="w-5 h-5 text-emerald-400 shrink-0 mt-0.5" />
                    <div>
                      <div className="text-xs font-bold text-white">Maintenance Work Completed</div>
                      <p className="text-xs text-slate-300 mt-1">Field report has been safely persisted and logged in the shared NOC database.</p>
                    </div>
                  </div>

                  {/* Empirical Verification Banner */}
                  <div className={`p-4 rounded-xl border flex items-start gap-3 ${
                    selectedTask.recovery_status === 'VERIFIED_RECOVERED'
                      ? 'bg-emerald-500/20 border-emerald-500/40 text-emerald-200'
                      : 'bg-amber-500/20 border-amber-500/40 text-amber-200'
                  }`}>
                    {selectedTask.recovery_status === 'VERIFIED_RECOVERED' ? (
                      <CheckCircle2 className="w-5 h-5 text-emerald-400 shrink-0 mt-0.5" />
                    ) : (
                      <AlertTriangle className="w-5 h-5 text-amber-400 shrink-0 mt-0.5" />
                    )}
                    <div>
                      <div className="text-xs font-bold uppercase tracking-wider">
                        Recovery Status: {selectedTask.recovery_status}
                      </div>
                      <p className="text-xs mt-1 leading-relaxed">
                        {selectedTask.recovery_verification_notes}
                      </p>
                      <div className="text-[10px] opacity-75 mt-2">
                        Per NOC policy: A task is not marked resolved solely because the technician clicked completed.
                        Live telemetry measurements must meet nominal 3GPP standards.
                      </div>
                    </div>
                  </div>
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

