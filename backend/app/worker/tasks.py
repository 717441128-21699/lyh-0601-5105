import asyncio
import sys
import os
from typing import Optional

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from app.core.database import AsyncSessionLocal
from app.core.logging import logger
from app.core.utils import chunk_list
from app.core.config import settings


async def scan_device(device_id: int):
    from app.services.device_service import DeviceService
    from app.services.snapshot_service import SnapshotService
    from app.services.change_service import ChangeService
    from app.services.ticket_service import TicketService
    from app.services.notification_service import NotificationService
    from app.models.user import User, UserRole
    from sqlalchemy import select

    async with AsyncSessionLocal() as db:
        try:
            device_service = DeviceService(db)
            snapshot_service = SnapshotService(db)
            change_service = ChangeService(db)
            ticket_service = TicketService(db)
            notification = NotificationService()

            device = await device_service.get_by_id(device_id)
            if not device:
                logger.warning(f"设备 {device_id} 不存在，跳过扫描")
                return {"success": False, "error": "device not found"}

            if not device.is_monitored or device.is_archived:
                return {"success": True, "skipped": True}

            logger.info(f"开始扫描设备: {device.hostname} ({device.ip_address})")

            old_snapshot = await snapshot_service.get_latest_for_device(device.id)
            new_snapshot, has_changes = await snapshot_service.collect_and_save(device)

            if new_snapshot.status.value == "failed":
                await device_service.update_scan_status(device.id, False, new_snapshot.error_message)
                return {"success": False, "error": new_snapshot.error_message}

            await device_service.update_scan_status(device.id, True)

            if has_changes and old_snapshot:
                changes, summary = await change_service.detect_and_save_changes(
                    device, old_snapshot, new_snapshot
                )

                logger.info(f"设备 {device.hostname} 检测到 {len(changes)} 处配置变更")

                admin_q = await db.execute(select(User).where(User.role == UserRole.ADMIN).limit(1))
                admin = admin_q.scalar_one_or_none()
                if admin and changes:
                    await ticket_service.create_from_changes(
                        device, changes, summary, admin
                    )

                has_unauthorized = any(c.is_unauthorized for c in changes)
                if has_unauthorized:
                    await notification.notify_unauthorized_change(
                        device.hostname,
                        device.ip_address,
                        len(changes),
                        summary.get("max_risk_level", "info")
                    )

            return {
                "success": True,
                "device": device.hostname,
                "has_changes": has_changes,
                "snapshot_id": new_snapshot.id
            }

        except Exception as e:
            logger.error(f"扫描设备 {device_id} 异常: {str(e)}", exc_info=True)
            return {"success": False, "error": str(e)}


async def batch_scan_devices(device_ids: Optional[list] = None):
    from app.services.device_service import DeviceService

    if not device_ids:
        async with AsyncSessionLocal() as db:
            device_service = DeviceService(db)
            devices = await device_service.get_all_monitored()
            device_ids = [d.id for d in devices]

    logger.info(f"开始批量扫描 {len(device_ids)} 个设备")

    batches = chunk_list(device_ids, settings.SCAN_BATCH_SIZE)

    results = []
    for batch in batches:
        tasks = [scan_device(device_id) for device_id in batch]
        batch_results = await asyncio.gather(*tasks, return_exceptions=True)
        results.extend(batch_results)
        await asyncio.sleep(0.5)

    success_count = sum(1 for r in results if isinstance(r, dict) and r.get("success"))
    logger.info(f"批量扫描完成: 成功 {success_count}/{len(device_ids)}")

    return {"total": len(device_ids), "success": success_count}


async def check_and_escalate_tickets():
    from app.services.ticket_service import TicketService

    async with AsyncSessionLocal() as db:
        ticket_service = TicketService(db)
        count = await ticket_service.check_and_escalate_overdue()
        logger.info(f"工单催办检查完成，升级 {count} 个工单")
        return {"escalated": count}


async def generate_daily_report():
    from app.services.report_service import ReportService

    async with AsyncSessionLocal() as db:
        report_service = ReportService(db)
        report = await report_service.generate_daily_compliance_report()
        logger.info(f"生成每日合规报告: {report.title}")
        return {"report_id": report.id, "title": report.title}


async def calculate_monthly_health_scores():
    from app.services.report_service import ReportService
    from datetime import datetime

    async with AsyncSessionLocal() as db:
        report_service = ReportService(db)
        month = datetime.now().strftime("%Y-%m")
        scores = await report_service.calculate_monthly_health_scores(month)
        logger.info(f"计算月度健康评分完成，共 {len(scores)} 台设备")
        return {"month": month, "devices": len(scores)}


async def archive_old_snapshots(days: int = 30):
    from app.services.backup_service import BackupService

    async with AsyncSessionLocal() as db:
        backup_service = BackupService(db)
        count = await backup_service.archive_all_devices(days=days)
        logger.info(f"归档旧快照完成，共 {count} 个")
        return {"archived": count}


if __name__ == "__main__":
    asyncio.run(batch_scan_devices())
