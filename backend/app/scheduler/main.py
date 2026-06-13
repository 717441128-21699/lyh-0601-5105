import asyncio
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from app.core.logging import logger
from app.core.config import settings
from app.worker.tasks import (
    batch_scan_devices_task,
    check_and_escalate_tickets_task,
    generate_daily_report_task,
    calculate_monthly_health_scores_task,
    archive_old_snapshots_task
)


async def run_job(job_func, job_name: str, **kwargs):
    try:
        logger.info(f"执行定时任务: {job_name}")
        result = await job_func({}, **kwargs)
        logger.info(f"定时任务 {job_name} 完成: {result}")
    except Exception as e:
        logger.error(f"定时任务 {job_name} 执行失败: {str(e)}", exc_info=True)


async def main():
    logger.info("启动 Scheduler 进程...")

    scheduler = AsyncIOScheduler(timezone="Asia/Shanghai")

    scheduler.add_job(
        lambda: asyncio.create_task(run_job(batch_scan_devices_task, "每日全量设备扫描")),
        CronTrigger(hour=2, minute=0),
        id="daily_full_scan",
        name="每日凌晨2点全量扫描所有设备",
        replace_existing=True
    )

    scheduler.add_job(
        lambda: asyncio.create_task(run_job(batch_scan_devices_task, "每小时增量扫描")),
        CronTrigger(minute=0),
        id="hourly_scan",
        name="每小时增量扫描",
        replace_existing=True
    )

    scheduler.add_job(
        lambda: asyncio.create_task(run_job(check_and_escalate_tickets_task, "超期工单检查")),
        CronTrigger(minute="*/30"),
        id="ticket_escalation_check",
        name="每30分钟检查超期工单并催办",
        replace_existing=True
    )

    scheduler.add_job(
        lambda: asyncio.create_task(run_job(generate_daily_report_task, "生成每日合规报告")),
        CronTrigger(hour=3, minute=0),
        id="daily_compliance_report",
        name="每日凌晨3点生成合规报告",
        replace_existing=True
    )

    scheduler.add_job(
        lambda: asyncio.create_task(run_job(calculate_monthly_health_scores_task, "月度健康评分")),
        CronTrigger(day=1, hour=4, minute=0),
        id="monthly_health_score",
        name="每月1日凌晨4点计算健康评分",
        replace_existing=True
    )

    scheduler.add_job(
        lambda: asyncio.create_task(run_job(archive_old_snapshots_task, "归档旧快照", days=30)),
        CronTrigger(day_of_week="sun", hour=5, minute=0),
        id="weekly_archive",
        name="每周日凌晨5点归档30天前的快照",
        replace_existing=True
    )

    scheduler.start()
    logger.info("Scheduler 已启动，等待执行定时任务...")

    while True:
        await asyncio.sleep(60)


if __name__ == "__main__":
    asyncio.run(main())
