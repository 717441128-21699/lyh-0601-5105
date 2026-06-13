import { request } from './api';

export interface Snapshot {
  id: number;
  device_id: number;
  version: string;
  config_hash: string;
  config_size: number | null;
  line_count: number | null;
  status: 'success' | 'failed' | 'pending';
  error_message: string | null;
  collected_at: string;
  collected_by: string;
  is_archived: boolean;
  archive_path: string | null;
}

export interface SnapshotDetail extends Snapshot {
  config_content: string;
}

export interface DiffLine {
  change_type: 'added' | 'modified' | 'deleted';
  line_number_old: number | null;
  line_number_new: number | null;
  old_content: string | null;
  new_content: string | null;
  context_before: string[];
  context_after: string[];
}

export interface ConfigDiff {
  old_snapshot_id: number | null;
  new_snapshot_id: number;
  old_version: string | null;
  new_version: string;
  total_changes: number;
  added: number;
  modified: number;
  deleted: number;
  lines: DiffLine[];
}

export interface Change {
  id: number;
  device_id: number;
  old_snapshot_id: number | null;
  new_snapshot_id: number;
  change_type: 'added' | 'modified' | 'deleted';
  risk_level: 'critical' | 'high' | 'medium' | 'low' | 'info';
  risk_score: number;
  module: string;
  line_number_old: number | null;
  line_number_new: number | null;
  old_content: string | null;
  new_content: string | null;
  matched_patterns: string[];
  is_unauthorized: boolean;
  description: string | null;
  ticket_id: number | null;
  detected_at: string;
}

export interface ChangeListResponse {
  total: number;
  items: Change[];
  summary: Record<string, any>;
}

export const snapshotApi = {
  list: (params?: Record<string, any>) =>
    request.get<{ total: number; items: Snapshot[] }>('/snapshots', { params }),
  get: (id: number) => request.get<SnapshotDetail>(`/snapshots/${id}`),
  getDiff: (id: number, compareTo?: number) =>
    request.get<ConfigDiff>(`/snapshots/${id}/diff`, {
      params: compareTo ? { compare_to: compareTo } : undefined,
    }),
  listChanges: (params?: Record<string, any>) =>
    request.get<ChangeListResponse>('/snapshots/changes/list', { params }),
  getChange: (id: number) => request.get<Change>(`/snapshots/changes/${id}`),
  exportHistory: (deviceId: number, startDate?: string, endDate?: string) => {
    const params: Record<string, any> = { device_id: deviceId };
    if (startDate) params.start_date = startDate;
    if (endDate) params.end_date = endDate;
    return `/api/v1/snapshots/history/export?${new URLSearchParams(params).toString()}`;
  },
};
