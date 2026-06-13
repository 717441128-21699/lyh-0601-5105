import { request } from './api';

export interface Device {
  id: number;
  hostname: string;
  ip_address: string;
  device_type: 'router' | 'switch' | 'firewall' | 'loadbalancer' | 'wireless' | 'other';
  vendor: string | null;
  model: string | null;
  software_version: string | null;
  importance: 'critical' | 'high' | 'medium' | 'low';
  status: 'online' | 'offline' | 'maintenance' | 'error';
  location: string | null;
  rack: string | null;
  site: string | null;
  description: string | null;
  tags: string[];
  is_monitored: boolean;
  last_scanned_at: string | null;
  last_successful_scan: string | null;
  drift_count_month: number;
  drift_count_total: number;
  health_score: number;
  is_archived: boolean;
  created_at: string;
  updated_at: string;
}

export interface DeviceCreate {
  hostname: string;
  ip_address: string;
  device_type: Device['device_type'];
  vendor?: string;
  model?: string;
  software_version?: string;
  importance?: Device['importance'];
  location?: string;
  rack?: string;
  site?: string;
  description?: string;
  tags?: string[];
  is_monitored?: boolean;
  username?: string;
  password?: string;
  enable_password?: string;
  connection_type?: string;
  port?: number;
}

export interface DeviceUpdate extends Partial<DeviceCreate> {
  status?: Device['status'];
}

export interface DeviceListResponse {
  total: number;
  items: Device[];
}

export interface DeviceStats {
  total: number;
  online: number;
  offline: number;
  error: number;
  critical: number;
  avg_health_score: number;
  by_type: Record<string, number>;
}

export const deviceApi = {
  list: (params?: Record<string, any>) =>
    request.get<DeviceListResponse>('/devices', { params }),
  get: (id: number) => request.get<Device>(`/devices/${id}`),
  create: (data: DeviceCreate) => request.post<Device>('/devices', data),
  update: (id: number, data: DeviceUpdate) => request.put<Device>(`/devices/${id}`, data),
  delete: (id: number) => request.delete(`/devices/${id}`),
  getStats: () => request.get<DeviceStats>('/devices/stats/summary'),
  scan: (data: { device_ids?: number[]; all_devices?: boolean }) =>
    request.post('/devices/scan', data),
};
