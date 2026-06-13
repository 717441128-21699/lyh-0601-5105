import os
import io
import zipfile
import gzip
from typing import Optional, List, Tuple
from datetime import datetime, timedelta
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, desc, func

from app.models.device import Device
from app.models.snapshot import ConfigSnapshot, SnapshotStatus
from app.models.user import User
from app.core.config import settings
from app.core.utils import now_utc, format_bytes
from app.services.audit_service import AuditService
from app.services.snapshot_service import SnapshotService
from app.models.audit import AuditAction
from app.core.logging import logger


class BackupService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.audit_service = AuditService(db)
        self.snapshot_service = SnapshotService(db)

        os.makedirs(settings.BACKUP_DIR, exist_ok=True)

    async def archive_device_snapshots(self, device_id: int, days: int = 30) -> int:
        cutoff = now_utc() - timedelta(days=days)
        result = await self.db.execute(
            select(ConfigSnapshot).where(
                and_(
                    ConfigSnapshot.device_id == device_id,
                    ConfigSnapshot.collected_at < cutoff,
                    ConfigSnapshot.is_archived == False,
                    ConfigSnapshot.status == SnapshotStatus.SUCCESS
                )
            )
        )
        snapshots = result.scalars().all()

        count = 0
        for snapshot in snapshots:
            archived = await self.snapshot_service.archive_snapshot(snapshot.id)
            if archived:
                count += 1

        logger.info(f"设备 {device_id} 归档 {count} 个快照")
        return count

    async def archive_all_devices(self, days: int = 30) -> int:
        result = await self.db.execute(select(Device.id).where(Device.is_archived == False))
        device_ids = [row[0] for row in result.all()]

        total = 0
        for device_id in device_ids:
            total += await self.archive_device_snapshots(device_id, days)

        return total

    async def export_snapshot(self, snapshot_id: int, user: User) -> Optional[Tuple[str, str, bytes]]:
        snapshot = await self.snapshot_service.get_by_id(snapshot_id)
        if not snapshot:
            return None

        device = await self.db.get(Device, snapshot.device_id)
        filename = f"{device.hostname if device else 'device'}_{snapshot.version}.cfg"
        content = snapshot.config_content.encode('utf-8')

        await self.audit_service.log(
            action=AuditAction.EXPORT,
            resource_type="snapshot",
            resource_id=str(snapshot_id),
            description=f"导出配置快照 {snapshot.version}",
            user=user,
            details={"device_id": snapshot.device_id, "filename": filename}
        )

        return filename, "text/plain", content

    async def export_device_history(
        self,
        device_id: int,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        user: Optional[User] = None
    ) -> Optional[Tuple[str, bytes]]:
        device = await self.db.get(Device, device_id)
        if not device:
            return None

        query = select(ConfigSnapshot).where(
            and_(
                ConfigSnapshot.device_id == device_id,
                ConfigSnapshot.status == SnapshotStatus.SUCCESS
            )
        )
        if start_date:
            query = query.where(ConfigSnapshot.collected_at >= start_date)
        if end_date:
            query = query.where(ConfigSnapshot.collected_at <= end_date)

        query = query.order_by(ConfigSnapshot.collected_at)
        result = await self.db.execute(query)
        snapshots = result.scalars().all()

        if not snapshots:
            return None

        zip_buffer = io.BytesIO()
        with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zipf:
            for snapshot in snapshots:
                filename = f"{snapshot.version}.cfg"
                zipf.writestr(filename, snapshot.config_content)

        zip_buffer.seek(0)
        zip_content = zip_buffer.read()

        filename = f"{device.hostname}_config_history.zip"

        if user:
            await self.audit_service.log(
                action=AuditAction.EXPORT,
                resource_type="device_history",
                resource_id=str(device_id),
                description=f"导出设备 {device.hostname} 配置历史",
                user=user,
                details={"snapshots_count": len(snapshots)}
            )

        return filename, zip_content

    async def query_snapshots(
        self,
        device_id: Optional[int] = None,
        hostname: Optional[str] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        skip: int = 0,
        limit: int = 50
    ) -> Tuple[int, List[ConfigSnapshot]]:
        query = select(ConfigSnapshot)
        conditions = [ConfigSnapshot.status == SnapshotStatus.SUCCESS]

        if device_id:
            conditions.append(ConfigSnapshot.device_id == device_id)
        if hostname:
            device_subq = select(Device.id).where(Device.hostname.ilike(f"%{hostname}%")).scalar_subquery()
            conditions.append(ConfigSnapshot.device_id.in_(device_subq))
        if start_date:
            conditions.append(ConfigSnapshot.collected_at >= start_date)
        if end_date:
            conditions.append(ConfigSnapshot.collected_at <= end_date)

        query = query.where(and_(*conditions))

        count_query = select(func.count()).select_from(query.subquery())
        total = await self.db.execute(count_query)
        total_count = total.scalar_one()

        query = query.order_by(desc(ConfigSnapshot.collected_at)).offset(skip).limit(limit)
        result = await self.db.execute(query)
        snapshots = result.scalars().all()

        return total_count, list(snapshots)

    async def get_backup_stats(self) -> dict:
        total_snapshots = await self.db.execute(
            select(func.count(ConfigSnapshot.id))
        )
        total_count = total_snapshots.scalar_one() or 0

        archived_query = await self.db.execute(
            select(func.count(ConfigSnapshot.id)).where(ConfigSnapshot.is_archived == True)
        )
        archived_count = archived_query.scalar_one() or 0

        total_size_query = await self.db.execute(
            select(func.coalesce(func.sum(ConfigSnapshot.config_size), 0))
        )
        total_size = total_size_query.scalar_one() or 0

        today_start = datetime.combine(datetime.now().date(), datetime.min.time())
        today_query = await self.db.execute(
            select(func.count(ConfigSnapshot.id)).where(ConfigSnapshot.collected_at >= today_start)
        )
        today_count = today_query.scalar_one() or 0

        return {
            "total_snapshots": total_count,
            "archived_count": archived_count,
            "total_size": total_size,
            "total_size_formatted": format_bytes(total_size),
            "today_count": today_count
        }
