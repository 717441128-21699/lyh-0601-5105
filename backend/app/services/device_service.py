from typing import Optional, List, Tuple
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, or_, desc, func
from sqlalchemy.orm import selectinload

from app.models.device import Device, DeviceType, DeviceStatus, DeviceImportance
from app.models.user import User
from app.schemas.device import DeviceCreate, DeviceUpdate
from app.core.utils import now_utc
from app.services.audit_service import AuditService
from app.models.audit import AuditAction


class DeviceService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.audit_service = AuditService(db)

    async def get_by_id(self, device_id: int) -> Optional[Device]:
        result = await self.db.execute(
            select(Device).where(Device.id == device_id)
        )
        return result.scalar_one_or_none()

    async def get_by_hostname(self, hostname: str) -> Optional[Device]:
        result = await self.db.execute(
            select(Device).where(Device.hostname == hostname)
        )
        return result.scalar_one_or_none()

    async def get_by_ip(self, ip_address: str) -> Optional[Device]:
        result = await self.db.execute(
            select(Device).where(Device.ip_address == ip_address)
        )
        return result.scalar_one_or_none()

    async def list_devices(
        self,
        skip: int = 0,
        limit: int = 50,
        search: Optional[str] = None,
        device_type: Optional[DeviceType] = None,
        status: Optional[DeviceStatus] = None,
        importance: Optional[DeviceImportance] = None,
        site: Optional[str] = None,
        is_monitored: Optional[bool] = None,
        is_archived: bool = False,
        tags: Optional[List[str]] = None
    ) -> Tuple[int, List[Device]]:
        query = select(Device)
        conditions = [Device.is_archived == is_archived]

        if search:
            search_pattern = f"%{search}%"
            conditions.append(
                or_(
                    Device.hostname.ilike(search_pattern),
                    Device.ip_address.ilike(search_pattern),
                    Device.model.ilike(search_pattern),
                    Device.vendor.ilike(search_pattern),
                    Device.location.ilike(search_pattern),
                )
            )
        if device_type:
            conditions.append(Device.device_type == device_type)
        if status:
            conditions.append(Device.status == status)
        if importance:
            conditions.append(Device.importance == importance)
        if site:
            conditions.append(Device.site.ilike(f"%{site}%"))
        if is_monitored is not None:
            conditions.append(Device.is_monitored == is_monitored)
        if tags:
            for tag in tags:
                conditions.append(Device.tags.contains([tag]))

        query = query.where(and_(*conditions))

        count_query = select(func.count()).select_from(query.subquery())
        total = await self.db.execute(count_query)
        total_count = total.scalar_one()

        query = query.order_by(desc(Device.created_at)).offset(skip).limit(limit)
        result = await self.db.execute(query)
        devices = result.scalars().all()

        return total_count, list(devices)

    async def create(self, data: DeviceCreate, current_user: User) -> Device:
        existing = await self.get_by_hostname(data.hostname)
        if existing:
            raise ValueError(f"设备主机名 {data.hostname} 已存在")

        device = Device(
            **data.model_dump(exclude={"tags"}),
            tags=data.tags or [],
            created_at=now_utc(),
            updated_at=now_utc()
        )
        self.db.add(device)
        await self.db.commit()
        await self.db.refresh(device)

        await self.audit_service.log(
            action=AuditAction.CREATE,
            resource_type="device",
            resource_id=str(device.id),
            description=f"创建设备 {device.hostname}",
            user=current_user,
            details={"hostname": device.hostname, "ip_address": device.ip_address}
        )

        return device

    async def update(self, device_id: int, data: DeviceUpdate, current_user: User) -> Optional[Device]:
        device = await self.get_by_id(device_id)
        if not device:
            return None

        update_data = data.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(device, field, value)

        device.updated_at = now_utc()
        await self.db.commit()
        await self.db.refresh(device)

        await self.audit_service.log(
            action=AuditAction.UPDATE,
            resource_type="device",
            resource_id=str(device.id),
            description=f"更新设备 {device.hostname}",
            user=current_user,
            details={"changes": list(update_data.keys())}
        )

        return device

    async def delete(self, device_id: int, current_user: User) -> bool:
        device = await self.get_by_id(device_id)
        if not device:
            return False

        device.is_archived = True
        device.updated_at = now_utc()
        await self.db.commit()

        await self.audit_service.log(
            action=AuditAction.DELETE,
            resource_type="device",
            resource_id=str(device.id),
            description=f"归档设备 {device.hostname}",
            user=current_user
        )

        return True

    async def get_all_monitored(self) -> List[Device]:
        result = await self.db.execute(
            select(Device).where(
                and_(
                    Device.is_monitored == True,
                    Device.is_archived == False
                )
            )
        )
        return list(result.scalars().all())

    async def update_scan_status(
        self,
        device_id: int,
        success: bool,
        error_message: Optional[str] = None
    ) -> None:
        device = await self.get_by_id(device_id)
        if not device:
            return

        device.last_scanned_at = now_utc()
        if success:
            device.last_successful_scan = now_utc()
            device.scan_failure_count = 0
            device.status = DeviceStatus.ONLINE
        else:
            device.scan_failure_count += 1
            if device.scan_failure_count >= 3:
                device.status = DeviceStatus.ERROR

        device.updated_at = now_utc()
        await self.db.commit()

    async def get_statistics(self) -> dict:
        result = await self.db.execute(
            select(
                func.count(Device.id),
                func.sum(func.case((Device.status == DeviceStatus.ONLINE, 1), else_=0)),
                func.sum(func.case((Device.status == DeviceStatus.OFFLINE, 1), else_=0)),
                func.sum(func.case((Device.status == DeviceStatus.ERROR, 1), else_=0)),
                func.sum(func.case((Device.importance == DeviceImportance.CRITICAL, 1), else_=0)),
                func.avg(Device.health_score)
            ).where(Device.is_archived == False)
        )
        row = result.first()

        type_result = await self.db.execute(
            select(Device.device_type, func.count(Device.id))
            .where(Device.is_archived == False)
            .group_by(Device.device_type)
        )
        type_counts = {str(t): c for t, c in type_result.all()}

        return {
            "total": row[0] or 0,
            "online": row[1] or 0,
            "offline": row[2] or 0,
            "error": row[3] or 0,
            "critical": row[4] or 0,
            "avg_health_score": float(row[5] or 0),
            "by_type": type_counts
        }
