import { request } from './api';

export interface Report {
  id: number;
  report_type: 'daily_compliance' | 'monthly_health' | 'custom';
  title: string;
  report_date: string;
  period_start: string | null;
  period_end: string | null;
  summary: Record<string, any>;
  statistics: Record<string, any>;
  trends: Record<string, any>;
  pdf_path: string | null;
  excel_path: string | null;
  generated_by: string;
  file_size: number | null;
  created_at: string;
}

export interface HealthScore {
  id: number;
  device_id: number;
  score: number;
  month: string;
  drift_count: number;
  drift_rate: number;
  rollback_success_rate: number;
  avg_recovery_seconds: number;
  unauthorized_changes: number;
  critical_risk_count: number;
  needs_review: boolean;
  review_ticket_id: number | null;
  created_at: string;
}

export interface AuditLog {
  id: number;
  user_id: number | null;
  username: string | null;
  action: string;
  resource_type: string;
  resource_id: string | null;
  description: string | null;
  details: Record<string, any>;
  ip_address: string | null;
  status: string;
  error_message: string | null;
  created_at: string;
}

export const reportApi = {
  list: (params?: Record<string, any>) =>
    request.get<{ total: number; items: Report[] }>('/reports', { params }),
  get: (id: number) => request.get<Report>(`/reports/${id}`),
  generate: (data: { report_type: string; period_start?: string; period_end?: string }) =>
    request.post<Report>('/reports/generate', data),
  getHealthScores: (params?: Record<string, any>) =>
    request.get<{ total: number; items: HealthScore[] }>('/reports/health-scores', { params }),
  getAuditLogs: (params?: Record<string, any>) =>
    request.get<{ total: number; items: AuditLog[] }>('/reports/audit/logs', { params }),
  getBackupStats: () => request.get<Record<string, any>>('/reports/backup/stats'),
};
