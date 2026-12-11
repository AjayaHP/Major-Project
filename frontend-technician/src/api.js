import axios from 'axios';

export const API_BASE = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000';

const api = axios.create({
  baseURL: API_BASE,
  headers: {
    'Content-Type': 'application/json',
  },
});

api.interceptors.request.use((config) => {
  const token = localStorage.getItem('tech_token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

export const authApi = {
  login: async (username, password) => {
    const res = await api.post('/api/auth/login', { username, password });
    if (res.data && res.data.access_token) {
      localStorage.setItem('tech_token', res.data.access_token);
      localStorage.setItem('tech_user', JSON.stringify(res.data.user));
    }
    return res.data;
  },

  logout: async () => {
    try {
      await api.post('/api/auth/logout');
    } catch (e) {
      // Ignore network errors on logout
    }
    localStorage.removeItem('tech_token');
    localStorage.removeItem('tech_user');
  },

  getMe: async () => {
    const res = await api.get('/api/auth/me');
    return res.data;
  },

  getStoredUser: () => {
    try {
      const u = localStorage.getItem('tech_user');
      return u ? JSON.parse(u) : null;
    } catch {
      return null;
    }
  },

  getToken: () => localStorage.getItem('tech_token'),
};

export const taskApi = {
  getMyTasks: async (statusFilter = null) => {
    const params = statusFilter && statusFilter !== 'ALL' ? { status: statusFilter } : {};
    const res = await api.get('/api/technicians/my-tasks', { params });
    return res.data;
  },

  getTaskDetail: async (taskId) => {
    const res = await api.get(`/api/technicians/tasks/${taskId}`);
    return res.data;
  },

  getTaskTower: async (taskId) => {
    const res = await api.get(`/api/technicians/tasks/${taskId}/tower`);
    return res.data;
  },

  acceptTask: async (taskId) => {
    const res = await api.post(`/api/technicians/tasks/${taskId}/accept`);
    return res.data;
  },

  updateStatus: async (taskId, status, notes = '') => {
    const res = await api.post(`/api/technicians/tasks/${taskId}/status`, { status, notes });
    return res.data;
  },

  submitReport: async (taskId, reportData) => {
    const res = await api.post(`/api/technicians/tasks/${taskId}/report`, reportData);
    return res.data;
  },

  getMyHistory: async () => {
    const res = await api.get('/api/technicians/my-history');
    return res.data;
  },

  updateLocation: async (latitude, longitude, sharingEnabled) => {
    const res = await api.post('/api/technicians/my-location', {
      latitude,
      longitude,
      sharing_enabled: sharingEnabled,
    });
    return res.data;
  },

  updateDutyStatus: async (status, isAvailable) => {
    const res = await api.post('/api/technicians/my-status', {
      status,
      is_available: isAvailable,
    });
    return res.data;
  },
};

export default api;

