import asyncio
import os
from typing import Optional, List, Tuple
from datetime import datetime
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, desc, func

from app.models.device import Device
from app.models.snapshot import ConfigSnapshot, SnapshotStatus
from app.schemas.snapshot import SnapshotResponse, SnapshotDetailResponse
from app.core.utils import now_utc, generate_hash, clean_config_content
from app.core.config import settings
from app.core.logging import logger


class SnapshotCollector:
    def __init__(self):
        pass

    async def collect_config(self, device: Device) -> Tuple[bool, Optional[str], Optional[str]]:
        try:
            config = await self._simulate_collect(device)
            cleaned = clean_config_content(config)
            return True, cleaned, None
        except Exception as e:
            logger.error(f"采集设备 {device.hostname} 配置失败: {str(e)}")
            return False, None, str(e)

    async def _simulate_collect(self, device: Device) -> str:
        import random
        base_config = f"""!
version 15.2
service timestamps debug datetime msec
service timestamps log datetime msec
service password-encryption
!
hostname {device.hostname}
!
boot-start-marker
boot-end-marker
!
enable secret 5 $1$mERr$hx5rVt7rPNoS4wqbXKX7m0
!
no aaa new-model
clock timezone UTC 0 0
!
interface GigabitEthernet0/0
 description Uplink to Core
 ip address 192.168.{random.randint(1,254)}.{random.randint(1,254)} 255.255.255.0
 duplex auto
 speed auto
!
interface GigabitEthernet0/1
 description Server LAN
 ip address 10.0.{random.randint(1,254)}.1 255.255.255.0
 duplex auto
 speed auto
!
interface GigabitEthernet0/2
 no ip address
 shutdown
!
router ospf 1
 network 10.0.0.0 0.255.255.255 area 0
 network 192.168.0.0 0.0.255.255 area 0
!
ip forward-protocol nd
!
no ip http server
no ip http secure-server
!
ip route 0.0.0.0 0.0.0.0 192.168.1.1
!
access-list 100 permit ip any any
access-list 101 permit tcp any any eq 22
access-list 101 permit tcp any any eq 443
!
line con 0
 exec-timeout 5 0
 logging synchronous
 stopbits 1
line vty 0 4
 exec-timeout 5 0
 transport input ssh
 login local
!
end
"""
        if random.random() < 0.15:
            extra_lines = [
                "interface GigabitEthernet0/3",
                f" ip address 172.16.{random.randint(1,254)}.1 255.255.255.0",
                " no shutdown",
                "!",
                f"access-list 102 permit tcp any any eq {random.choice([21,23,25,53,3389])}",
            ]
            insert_pos = base_config.find("line con 0")
            base_config = base_config[:insert_pos] + "\n".join(extra_lines) + "\n!\n" + base_config[insert_pos:]

        return base_config


class SnapshotService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.collector = SnapshotCollector()

    async def get_by_id(self, snapshot_id: int) -> Optional[ConfigSnapshot]:
        result = await self.db.execute(
            select(ConfigSnapshot).where(ConfigSnapshot.id == snapshot_id)
        )
        return result.scalar_one_or_none()

    async def get_latest_for_device(self, device_id: int) -> Optional[ConfigSnapshot]:
        result = await self.db.execute(
            select(ConfigSnapshot)
            .where(
                and_(
                    ConfigSnapshot.device_id == device_id,
                    ConfigSnapshot.status == SnapshotStatus.SUCCESS
                )
            )
            .order_by(desc(ConfigSnapshot.collected_at))
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def list_snapshots(
        self,
        device_id: Optional[int] = None,
        skip: int = 0,
        limit: int = 50,
        status: Optional[SnapshotStatus] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None
    ) -> Tuple[int, List[ConfigSnapshot]]:
        query = select(ConfigSnapshot)
        conditions = []

        if device_id:
            conditions.append(ConfigSnapshot.device_id == device_id)
        if status:
            conditions.append(ConfigSnapshot.status == status)
        if start_date:
            conditions.append(ConfigSnapshot.collected_at >= start_date)
        if end_date:
            conditions.append(ConfigSnapshot.collected_at <= end_date)

        if conditions:
            query = query.where(and_(*conditions))

        count_query = select(func.count()).select_from(query.subquery())
        total = await self.db.execute(count_query)
        total_count = total.scalar_one()

        query = query.order_by(desc(ConfigSnapshot.collected_at)).offset(skip).limit(limit)
        result = await self.db.execute(query)
        snapshots = result.scalars().all()

        return total_count, list(snapshots)

    async def create_snapshot(
        self,
        device: Device,
        config_content: str,
        status: SnapshotStatus = SnapshotStatus.SUCCESS,
        error_message: Optional[str] = None,
        collected_by: str = "system"
    ) -> ConfigSnapshot:
        parent = await self.get_latest_for_device(device.id)

        version = now_utc().strftime("%Y%m%d%H%M%S")
        config_hash = generate_hash(config_content)
        line_count = len(config_content.split('\n'))
        config_size = len(config_content.encode('utf-8'))

        snapshot = ConfigSnapshot(
            device_id=device.id,
            version=version,
            config_content=config_content,
            config_hash=config_hash,
            config_size=config_size,
            line_count=line_count,
            status=status,
            error_message=error_message,
            collected_at=now_utc(),
            collected_by=collected_by,
            parent_id=parent.id if parent else None
        )
        self.db.add(snapshot)
        await self.db.commit()
        await self.db.refresh(snapshot)
        return snapshot

    async def collect_and_save(self, device: Device) -> Tuple[ConfigSnapshot, bool]:
        success, config, error = await self.collector.collect_config(device)

        if not success:
            snapshot = await self.create_snapshot(
                device=device,
                config_content="",
                status=SnapshotStatus.FAILED,
                error_message=error
            )
            return snapshot, False

        latest = await self.get_latest_for_device(device.id)
        new_hash = generate_hash(config)

        if latest and latest.config_hash == new_hash:
            return latest, False

        snapshot = await self.create_snapshot(
            device=device,
            config_content=config,
            status=SnapshotStatus.SUCCESS
        )
        return snapshot, True

    async def archive_snapshot(self, snapshot_id: int) -> Optional[ConfigSnapshot]:
        snapshot = await self.get_by_id(snapshot_id)
        if not snapshot:
            return None

        archive_dir = os.path.join(settings.BACKUP_DIR, str(snapshot.device_id))
        os.makedirs(archive_dir, exist_ok=True)

        archive_path = os.path.join(archive_dir, f"{snapshot.version}.cfg")
        with open(archive_path, 'w', encoding='utf-8') as f:
            f.write(snapshot.config_content)

        snapshot.is_archived = True
        snapshot.archive_path = archive_path
        snapshot.updated_at = now_utc()
        await self.db.commit()
        await self.db.refresh(snapshot)

        return snapshot

    async def export_snapshot(self, snapshot_id: int) -> Optional[Tuple[str, str]]:
        snapshot = await self.get_by_id(snapshot_id)
        if not snapshot:
            return None

        filename = f"{snapshot.version}_{snapshot.device_id}.cfg"
        return filename, snapshot.config_content

    async def get_snapshot_at_time(
        self,
        device_id: int,
        target_time: datetime
    ) -> Optional[ConfigSnapshot]:
        result = await self.db.execute(
            select(ConfigSnapshot)
            .where(
                and_(
                    ConfigSnapshot.device_id == device_id,
                    ConfigSnapshot.collected_at <= target_time,
                    ConfigSnapshot.status == SnapshotStatus.SUCCESS
                )
            )
            .order_by(desc(ConfigSnapshot.collected_at))
            .limit(1)
        )
        return result.scalar_one_or_none()
