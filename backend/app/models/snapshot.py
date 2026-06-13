from datetime import datetime
from sqlalchemy import Column, Integer, String, Boolean, DateTime, Text, Enum, ForeignKey, JSON, BigInteger, Index
from sqlalchemy.orm import relationship
import enum

from app.core.database import Base


class SnapshotStatus(str, enum.Enum):
    SUCCESS = "success"
    FAILED = "failed"
    PENDING = "pending"


class ConfigSnapshot(Base):
    __tablename__ = "config_snapshots"

    id = Column(Integer, primary_key=True, index=True)
    device_id = Column(Integer, ForeignKey("devices.id", ondelete="CASCADE"), nullable=False, index=True)
    version = Column(String(50), nullable=False)
    config_content = Column(Text, nullable=False)
    config_hash = Column(String(64), nullable=False, index=True)
    config_size = Column(Integer)
    line_count = Column(Integer)

    status = Column(Enum(SnapshotStatus), default=SnapshotStatus.SUCCESS, nullable=False)
    error_message = Column(Text)

    collected_at = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)
    collected_by = Column(String(100), default="system")

    is_archived = Column(Boolean, default=False)
    archive_path = Column(String(500))

    parent_id = Column(Integer, ForeignKey("config_snapshots.id"), nullable=True)

    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    device = relationship("Device", back_populates="snapshots")
    parent = relationship("ConfigSnapshot", remote_side=[id])
    changes_from = relationship("ConfigChange", back_populates="old_snapshot", foreign_keys="ConfigChange.old_snapshot_id")
    changes_to = relationship("ConfigChange", back_populates="new_snapshot", foreign_keys="ConfigChange.new_snapshot_id")

    __table_args__ = (
        Index("ix_snapshots_device_collected", "device_id", "collected_at"),
    )
