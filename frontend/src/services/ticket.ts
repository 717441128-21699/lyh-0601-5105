import { request } from './api';

export interface TicketApproval {
  id: number;
  ticket_id: number;
  approver_id: number;
  action: string;
  comment: string | null;
  created_at: string;
}

export interface Ticket {
  id: number;
  ticket_no: string;
  ticket_type: 'rollback' | 'compliance' | 'review' | 'incident';
  title: string;
  description: string | null;
  device_id: number;
  snapshot_id: number | null;
  priority: 'P0' | 'P1' | 'P2' | 'P3';
  status:
    | 'pending_approval'
    | 'approved'
    | 'rejected'
    | 'in_progress'
    | 'completed'
    | 'failed'
    | 'escalated'
    | 'closed';
  risk_level: string | null;
  creator_id: number;
  approver_id: number | null;
  assignee_id: number | null;
  rollback_snapshot_id: number | null;
  rollback_started_at: string | null;
  rollback_completed_at: string | null;
  rollback_verified: boolean;
  rollback_duration_seconds: number | null;
  deadline: string | null;
  escalated_at: string | null;
  escalation_count: number;
  created_at: string;
  updated_at: string;
  approvals: TicketApproval[];
}

export interface TicketCreate {
  title: string;
  description?: string;
  device_id: number;
  ticket_type?: Ticket['ticket_type'];
  priority?: Ticket['priority'];
  snapshot_id?: number;
  rollback_snapshot_id?: number;
  risk_level?: string;
  assignee_id?: number;
  deadline?: string;
  change_ids?: number[];
}

export interface TicketUpdate {
  title?: string;
  description?: string;
  priority?: Ticket['priority'];
  status?: Ticket['status'];
  assignee_id?: number;
  deadline?: string;
}

export interface TicketListResponse {
  total: number;
  items: Ticket[];
}

export const ticketApi = {
  list: (params?: Record<string, any>) =>
    request.get<TicketListResponse>('/tickets', { params }),
  get: (id: number) => request.get<Ticket>(`/tickets/${id}`),
  create: (data: TicketCreate) => request.post<Ticket>('/tickets', data),
  update: (id: number, data: TicketUpdate) =>
    request.put<Ticket>(`/tickets/${id}`, data),
  approve: (id: number, data: { action: string; comment?: string }) =>
    request.post<Ticket>(`/tickets/${id}/approve`, data),
  rollback: (id: number) =>
    request.post<{ success: boolean; error?: string; message?: string }>(
      `/tickets/${id}/rollback`
    ),
  close: (id: number) => request.post<Ticket>(`/tickets/${id}/close`),
  getStats: () => request.get<Record<string, any>>('/tickets/stats/summary'),
};
