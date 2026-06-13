from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel

from app.models.report import ReportType
from app.models.audit import AuditAction


class ReportBase(BaseModel):
    pass


class ReportResponse(BaseModel):
    id: int
    report_type: ReportType
    title: str
    report_date: datetime
    period_start: Optional[datetime] = None
    period_end: Optional[datetime] = None
    summary: Dict[str, Any] = {}
    statistics: Dict[str, Any] = {}
    trends: Dict[str, Any] = {}
    pdf_path: Optional[str] = None
    excel_path: Optional[str] = None
    generated_by: str
    file_size: Optional[int] = None
    created_at: datetime

    class Config:
        from_attributes = True


class ReportListResponse(BaseModel):
    total: int
    items: List[ReportResponse]


class ReportGenerateRequest(BaseModel):
    report_type: ReportType
    period_start: Optional[datetime] = None
    period_end: Optional[datetime] = None
    device_ids: Optional[List[int]] = None


class HealthScoreResponse(BaseModel):
    id: int
    device_id: int
    score: int
    month: str
    drift_count: int
    drift_rate: float
    rollback_success_rate: float
    avg_recovery_seconds: int
    unauthorized_changes: int
    critical_risk_count: int
    needs_review: bool
    review_ticket_id: Optional[int] = None
    created_at: datetime

    class Config:
        from_attributes = True


class AuditLogResponse(BaseModel):
    id: int
    user_id: Optional[int] = None
    username: Optional[str] = None
    action: AuditAction
    resource_type: str
    resource_id: Optional[str] = None
    description: Optional[str] = None
    details: Dict[str, Any] = {}
    ip_address: Optional[str] = None
    status: str
    error_message: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


class AuditLogListResponse(BaseModel):
    total: int
    items: List[AuditLogResponse]


class DashboardStats(BaseModel):
    total_devices: int = 0
    online_devices: int = 0
    offline_devices: int = 0
    today_changes: int = 0
    critical_changes: int = 0
    pending_tickets: int = 0
    failed_rollbacks: int = 0
    avg_health_score: float = 0.0
    monthly_drift_rate: float = 0.0
    rollback_success_rate: float = 0.0
    unauthorized_changes: int = 0
