from datetime import datetime
from sqlalchemy import Column, Integer, String, Boolean, DateTime, Text, Enum, ForeignKey, JSON, Float
from sqlalchemy.orm import relationship
import enum

from app.core.database import Base


class ChangeType(str, enum.Enum):
    ADDED = "added"
    MODIFIED = "modified"
    DELETED = "deleted"


class RiskLevel(str, enum.Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFO = "info"


class ChangeModule(str, enum.Enum):
    INTERFACE = "interface"
    ROUTING = "routing"
    SECURITY = "security"
    ACL = "acl"
    NAT = "nat"
    VPN = "vpn"
    QOS = "qos"
    SYSTEM = "system"
    USER = "user"
    SNMP = "snmp"
    LOGGING = "logging"
    NTP = "ntp"
    DNS = "dns"
    OTHER = "other"


class ConfigChange(Base):
    __tablename__ = "config_changes"

    id = Column(Integer, primary_key=True, index=True)
    device_id = Column(Integer, ForeignKey("devices.id", ondelete="CASCADE"), nullable=False, index=True)
    old_snapshot_id = Column(Integer, ForeignKey("config_snapshots.id"), index=True)
    new_snapshot_id = Column(Integer, ForeignKey("config_snapshots.id"), nullable=False, index=True)

    change_type = Column(Enum(ChangeType), nullable=False)
    risk_level = Column(Enum(RiskLevel), default=RiskLevel.INFO, nullable=False, index=True)
    risk_score = Column(Float, default=0.0)
    module = Column(Enum(ChangeModule), default=ChangeModule.OTHER, nullable=False)

    line_number_old = Column(Integer)
    line_number_new = Column(Integer)
    old_content = Column(Text)
    new_content = Column(Text)
    context_before = Column(JSON, default=list)
    context_after = Column(JSON, default=list)

    matched_patterns = Column(JSON, default=list)
    is_unauthorized = Column(Boolean, default=False)
    description = Column(Text)

    ticket_id = Column(Integer, ForeignKey("tickets.id"), nullable=True, index=True)

    detected_at = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)
    reviewed_at = Column(DateTime)
    reviewed_by = Column(Integer, ForeignKey("users.id"))

    device = relationship("Device", back_populates="changes")
    old_snapshot = relationship("ConfigSnapshot", back_populates="changes_from", foreign_keys=[old_snapshot_id])
    new_snapshot = relationship("ConfigSnapshot", back_populates="changes_to", foreign_keys=[new_snapshot_id])
    ticket = relationship("Ticket", back_populates="changes")
