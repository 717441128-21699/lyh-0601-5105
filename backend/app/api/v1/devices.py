import asyncio
from typing import Optional, List
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user, require_role
from app.models.user import User, UserRole
from app.models.device import DeviceType, DeviceStatus, DeviceImportance
from app.schemas.device import (
    DeviceResponse, DeviceCreate, DeviceUpdate, DeviceListResponse, DeviceScanRequest
)
from app.services.device_service import DeviceService

router = APIRouter(prefix="/devices", tags=["设备管理"])


@router.get("", response_model=DeviceListResponse)
async def list_devices(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    search: Optional[str] = None,
    device_type: Optional[DeviceType] = None,
    status: Optional[DeviceStatus] = None,
    importance: Optional[DeviceImportance] = None,
    site: Optional[str] = None,
    is_monitored: Optional[bool] = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    service = DeviceService(db)
    total, devices = await service.list_devices(
        skip=skip, limit=limit, search=search,
        device_type=device_type, status=status, importance=importance,
        site=site, is_monitored=is_monitored
    )
    return DeviceListResponse(
        total=total,
        items=[DeviceResponse.model_validate(d) for d in devices]
    )


@router.get("/stats/summary")
async def get_device_stats(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    service = DeviceService(db)
    return await service.get_statistics()


@router.post("/scan")
async def trigger_scan(
    data: DeviceScanRequest,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.MANAGER, UserRole.ENGINEER)),
    db: AsyncSession = Depends(get_db)
):
    from app.worker.tasks import scan_device
    service = DeviceService(db)

    if data.all_devices:
        devices = await service.get_all_monitored()
        device_ids = [d.id for d in devices]
    else:
        device_ids = data.device_ids or []

    for device_id in device_ids:
        asyncio.create_task(scan_device(device_id))

    return {"message": f"已提交 {len(device_ids)} 个设备进行扫描", "device_ids": device_ids}


@router.get("/{device_id}", response_model=DeviceResponse)
async def get_device(
    device_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    service = DeviceService(db)
    device = await service.get_by_id(device_id)
    if not device:
        raise HTTPException(status_code=404, detail="设备不存在")
    return DeviceResponse.model_validate(device)


@router.post("", response_model=DeviceResponse, status_code=201)
async def create_device(
    data: DeviceCreate,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.MANAGER)),
    db: AsyncSession = Depends(get_db)
):
    service = DeviceService(db)
    try:
        device = await service.create(data, current_user)
        return DeviceResponse.model_validate(device)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.put("/{device_id}", response_model=DeviceResponse)
async def update_device(
    device_id: int,
    data: DeviceUpdate,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.MANAGER, UserRole.ENGINEER)),
    db: AsyncSession = Depends(get_db)
):
    service = DeviceService(db)
    device = await service.update(device_id, data, current_user)
    if not device:
        raise HTTPException(status_code=404, detail="设备不存在")
    return DeviceResponse.model_validate(device)


@router.delete("/{device_id}")
async def delete_device(
    device_id: int,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.MANAGER)),
    db: AsyncSession = Depends(get_db)
):
    service = DeviceService(db)
    success = await service.delete(device_id, current_user)
    if not success:
        raise HTTPException(status_code=404, detail="设备不存在")
    return {"message": "设备已归档"}
