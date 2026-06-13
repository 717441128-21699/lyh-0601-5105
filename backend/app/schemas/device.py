from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field

from app.models.device import DeviceType, DeviceStatus, DeviceImportance


class DeviceBase(BaseModel):
    hostname: str = Field(..., min_length=1, max_length=100)
    ip_address: str
    device_type: DeviceType
    vendor: Optional[str] = None
    model: Optional[str] = None
    software_version: Optional[str] = None
    importance: DeviceImportance = DeviceImportance.MEDIUM
    location: Optional[str] = None
    rack: Optional[str] = None
    site: Optional[str] = None
    description: Optional[str] = None
    tags: List[str] = []
    is_monitored: bool = True


class DeviceCreate(DeviceBase):
    username: Optional[str] = None
    password: Optional[str] = None
    enable_password: Optional[str] = None
    connection_type: str = "ssh"
    port: int = 22


class DeviceUpdate(BaseModel):
    hostname: Optional[str] = None
    ip_address: Optional[str] = None
    device_type: Optional[DeviceType] = None
    vendor: Optional[str] = None
    model: Optional[str] = None
    software_version: Optional[str] = None
    importance: Optional[DeviceImportance] = None
    status: Optional[DeviceStatus] = None
    location: Optional[str] = None
    rack: Optional[str] = None
    site: Optional[str] = None
    description: Optional[str] = None
    tags: Optional[List[str]] = None
    username: Optional[str] = None
    password: Optional[str] = None
    enable_password: Optional[str] = None
    connection_type: Optional[str] = None
    port: Optional[int] = None
    is_monitored: Optional[bool] = None


class DeviceResponse(DeviceBase):
    id: int
    status: DeviceStatus
    last_scanned_at: Optional[datetime] = None
    last_successful_scan: Optional[datetime] = None
    drift_count_month: int = 0
    drift_count_total: int = 0
    health_score: int = 100
    is_archived: bool = False
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class DeviceListResponse(BaseModel):
    total: int
    items: List[DeviceResponse]


class DeviceScanRequest(BaseModel):
    device_ids: Optional[List[int]] = None
    all_devices: bool = False
