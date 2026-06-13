import { request } from './api';

export interface LoginData {
  username: string;
  password: string;
}

export interface LoginResponse {
  access_token: string;
  token_type: string;
  user: {
    id: number;
    username: string;
    email: string;
    full_name: string | null;
    role: string;
    is_active: boolean;
  };
}

export interface DashboardStats {
  total_devices: number;
  online_devices: number;
  offline_devices: number;
  today_changes: number;
  critical_changes: number;
  pending_tickets: number;
  failed_rollbacks: number;
  avg_health_score: number;
  monthly_drift_rate: number;
  rollback_success_rate: number;
  unauthorized_changes: number;
}

export const authApi = {
  login: (data: LoginData) =>
    request.post<LoginResponse>('/auth/login', new URLSearchParams(data)),
  getMe: () => request.get('/auth/me'),
  changePassword: (data: { old_password: string; new_password: string }) =>
    request.post('/auth/change-password', data),
};

export const dashboardApi = {
  getStats: () => request.get<DashboardStats>('/reports/dashboard'),
};
