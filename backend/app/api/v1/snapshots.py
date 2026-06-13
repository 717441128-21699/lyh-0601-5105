from typing import Optional, List
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import PlainTextResponse, StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User
from app.models.snapshot import SnapshotStatus
from app.schemas.snapshot import (
    SnapshotResponse, SnapshotDetailResponse, SnapshotListResponse,
    ConfigDiffResponse, DiffLine, ChangeResponse, ChangeListResponse
)
from app.models.change import ChangeType, RiskLevel, ChangeModule
from app.services.snapshot_service import SnapshotService
from app.services.change_service import ChangeService
from app.services.device_service import DeviceService
from app.services.backup_service import BackupService
from app.services.diff_engine import ConfigDiffEngine

router = APIRouter(prefix="/snapshots", tags=["配置快照"])


@router.get("", response_model=SnapshotListResponse)
async def list_snapshots(
    device_id: Optional[int] = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    status: Optional[SnapshotStatus] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    hostname: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    if hostname or start_date or end_date:
        backup_service = BackupService(db)
        total, snapshots = await backup_service.query_snapshots(
            device_id=device_id, hostname=hostname,
            start_date=start_date, end_date=end_date,
            skip=skip, limit=limit
        )
    else:
        service = SnapshotService(db)
        total, snapshots = await service.list_snapshots(
            device_id=device_id, skip=skip, limit=limit, status=status
        )
    return SnapshotListResponse(
        total=total,
        items=[SnapshotResponse.model_validate(s) for s in snapshots]
    )


@router.get("/history/export")
async def export_device_history(
    device_id: int,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    backup_service = BackupService(db)
    sd = datetime.fromisoformat(start_date) if start_date else None
    ed = datetime.fromisoformat(end_date) if end_date else None
    result = await backup_service.export_device_history(
        device_id=device_id, start_date=sd, end_date=ed, user=current_user
    )
    if not result:
        raise HTTPException(status_code=404, detail="未找到配置快照")
    filename, content = result
    return StreamingResponse(
        iter([content]),
        media_type="application/zip",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )


@router.get("/changes/list", response_model=ChangeListResponse)
async def list_changes(
    device_id: Optional[int] = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    risk_level: Optional[RiskLevel] = None,
    module: Optional[ChangeModule] = None,
    change_type: Optional[ChangeType] = None,
    is_unauthorized: Optional[bool] = None,
    has_ticket: Optional[bool] = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    service = ChangeService(db)
    total, changes, summary = await service.list_changes(
        device_id=device_id, skip=skip, limit=limit,
        risk_level=risk_level, module=module, change_type=change_type,
        is_unauthorized=is_unauthorized, has_ticket=has_ticket
    )
    return ChangeListResponse(
        total=total,
        items=[ChangeResponse.model_validate(c) for c in changes],
        summary=summary
    )


@router.get("/changes/{change_id}", response_model=ChangeResponse)
async def get_change(
    change_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    service = ChangeService(db)
    change = await service.get_by_id(change_id)
    if not change:
        raise HTTPException(status_code=404, detail="变更不存在")
    return ChangeResponse.model_validate(change)


@router.get("/{snapshot_id}", response_model=SnapshotDetailResponse)
async def get_snapshot(
    snapshot_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    service = SnapshotService(db)
    snapshot = await service.get_by_id(snapshot_id)
    if not snapshot:
        raise HTTPException(status_code=404, detail="快照不存在")
    return SnapshotDetailResponse.model_validate(snapshot)


@router.get("/{snapshot_id}/raw")
async def get_snapshot_raw(
    snapshot_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    service = SnapshotService(db)
    snapshot = await service.get_by_id(snapshot_id)
    if not snapshot:
        raise HTTPException(status_code=404, detail="快照不存在")
    return PlainTextResponse(snapshot.config_content)


@router.get("/{snapshot_id}/diff", response_model=ConfigDiffResponse)
async def get_snapshot_diff(
    snapshot_id: int,
    compare_to: Optional[int] = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    snapshot_service = SnapshotService(db)
    diff_engine = ConfigDiffEngine()

    new_snapshot = await snapshot_service.get_by_id(snapshot_id)
    if not new_snapshot:
        raise HTTPException(status_code=404, detail="快照不存在")

    if compare_to:
        old_snapshot = await snapshot_service.get_by_id(compare_to)
    else:
        old_snapshot = await snapshot_service.get_by_id(new_snapshot.parent_id) if new_snapshot.parent_id else None

    old_config = old_snapshot.config_content if old_snapshot else ""
    diffs = diff_engine.compute_diff(old_config, new_snapshot.config_content)
    summary = diff_engine.summarize_diff(diffs)

    return ConfigDiffResponse(
        old_snapshot_id=old_snapshot.id if old_snapshot else None,
        new_snapshot_id=new_snapshot.id,
        old_version=old_snapshot.version if old_snapshot else None,
        new_version=new_snapshot.version,
        total_changes=summary["total"],
        added=summary["added"],
        modified=summary["modified"],
        deleted=summary["deleted"],
        lines=[DiffLine(
            change_type=d.change_type,
            line_number_old=d.line_number_old,
            line_number_new=d.line_number_new,
            old_content=d.old_content,
            new_content=d.new_content,
            context_before=d.context_before,
            context_after=d.context_after
        ) for d in diffs]
    )


@router.get("/{snapshot_id}/export")
async def export_snapshot(
    snapshot_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    backup_service = BackupService(db)
    result = await backup_service.export_snapshot(snapshot_id, current_user)
    if not result:
        raise HTTPException(status_code=404, detail="快照不存在")

    filename, content_type, content = result
    return StreamingResponse(
        iter([content]),
        media_type=content_type,
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )
