import asyncio
import sys
import os
from typing import Optional

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from saq import Queue
from saq.job import Job
import redis.asyncio as redis

from app.core.config import settings
from app.core.database import AsyncSessionLocal, get_db
from app.core.logging import logger
from app.core.utils import chunk_list


async def scan_device_task(ctx, device_id: int):
    """扫描单个设备配置快照并检测变更"""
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


async def batch_scan_devices_task(ctx, device_ids: Optional[list] = None):
    """批量扫描设备"""
    from app.services.device_service import DeviceService

    async with AsyncSessionLocal() as db:
        device_service = DeviceService(db)
        if not device_ids:
            devices = await device_service.get_all_monitored()
            device_ids = [d.id for d in devices]

    logger.info(f"开始批量扫描 {len(device_ids)} 个设备")

    queue = get_queue()
    batches = chunk_list(device_ids, settings.SCAN_BATCH_SIZE)

    results = []
    for batch in batches:
        tasks = [scan_device_task({}, device_id) for device_id in batch]
        batch_results = await asyncio.gather(*tasks, return_exceptions=True)
        results.extend(batch_results)
        await asyncio.sleep(0.5)

    success_count = sum(1 for r in results if isinstance(r, dict) and r.get("success"))
    logger.info(f"批量扫描完成: 成功 {success_count}/{len(device_ids)}")

    return {"total": len(device_ids), "success": success_count}


async def check_and_escalate_tickets_task(ctx):
    """检查并升级超期工单"""
    from app.services.ticket_service import TicketService

    async with AsyncSessionLocal() as db:
        ticket_service = TicketService(db)
        count = await ticket_service.check_and_escalate_overdue()
        logger.info(f"工单催办检查完成，升级 {count} 个工单")
        return {"escalated": count}


async def generate_daily_report_task(ctx):
    """生成每日合规报告"""
    from app.services.report_service import ReportService

    async with AsyncSessionLocal() as db:
        report_service = ReportService(db)
        report = await report_service.generate_daily_compliance_report()
        logger.info(f"生成每日合规报告: {report.title}")
        return {"report_id": report.id, "title": report.title}


async def calculate_monthly_health_scores_task(ctx):
    """计算月度健康评分"""
    from app.services.report_service import ReportService
    from datetime import datetime

    async with AsyncSessionLocal() as db:
        report_service = ReportService(db)
        month = datetime.now().strftime("%Y-%m")
        scores = await report_service.calculate_monthly_health_scores(month)
        logger.info(f"计算月度健康评分完成，共 {len(scores)} 台设备")
        return {"month": month, "devices": len(scores)}


async def archive_old_snapshots_task(ctx, days: int = 30):
    """归档旧快照"""
    from app.services.backup_service import BackupService

    async with AsyncSessionLocal() as db:
        backup_service = BackupService(db)
        count = await backup_service.archive_all_devices(days=days)
        logger.info(f"归档旧快照完成，共 {count} 个")
        return {"archived": count}


_redis = None
_queue = None


def get_redis():
    global _redis
    if _redis is None:
        _redis = redis.from_url(settings.REDIS_URL, decode_responses=True)
    return _redis


def get_queue():
    global _queue
    if _queue is None:
        r = get_redis()
        _queue = Queue(r, name="netcmdb_tasks")
    return _queue


async def main():
    logger.info("启动 Worker 进程...")
    queue = get_queue()

    functions = {
        "scan_device": scan_device_task,
        "batch_scan_devices": batch_scan_devices_task,
        "check_and_escalate_tickets": check_and_escalate_tickets_task,
        "generate_daily_report": generate_daily_report_task,
        "calculate_monthly_health_scores": calculate_monthly_health_scores_task,
        "archive_old_snapshots": archive_old_snapshots_task,
    }

    from saq import Worker
    worker = Worker(queue, functions=functions, concurrency=settings.MAX_CONCURRENT_TASKS)
    await worker.start()


if __name__ == "__main__":
    asyncio.run(main())
