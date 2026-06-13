from datetime import datetime
from sqlalchemy import Column, Integer, String, Boolean, DateTime, Text, Enum, ForeignKey, JSON
from sqlalchemy.orm import relationship
import enum

from app.core.database import Base


class DeviceType(str, enum.Enum):
    ROUTER = "router"
    SWITCH = "switch"
    FIREWALL = "firewall"
    LOADBALANCER = "loadbalancer"
    WIRELESS = "wireless"
    OTHER = "other"


class DeviceStatus(str, enum.Enum):
    ONLINE = "online"
    OFFLINE = "offline"
    MAINTENANCE = "maintenance"
    ERROR = "error"


class DeviceImportance(str, enum.Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class Device(Base):
    __tablename__ = "devices"

    id = Column(Integer, primary_key=True, index=True)
    hostname = Column(String(100), unique=True, nullable=False, index=True)
    ip_address = Column(String(45), nullable=False, index=True)
    device_type = Column(Enum(DeviceType), nullable=False)
    vendor = Column(String(50))
    model = Column(String(100))
    software_version = Column(String(100))
    importance = Column(Enum(DeviceImportance), default=DeviceImportance.MEDIUM, nullable=False)
    status = Column(Enum(DeviceStatus), default=DeviceStatus.ONLINE, nullable=False)
    location = Column(String(200))
    rack = Column(String(50))
    site = Column(String(100))

    username = Column(String(100))
    password = Column(String(255))
    enable_password = Column(String(255))
    connection_type = Column(String(20), default="ssh")
    port = Column(Integer, default=22)

    tags = Column(JSON, default=list)
    description = Column(Text)

    last_scanned_at = Column(DateTime)
    last_successful_scan = Column(DateTime)
    scan_failure_count = Column(Integer, default=0)

    drift_count_month = Column(Integer, default=0)
    drift_count_total = Column(Integer, default=0)
    health_score = Column(Integer, default=100)

    is_monitored = Column(Boolean, default=True)
    is_archived = Column(Boolean, default=False)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    snapshots = relationship("ConfigSnapshot", back_populates="device", cascade="all, delete-orphan")
    changes = relationship("ConfigChange", back_populates="device", cascade="all, delete-orphan")
    tickets = relationship("Ticket", back_populates="device", cascade="all, delete-orphan")
    health_scores = relationship("DeviceHealthScore", back_populates="device", cascade="all, delete-orphan")
