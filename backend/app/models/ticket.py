from datetime import datetime
from sqlalchemy import Column, Integer, String, Boolean, DateTime, Text, Enum, ForeignKey, JSON, Float
from sqlalchemy.orm import relationship
import enum

from app.core.database import Base


class TicketType(str, enum.Enum):
    ROLLBACK = "rollback"
    COMPLIANCE = "compliance"
    REVIEW = "review"
    INCIDENT = "incident"


class TicketStatus(str, enum.Enum):
    PENDING_APPROVAL = "pending_approval"
    APPROVED = "approved"
    REJECTED = "rejected"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    ESCALATED = "escalated"
    CLOSED = "closed"


class TicketPriority(str, enum.Enum):
    P0 = "P0"
    P1 = "P1"
    P2 = "P2"
    P3 = "P3"


class Ticket(Base):
    __tablename__ = "tickets"

    id = Column(Integer, primary_key=True, index=True)
    ticket_no = Column(String(30), unique=True, nullable=False, index=True)
    ticket_type = Column(Enum(TicketType), nullable=False, index=True)
    title = Column(String(300), nullable=False)
    description = Column(Text)

    device_id = Column(Integer, ForeignKey("devices.id", ondelete="CASCADE"), nullable=False, index=True)
    snapshot_id = Column(Integer, ForeignKey("config_snapshots.id"))

    priority = Column(Enum(TicketPriority), default=TicketPriority.P2, nullable=False, index=True)
    status = Column(Enum(TicketStatus), default=TicketStatus.PENDING_APPROVAL, nullable=False, index=True)
    risk_level = Column(String(20))

    creator_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    approver_id = Column(Integer, ForeignKey("users.id"))
    assignee_id = Column(Integer, ForeignKey("users.id"))

    approval_comment = Column(Text)
    rollback_snapshot_id = Column(Integer, ForeignKey("config_snapshots.id"))
    rollback_started_at = Column(DateTime)
    rollback_completed_at = Column(DateTime)
    rollback_verified = Column(Boolean, default=False)
    rollback_error = Column(Text)
    rollback_duration_seconds = Column(Integer)

    deadline = Column(DateTime)
    escalated_at = Column(DateTime)
    escalation_count = Column(Integer, default=0)
    last_reminder_at = Column(DateTime)

    approval_time = Column(DateTime)
    completion_time = Column(DateTime)

    extra_data = Column(JSON, default=dict)

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    device = relationship("Device", back_populates="tickets")
    creator = relationship("User", back_populates="created_tickets", foreign_keys=[creator_id])
    approver = relationship("User", back_populates="approved_tickets", foreign_keys=[approver_id])
    assignee = relationship("User", back_populates="assigned_tickets", foreign_keys=[assignee_id])
    changes = relationship("ConfigChange", back_populates="ticket")
    approvals = relationship("TicketApproval", back_populates="ticket", cascade="all, delete-orphan")


class TicketApproval(Base):
    __tablename__ = "ticket_approvals"

    id = Column(Integer, primary_key=True, index=True)
    ticket_id = Column(Integer, ForeignKey("tickets.id", ondelete="CASCADE"), nullable=False, index=True)
    approver_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    action = Column(String(20), nullable=False)
    comment = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    ticket = relationship("Ticket", back_populates="approvals")
