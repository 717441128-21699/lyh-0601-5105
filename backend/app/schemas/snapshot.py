from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel

from app.models.snapshot import SnapshotStatus
from app.models.change import ChangeType, RiskLevel, ChangeModule


class SnapshotBase(BaseModel):
    pass


class SnapshotResponse(BaseModel):
    id: int
    device_id: int
    version: str
    config_hash: str
    config_size: Optional[int] = None
    line_count: Optional[int] = None
    status: SnapshotStatus
    error_message: Optional[str] = None
    collected_at: datetime
    collected_by: str
    is_archived: bool
    archive_path: Optional[str] = None

    class Config:
        from_attributes = True


class SnapshotDetailResponse(SnapshotResponse):
    config_content: str


class SnapshotListResponse(BaseModel):
    total: int
    items: List[SnapshotResponse]


class DiffLine(BaseModel):
    change_type: ChangeType
    line_number_old: Optional[int] = None
    line_number_new: Optional[int] = None
    old_content: Optional[str] = None
    new_content: Optional[str] = None
    context_before: List[str] = []
    context_after: List[str] = []


class ConfigDiffResponse(BaseModel):
    old_snapshot_id: Optional[int] = None
    new_snapshot_id: int
    old_version: Optional[str] = None
    new_version: str
    total_changes: int
    added: int
    modified: int
    deleted: int
    lines: List[DiffLine]


class ChangeBase(BaseModel):
    pass


class ChangeResponse(BaseModel):
    id: int
    device_id: int
    old_snapshot_id: Optional[int] = None
    new_snapshot_id: int
    change_type: ChangeType
    risk_level: RiskLevel
    risk_score: float
    module: ChangeModule
    line_number_old: Optional[int] = None
    line_number_new: Optional[int] = None
    old_content: Optional[str] = None
    new_content: Optional[str] = None
    matched_patterns: List[str] = []
    is_unauthorized: bool = False
    description: Optional[str] = None
    ticket_id: Optional[int] = None
    detected_at: datetime

    class Config:
        from_attributes = True


class ChangeListResponse(BaseModel):
    total: int
    items: List[ChangeResponse]
    summary: dict = {}
