import re
from typing import Optional, List, Tuple, Dict
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, desc, func

from app.models.change import ConfigChange, ChangeType, RiskLevel, ChangeModule
from app.models.device import Device, DeviceImportance
from app.models.snapshot import ConfigSnapshot
from app.models.ticket import Ticket, TicketType, TicketStatus, TicketPriority
from app.schemas.snapshot import ChangeResponse, ChangeListResponse
from app.core.utils import now_utc
from app.core.config import settings
from app.services.diff_engine import ConfigDiffEngine, DiffLineDetail
from app.core.logging import logger


class ChangeService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.diff_engine = ConfigDiffEngine()

    async def get_by_id(self, change_id: int) -> Optional[ConfigChange]:
        result = await self.db.execute(
            select(ConfigChange).where(ConfigChange.id == change_id)
        )
        return result.scalar_one_or_none()

    async def list_changes(
        self,
        device_id: Optional[int] = None,
        skip: int = 0,
        limit: int = 50,
        risk_level: Optional[RiskLevel] = None,
        module: Optional[ChangeModule] = None,
        change_type: Optional[ChangeType] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        is_unauthorized: Optional[bool] = None,
        has_ticket: Optional[bool] = None
    ) -> Tuple[int, List[ConfigChange], Dict]:
        query = select(ConfigChange)
        conditions = []

        if device_id:
            conditions.append(ConfigChange.device_id == device_id)
        if risk_level:
            conditions.append(ConfigChange.risk_level == risk_level)
        if module:
            conditions.append(ConfigChange.module == module)
        if change_type:
            conditions.append(ConfigChange.change_type == change_type)
        if start_date:
            conditions.append(ConfigChange.detected_at >= start_date)
        if end_date:
            conditions.append(ConfigChange.detected_at <= end_date)
        if is_unauthorized is not None:
            conditions.append(ConfigChange.is_unauthorized == is_unauthorized)
        if has_ticket is not None:
            if has_ticket:
                conditions.append(ConfigChange.ticket_id.isnot(None))
            else:
                conditions.append(ConfigChange.ticket_id.is_(None))

        if conditions:
            query = query.where(and_(*conditions))

        count_query = select(func.count()).select_from(query.subquery())
        total = await self.db.execute(count_query)
        total_count = total.scalar_one()

        query = query.order_by(desc(ConfigChange.detected_at)).offset(skip).limit(limit)
        result = await self.db.execute(query)
        changes = result.scalars().all()

        summary_query = select(
            ConfigChange.risk_level,
            func.count(ConfigChange.id)
        ).where(
            and_(*conditions) if conditions else True
        ).group_by(ConfigChange.risk_level)
        summary_result = await self.db.execute(summary_query)
        risk_summary = {str(k): v for k, v in summary_result.all()}

        module_query = select(
            ConfigChange.module,
            func.count(ConfigChange.id)
        ).where(
            and_(*conditions) if conditions else True
        ).group_by(ConfigChange.module)
        module_result = await self.db.execute(module_query)
        module_summary = {str(k): v for k, v in module_result.all()}

        summary = {
            "by_risk": risk_summary,
            "by_module": module_summary,
            "total": total_count
        }

        return total_count, list(changes), summary

    async def detect_and_save_changes(
        self,
        device: Device,
        old_snapshot: Optional[ConfigSnapshot],
        new_snapshot: ConfigSnapshot
    ) -> Tuple[List[ConfigChange], Dict]:
        if not old_snapshot:
            old_config = None
        else:
            old_config = old_snapshot.config_content

        diffs = self.diff_engine.compute_diff(old_config, new_snapshot.config_content)
        summary = self.diff_engine.summarize_diff(diffs)

        changes: List[ConfigChange] = []
        for diff in diffs:
            change = await self._create_change_record(
                device=device,
                old_snapshot=old_snapshot,
                new_snapshot=new_snapshot,
                diff=diff
            )
            changes.append(change)

        if changes:
            device.drift_count_month += 1
            device.drift_count_total += 1
            await self.db.commit()

        return changes, summary

    async def _create_change_record(
        self,
        device: Device,
        old_snapshot: Optional[ConfigSnapshot],
        new_snapshot: ConfigSnapshot,
        diff: DiffLineDetail
    ) -> ConfigChange:
        is_unauthorized = False
        content = diff.new_content or diff.old_content or ""
        for pattern in settings.HIGH_RISK_PATTERNS:
            if re.search(pattern, content, re.IGNORECASE):
                is_unauthorized = True
                break

        if not is_unauthorized and diff.risk_level in [RiskLevel.CRITICAL, RiskLevel.HIGH]:
            is_unauthorized = True

        change = ConfigChange(
            device_id=device.id,
            old_snapshot_id=old_snapshot.id if old_snapshot else None,
            new_snapshot_id=new_snapshot.id,
            change_type=diff.change_type,
            risk_level=diff.risk_level,
            risk_score=diff.risk_score,
            module=diff.module,
            line_number_old=diff.line_number_old,
            line_number_new=diff.line_number_new,
            old_content=diff.old_content,
            new_content=diff.new_content,
            context_before=diff.context_before,
            context_after=diff.context_after,
            matched_patterns=diff.matched_patterns,
            is_unauthorized=is_unauthorized,
            detected_at=now_utc()
        )
        self.db.add(change)
        await self.db.commit()
        await self.db.refresh(change)
        return change

    async def get_changes_by_snapshot(self, snapshot_id: int) -> List[ConfigChange]:
        result = await self.db.execute(
            select(ConfigChange).where(ConfigChange.new_snapshot_id == snapshot_id)
        )
        return list(result.scalars().all())

    async def get_today_changes(self, device_id: Optional[int] = None) -> int:
        from datetime import datetime, timedelta
        today_start = datetime.combine(datetime.now().date(), datetime.min.time())

        query = select(func.count(ConfigChange.id)).where(
            ConfigChange.detected_at >= today_start
        )
        if device_id:
            query = query.where(ConfigChange.device_id == device_id)

        result = await self.db.execute(query)
        return result.scalar_one() or 0

    async def get_critical_changes(self, hours: int = 24) -> List[ConfigChange]:
        from datetime import datetime, timedelta
        cutoff = now_utc() - timedelta(hours=hours)

        result = await self.db.execute(
            select(ConfigChange).where(
                and_(
                    ConfigChange.risk_level.in_([RiskLevel.CRITICAL, RiskLevel.HIGH]),
                    ConfigChange.detected_at >= cutoff,
                    ConfigChange.ticket_id.is_(None)
                )
            )
        )
        return list(result.scalars().all())

    async def mark_as_authorized(self, change_id: int, user_id: int) -> Optional[ConfigChange]:
        change = await self.get_by_id(change_id)
        if not change:
            return None

        change.is_unauthorized = False
        change.reviewed_at = now_utc()
        change.reviewed_by = user_id
        await self.db.commit()
        await self.db.refresh(change)
        return change
