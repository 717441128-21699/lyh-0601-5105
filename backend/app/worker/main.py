import asyncio
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from app.core.logging import logger
from app.worker.tasks import (
    batch_scan_devices,
    check_and_escalate_tickets,
    generate_daily_report,
    calculate_monthly_health_scores,
    archive_old_snapshots,
)


async def main():
    logger.info("启动 Worker 进程...")

    while True:
        try:
            logger.info("Worker 执行定时扫描循环...")
            await batch_scan_devices()
            await check_and_escalate_tickets()
            await asyncio.sleep(3600)
        except Exception as e:
            logger.error(f"Worker 异常: {str(e)}", exc_info=True)
            await asyncio.sleep(60)


if __name__ == "__main__":
    asyncio.run(main())
