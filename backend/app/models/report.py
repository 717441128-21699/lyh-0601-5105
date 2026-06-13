from datetime import datetime
from sqlalchemy import Column, Integer, String, Boolean, DateTime, Text, Enum, ForeignKey, JSON, Float
from sqlalchemy.orm import relationship
import enum

from app.core.database import Base


class ReportType(str, enum.Enum):
    DAILY_COMPLIANCE = "daily_compliance"
    MONTHLY_HEALTH = "monthly_health"
    CUSTOM = "custom"


class Report(Base):
    __tablename__ = "reports"

    id = Column(Integer, primary_key=True, index=True)
    report_type = Column(Enum(ReportType), nullable=False, index=True)
    title = Column(String(300), nullable=False)
    report_date = Column(DateTime, nullable=False, index=True)
    period_start = Column(DateTime)
    period_end = Column(DateTime)

    summary = Column(JSON, default=dict)
    statistics = Column(JSON, default=dict)
    trends = Column(JSON, default=dict)

    pdf_path = Column(String(500))
    excel_path = Column(String(500))

    generated_by = Column(String(100), default="system")
    file_size = Column(Integer)

    created_at = Column(DateTime, default=datetime.utcnow)


class DeviceHealthScore(Base):
    __tablename__ = "device_health_scores"

    id = Column(Integer, primary_key=True, index=True)
    device_id = Column(Integer, ForeignKey("devices.id", ondelete="CASCADE"), nullable=False, index=True)
    score = Column(Integer, nullable=False)
    month = Column(String(7), nullable=False, index=True)

    drift_count = Column(Integer, default=0)
    drift_rate = Column(Float, default=0.0)
    rollback_success_rate = Column(Float, default=100.0)
    avg_recovery_seconds = Column(Integer, default=0)
    unauthorized_changes = Column(Integer, default=0)
    critical_risk_count = Column(Integer, default=0)

    details = Column(JSON, default=dict)

    needs_review = Column(Boolean, default=False)
    review_ticket_id = Column(Integer, ForeignKey("tickets.id"))

    created_at = Column(DateTime, default=datetime.utcnow)

    device = relationship("Device", back_populates="health_scores")
