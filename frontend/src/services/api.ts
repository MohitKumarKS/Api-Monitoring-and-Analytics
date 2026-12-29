import axios from 'axios';

const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL ?? 'http://localhost:8000',
  headers: { 'Content-Type': 'application/json' },
});

api.interceptors.request.use((config) => {
  const token = localStorage.getItem('access_token');
  if (token && config.headers) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

api.interceptors.response.use(
  (res) => res,
  (err) => {
    const isAuthAttempt =
      err.config?.url?.includes('/auth/login') ||
      err.config?.url?.includes('/auth/register');
    if (err.response?.status === 401 && !isAuthAttempt) {
      localStorage.removeItem('access_token');
      localStorage.removeItem('user');
      window.location.href = '/';
    }
    return Promise.reject(err);
  }
);

// Auth
export const login = (email: string, password: string) =>
  api.post('/auth/login', { email, password });
export const register = (name: string, email: string, password: string) =>
  api.post('/auth/register', { name, email, password });
export const getMe = () => api.get('/auth/me');
export const updateProfile = (data: { name?: string; email?: string }) =>
  api.put('/auth/me', data);
export const changePassword = (data: { current_password: string; new_password: string }) =>
  api.post('/auth/change-password', data);
export const generateApiKey = () => api.post('/auth/generate-api-key');

// Dashboard
export const getDashboard = (params?: { include_simulated?: boolean; api_id?: number }) =>
  api.get('/dashboard', { params });

// APIs & Health Checks
export const getAPIs = () => api.get('/apis');
export const createAPI = (data: {
  name: string;
  base_url: string;
  description?: string;
  health_check_path?: string;
  timeout_seconds?: number;
  rate_limit_rpm?: number;
}) => api.post('/apis', data);
export const updateAPI = (
  id: number,
  data: {
    name?: string;
    base_url?: string;
    description?: string;
    health_check_path?: string;
    timeout_seconds?: number;
    rate_limit_rpm?: number;
  }
) => api.put(`/apis/${id}`, data);
export const deleteAPI = (id: number) => api.delete(`/apis/${id}`);
export const runHealthCheck = (id: number) => api.post(`/apis/${id}/health-check`);
export const getHealthChecks = (id: number, limit = 10) =>
  api.get(`/apis/${id}/health-checks`, { params: { limit } });
export const getGatewayUrl = (id: number) =>
  `${import.meta.env.VITE_API_URL ?? 'http://localhost:8000'}/gateway/${id}/`;

// Per-API Keys (Phase 3)
export const getAPIKeys = (apiId?: number) =>
  api.get('/api-keys', { params: apiId !== undefined ? { api_id: apiId } : undefined });
export const createAPIKey = (data: {
  api_id: number;
  name: string;
  rate_limit_rpm: number;
  expires_in_days?: number;
}) => api.post('/api-keys', data);
export const updateAPIKey = (
  id: number,
  data: { name?: string; rate_limit_rpm?: number; is_active?: boolean }
) => api.patch(`/api-keys/${id}`, data);
export const rotateAPIKey = (id: number) => api.post(`/api-keys/${id}/rotate`);
export const deleteAPIKey = (id: number) => api.delete(`/api-keys/${id}`);

// Logs
export const getLogs = (params: {
  search?: string;
  method?: string;
  status_group?: string;
  api_id?: number;
  page?: number;
  page_size?: number;
}) => api.get('/logs', { params });

export const simulateTraffic = () => api.post('/logs/simulate-traffic');

export const getProtectedApiDemo = () => api.get('/logs/protected-api');

export const exportLogsUrl = (params: {
  search?: string;
  method?: string;
  status_group?: string;
  api_id?: number;
}) => {
  const token = localStorage.getItem('access_token');
  const base = import.meta.env.VITE_API_URL ?? 'http://localhost:8000';
  const qs = new URLSearchParams();
  if (params.search) qs.set('search', params.search);
  if (params.method && params.method !== 'all') qs.set('method', params.method);
  if (params.status_group && params.status_group !== 'all') qs.set('status_group', params.status_group);
  if (params.api_id !== undefined) qs.set('api_id', String(params.api_id));
  return { url: `${base}/logs/export?${qs.toString()}`, token };
};

// Analytics
export const getAnalytics = (params?: {
  time_range?: '1h' | '24h' | '7d' | '30d';
  include_simulated?: boolean;
  api_id?: number;
}) => api.get('/analytics', { params });

// Alerts
export const getAlerts = () => api.get('/alerts');
export const resolveAlert = (id: number) => api.patch(`/alerts/${id}/resolve`);

// Settings
export const getSettings = () => api.get('/settings');
export const updateSettings = (data: {
  email_notifications?: boolean;
  slack_notifications?: boolean;
  alerts_enabled?: boolean;
  two_factor_auth?: boolean;
  alert_threshold?: number;
}) => api.put('/settings', data);

export default api;
