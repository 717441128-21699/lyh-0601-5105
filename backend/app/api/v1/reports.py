from typing import Optional, List
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse, StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user, require_role
from app.models.user import User, UserRole
from app.models.report import ReportType
from app.schemas.report import (
    ReportResponse, ReportListResponse, ReportGenerateRequest,
    HealthScoreResponse, AuditLogResponse, AuditLogListResponse, DashboardStats
)
from app.models.audit import AuditAction
from app.services.report_service import ReportService
from app.services.audit_service import AuditService
from app.services.backup_service import BackupService
from app.services.device_service import DeviceService
from app.services.change_service import ChangeService
from app.services.ticket_service import TicketService

router = APIRouter(prefix="/reports", tags=["报告与审计"])


@router.get("", response_model=ReportListResponse)
async def list_reports(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    report_type: Optional[ReportType] = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    service = ReportService(db)
    total, reports = await service.list_reports(
        skip=skip, limit=limit, report_type=report_type
    )
    return ReportListResponse(
        total=total,
        items=[ReportResponse.model_validate(r) for r in reports]
    )


@router.get("/{report_id}", response_model=ReportResponse)
async def get_report(
    report_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    service = ReportService(db)
    report = await service.db.get(Report, report_id) if False else None
    from app.models.report import Report
    result = await service.db.execute(select(Report).where(Report.id == report_id))
    report = result.scalar_one_or_none()
    if not report:
        raise HTTPException(status_code=404, detail="报告不存在")
    return ReportResponse.model_validate(report)


@router.get("/{report_id}/download")
async def download_report(
    report_id: int,
    format: str = Query("pdf", pattern="^(pdf|excel)$"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    from app.models.report import Report
    from sqlalchemy import select

    result = await db.execute(select(Report).where(Report.id == report_id))
    report = result.scalar_one_or_none()
    if not report:
        raise HTTPException(status_code=404, detail="报告不存在")

    file_path = report.pdf_path if format == "pdf" else report.excel_path
    if not file_path or not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="报告文件不存在")

    import os
    filename = os.path.basename(file_path)
    media_type = "application/pdf" if format == "pdf" else "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

    return FileResponse(
        file_path,
        media_type=media_type,
        filename=filename
    )


@router.post("/generate", response_model=ReportResponse, status_code=201)
async def generate_report(
    data: ReportGenerateRequest,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.MANAGER)),
    db: AsyncSession = Depends(get_db)
):
    import os
    service = ReportService(db)
    if data.report_type == ReportType.DAILY_COMPLIANCE:
        report = await service.generate_daily_compliance_report()
    else:
        raise HTTPException(status_code=400, detail="暂不支持该报告类型")
    return ReportResponse.model_validate(report)


@router.get("/health-scores")
async def get_health_scores(
    month: Optional[str] = None,
    device_id: Optional[int] = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    service = ReportService(db)
    total, scores = await service.get_health_scores(
        month=month, device_id=device_id, skip=skip, limit=limit
    )
    return {
        "total": total,
        "items": [HealthScoreResponse.model_validate(s) for s in scores]
    }


@router.get("/audit/logs", response_model=AuditLogListResponse)
async def get_audit_logs(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    user_id: Optional[int] = None,
    action: Optional[AuditAction] = None,
    resource_type: Optional[str] = None,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.MANAGER)),
    db: AsyncSession = Depends(get_db)
):
    service = AuditService(db)
    total, logs = await service.list_logs(
        skip=skip, limit=limit, user_id=user_id,
        action=action, resource_type=resource_type
    )
    return AuditLogListResponse(
        total=total,
        items=[AuditLogResponse.model_validate(l) for l in logs]
    )


@router.get("/backup/stats")
async def get_backup_stats(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    service = BackupService(db)
    return await service.get_backup_stats()


@router.get("/dashboard")
async def get_dashboard_stats(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    from datetime import datetime, timedelta

    device_service = DeviceService(db)
    change_service = ChangeService(db)
    ticket_service = TicketService(db)

    device_stats = await device_service.get_statistics()
    today_changes = await change_service.get_today_changes()
    ticket_stats = await ticket_service.get_statistics()

    from app.models.change import ConfigChange, RiskLevel
    from app.models.audit import AuditLog
    from sqlalchemy import select, and_, func

    critical_q = await db.execute(
        select(func.count(ConfigChange.id)).where(
            and_(
                ConfigChange.risk_level == RiskLevel.CRITICAL,
                ConfigChange.detected_at >= datetime.combine(datetime.now().date(), datetime.min.time())
            )
        )
    )
    critical_changes = critical_q.scalar_one() or 0

    unauthorized_q = await db.execute(
        select(func.count(ConfigChange.id)).where(ConfigChange.is_unauthorized == True)
    )
    unauthorized_changes = unauthorized_q.scalar_one() or 0

    return DashboardStats(
        total_devices=device_stats["total"],
        online_devices=device_stats["online"],
        offline_devices=device_stats["offline"],
        today_changes=today_changes,
        critical_changes=critical_changes,
        pending_tickets=ticket_stats.get("pending_approval", 0) + ticket_stats.get("in_progress", 0),
        failed_rollbacks=ticket_stats.get("failed", 0),
        avg_health_score=device_stats["avg_health_score"],
        monthly_drift_rate=0.0,
        rollback_success_rate=ticket_stats.get("rollback_success_rate", 100.0),
        unauthorized_changes=unauthorized_changes
    )
