from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field

from app.models.ticket import TicketType, TicketStatus, TicketPriority


class TicketBase(BaseModel):
    title: str = Field(..., max_length=300)
    description: Optional[str] = None
    device_id: int
    ticket_type: TicketType = TicketType.ROLLBACK
    priority: TicketPriority = TicketPriority.P2


class TicketCreate(TicketBase):
    snapshot_id: Optional[int] = None
    rollback_snapshot_id: Optional[int] = None
    risk_level: Optional[str] = None
    assignee_id: Optional[int] = None
    deadline: Optional[datetime] = None
    change_ids: List[int] = []


class TicketUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    priority: Optional[TicketPriority] = None
    status: Optional[TicketStatus] = None
    assignee_id: Optional[int] = None
    deadline: Optional[datetime] = None


class TicketApprovalRequest(BaseModel):
    action: str
    comment: Optional[str] = None


class TicketApprovalResponse(BaseModel):
    id: int
    ticket_id: int
    approver_id: int
    action: str
    comment: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


class TicketResponse(BaseModel):
    id: int
    ticket_no: str
    ticket_type: TicketType
    title: str
    description: Optional[str] = None
    device_id: int
    snapshot_id: Optional[int] = None
    priority: TicketPriority
    status: TicketStatus
    risk_level: Optional[str] = None
    creator_id: int
    approver_id: Optional[int] = None
    assignee_id: Optional[int] = None
    rollback_snapshot_id: Optional[int] = None
    rollback_started_at: Optional[datetime] = None
    rollback_completed_at: Optional[datetime] = None
    rollback_verified: bool = False
    rollback_duration_seconds: Optional[int] = None
    deadline: Optional[datetime] = None
    escalated_at: Optional[datetime] = None
    escalation_count: int = 0
    created_at: datetime
    updated_at: datetime
    approvals: List[TicketApprovalResponse] = []

    class Config:
        from_attributes = True


class TicketListResponse(BaseModel):
    total: int
    items: List[TicketResponse]
