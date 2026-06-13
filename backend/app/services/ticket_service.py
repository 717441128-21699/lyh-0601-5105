import time
from typing import Optional, List, Tuple
from datetime import datetime, timedelta
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, or_, desc, func, update

from app.models.ticket import (
    Ticket, TicketType, TicketStatus, TicketPriority,
    TicketApproval
)
from app.models.device import Device, DeviceImportance
from app.models.change import ConfigChange, RiskLevel
from app.models.snapshot import ConfigSnapshot, SnapshotStatus
from app.models.user import User, UserRole
from app.schemas.ticket import TicketCreate, TicketUpdate
from app.core.utils import now_utc, generate_ticket_no, generate_hash
from app.services.audit_service import AuditService
from app.services.notification_service import NotificationService
from app.services.snapshot_service import SnapshotService
from app.models.audit import AuditAction
from app.core.logging import logger


class TicketService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.audit_service = AuditService(db)
        self.notification = NotificationService()
        self.snapshot_service = SnapshotService(db)

    def _calculate_priority(self, importance: DeviceImportance, risk_level: RiskLevel) -> TicketPriority:
        priority_map = {
            (DeviceImportance.CRITICAL, RiskLevel.CRITICAL): TicketPriority.P0,
            (DeviceImportance.CRITICAL, RiskLevel.HIGH): TicketPriority.P0,
            (DeviceImportance.CRITICAL, RiskLevel.MEDIUM): TicketPriority.P1,
            (DeviceImportance.HIGH, RiskLevel.CRITICAL): TicketPriority.P0,
            (DeviceImportance.HIGH, RiskLevel.HIGH): TicketPriority.P1,
            (DeviceImportance.HIGH, RiskLevel.MEDIUM): TicketPriority.P2,
            (DeviceImportance.MEDIUM, RiskLevel.CRITICAL): TicketPriority.P1,
            (DeviceImportance.MEDIUM, RiskLevel.HIGH): TicketPriority.P2,
            (DeviceImportance.MEDIUM, RiskLevel.MEDIUM): TicketPriority.P2,
            (DeviceImportance.LOW, RiskLevel.CRITICAL): TicketPriority.P2,
            (DeviceImportance.LOW, RiskLevel.HIGH): TicketPriority.P3,
            (DeviceImportance.LOW, RiskLevel.MEDIUM): TicketPriority.P3,
        }
        for imp in [importance, DeviceImportance.CRITICAL, DeviceImportance.HIGH, DeviceImportance.MEDIUM, DeviceImportance.LOW]:
            for rl in [risk_level, RiskLevel.CRITICAL, RiskLevel.HIGH, RiskLevel.MEDIUM, RiskLevel.LOW]:
                if (imp, rl) in priority_map:
                    return priority_map[(imp, rl)]
        return TicketPriority.P2

    def _calculate_deadline(self, priority: TicketPriority) -> datetime:
        hours_map = {
            TicketPriority.P0: 1,
            TicketPriority.P1: 4,
            TicketPriority.P2: 24,
            TicketPriority.P3: 72,
        }
        return now_utc() + timedelta(hours=hours_map.get(priority, 24))

    async def get_by_id(self, ticket_id: int) -> Optional[Ticket]:
        result = await self.db.execute(
            select(Ticket).where(Ticket.id == ticket_id)
        )
        return result.scalar_one_or_none()

    async def get_by_no(self, ticket_no: str) -> Optional[Ticket]:
        result = await self.db.execute(
            select(Ticket).where(Ticket.ticket_no == ticket_no)
        )
        return result.scalar_one_or_none()

    async def list_tickets(
        self,
        skip: int = 0,
        limit: int = 50,
        ticket_type: Optional[TicketType] = None,
        status: Optional[TicketStatus] = None,
        priority: Optional[TicketPriority] = None,
        device_id: Optional[int] = None,
        creator_id: Optional[int] = None,
        assignee_id: Optional[int] = None,
        search: Optional[str] = None
    ) -> Tuple[int, List[Ticket]]:
        query = select(Ticket)
        conditions = []

        if ticket_type:
            conditions.append(Ticket.ticket_type == ticket_type)
        if status:
            conditions.append(Ticket.status == status)
        if priority:
            conditions.append(Ticket.priority == priority)
        if device_id:
            conditions.append(Ticket.device_id == device_id)
        if creator_id:
            conditions.append(Ticket.creator_id == creator_id)
        if assignee_id:
            conditions.append(Ticket.assignee_id == assignee_id)
        if search:
            search_pattern = f"%{search}%"
            conditions.append(
                or_(
                    Ticket.title.ilike(search_pattern),
                    Ticket.ticket_no.ilike(search_pattern),
                    Ticket.description.ilike(search_pattern),
                )
            )

        if conditions:
            query = query.where(and_(*conditions))

        count_query = select(func.count()).select_from(query.subquery())
        total = await self.db.execute(count_query)
        total_count = total.scalar_one()

        query = query.order_by(desc(Ticket.created_at)).offset(skip).limit(limit)
        result = await self.db.execute(query)
        tickets = result.scalars().all()

        return total_count, list(tickets)

    async def create_from_changes(
        self,
        device: Device,
        changes: List[ConfigChange],
        summary: dict,
        current_user: User
    ) -> Optional[Ticket]:
        if not changes:
            return None

        high_risk_changes = [c for c in changes if c.risk_level in [RiskLevel.CRITICAL, RiskLevel.HIGH]]
        if not high_risk_changes:
            return None

        max_risk = max(c.risk_level for c in changes)
        priority = self._calculate_priority(device.importance, max_risk)

        new_snapshot_id = changes[0].new_snapshot_id
        old_snapshot = changes[0].old_snapshot_id

        title = f"高风险配置变更 - {device.hostname} - {summary.get('total', len(changes))}处变更"
        description_parts = [f"检测到 {summary.get('total', len(changes))} 处配置变更："]
        for c in high_risk_changes[:10]:
            content = c.new_content or c.old_content or ""
            description_parts.append(f"- [{c.risk_level.value.upper()}] {c.change_type.value}: {content[:100]}")
        if len(high_risk_changes) > 10:
            description_parts.append(f"- ... 另有 {len(high_risk_changes) - 10} 处高风险变更")

        change_ids = [c.id for c in changes]

        ticket_data = TicketCreate(
            title=title,
            description="\n".join(description_parts),
            device_id=device.id,
            ticket_type=TicketType.ROLLBACK,
            priority=priority,
            snapshot_id=new_snapshot_id,
            rollback_snapshot_id=old_snapshot,
            risk_level=max_risk.value,
            deadline=self._calculate_deadline(priority),
            change_ids=change_ids
        )

        ticket = await self.create(ticket_data, current_user)

        for c in changes:
            c.ticket_id = ticket.id
        await self.db.commit()

        await self.notification.notify_ticket_created(
            ticket.ticket_no, title, priority.value, device.hostname
        )

        return ticket

    async def create(self, data: TicketCreate, current_user: User) -> Ticket:
        device = await self.db.get(Device, data.device_id)
        if not device:
            raise ValueError("设备不存在")

        ticket = Ticket(
            ticket_no=generate_ticket_no(),
            title=data.title,
            description=data.description,
            device_id=data.device_id,
            snapshot_id=data.snapshot_id,
            rollback_snapshot_id=data.rollback_snapshot_id,
            ticket_type=data.ticket_type,
            priority=data.priority,
            status=TicketStatus.PENDING_APPROVAL,
            risk_level=data.risk_level,
            creator_id=current_user.id,
            assignee_id=data.assignee_id,
            deadline=data.deadline or self._calculate_deadline(data.priority),
            created_at=now_utc(),
            updated_at=now_utc()
        )
        self.db.add(ticket)
        await self.db.commit()
        await self.db.refresh(ticket)

        await self.audit_service.log(
            action=AuditAction.CREATE,
            resource_type="ticket",
            resource_id=str(ticket.id),
            description=f"创建工单 {ticket.ticket_no}",
            user=current_user,
            details={"ticket_type": data.ticket_type.value, "priority": data.priority.value}
        )

        return ticket

    async def approve(self, ticket_id: int, current_user: User, comment: Optional[str] = None) -> Optional[Ticket]:
        ticket = await self.get_by_id(ticket_id)
        if not ticket:
            return None

        if ticket.status != TicketStatus.PENDING_APPROVAL:
            raise ValueError(f"当前状态 {ticket.status.value} 不允许审批")

        approval = TicketApproval(
            ticket_id=ticket.id,
            approver_id=current_user.id,
            action="approved",
            comment=comment,
            created_at=now_utc()
        )
        self.db.add(approval)

        ticket.status = TicketStatus.APPROVED
        ticket.approver_id = current_user.id
        ticket.approval_comment = comment
        ticket.approval_time = now_utc()
        ticket.updated_at = now_utc()
        await self.db.commit()
        await self.db.refresh(ticket)

        await self.audit_service.log(
            action=AuditAction.APPROVE,
            resource_type="ticket",
            resource_id=str(ticket.id),
            description=f"审批通过工单 {ticket.ticket_no}",
            user=current_user,
            details={"comment": comment}
        )

        if ticket.ticket_type == TicketType.ROLLBACK:
            try:
                success, error = await self.execute_rollback(ticket_id, current_user)
                if not success:
                    logger.warning(f"工单 {ticket.ticket_no} 自动回滚失败: {error}")
            except Exception as e:
                logger.error(f"工单 {ticket.ticket_no} 自动回滚异常: {str(e)}")
            ticket = await self.get_by_id(ticket_id)

        return ticket

    async def reject(self, ticket_id: int, current_user: User, comment: Optional[str] = None) -> Optional[Ticket]:
        ticket = await self.get_by_id(ticket_id)
        if not ticket:
            return None

        if ticket.status != TicketStatus.PENDING_APPROVAL:
            raise ValueError(f"当前状态 {ticket.status.value} 不允许审批")

        approval = TicketApproval(
            ticket_id=ticket.id,
            approver_id=current_user.id,
            action="rejected",
            comment=comment,
            created_at=now_utc()
        )
        self.db.add(approval)

        ticket.status = TicketStatus.REJECTED
        ticket.approver_id = current_user.id
        ticket.approval_comment = comment
        ticket.approval_time = now_utc()
        ticket.updated_at = now_utc()
        await self.db.commit()
        await self.db.refresh(ticket)

        await self.audit_service.log(
            action=AuditAction.REJECT,
            resource_type="ticket",
            resource_id=str(ticket.id),
            description=f"审批拒绝工单 {ticket.ticket_no}",
            user=current_user,
            details={"comment": comment}
        )

        return ticket

    async def execute_rollback(self, ticket_id: int, current_user: User) -> Tuple[bool, Optional[str]]:
        ticket = await self.get_by_id(ticket_id)
        if not ticket:
            return False, "工单不存在"

        if ticket.status != TicketStatus.APPROVED and ticket.status != TicketStatus.IN_PROGRESS:
            return False, f"当前状态 {ticket.status.value} 不允许执行回滚"

        device = await self.db.get(Device, ticket.device_id)
        if not device:
            return False, "设备不存在"

        if not ticket.rollback_snapshot_id:
            return False, "未指定回滚快照"

        target_snapshot = await self.snapshot_service.get_by_id(ticket.rollback_snapshot_id)
        if not target_snapshot:
            return False, "回滚快照不存在"

        ticket.status = TicketStatus.IN_PROGRESS
        ticket.rollback_started_at = now_utc()
        ticket.updated_at = now_utc()
        await self.db.commit()

        start_time = time.time()
        success, error = await self._do_rollback(device, target_snapshot.config_content)
        duration = int(time.time() - start_time)

        ticket.rollback_duration_seconds = duration
        ticket.rollback_completed_at = now_utc()

        if success:
            verify_ok, verify_err = await self._verify_rollback(device, target_snapshot.config_content)
            if verify_ok:
                ticket.status = TicketStatus.COMPLETED
                ticket.rollback_verified = True
                ticket.completion_time = now_utc()
            else:
                ticket.status = TicketStatus.FAILED
                ticket.rollback_verified = False
                ticket.rollback_error = f"回滚后验证失败: {verify_err}"
                await self._handle_rollback_failure(ticket, device)
        else:
            ticket.status = TicketStatus.FAILED
            ticket.rollback_error = error
            await self._handle_rollback_failure(ticket, device)

        ticket.updated_at = now_utc()
        await self.db.commit()
        await self.db.refresh(ticket)

        await self.audit_service.log(
            action=AuditAction.ROLLBACK,
            resource_type="ticket",
            resource_id=str(ticket.id),
            description=f"{'执行' if success else '执行失败'}工单 {ticket.ticket_no} 回滚",
            user=current_user,
            details={"success": success, "error": error, "duration": duration}
        )

        return success, error

    async def _do_rollback(self, device: Device, config_content: str) -> Tuple[bool, Optional[str]]:
        try:
            logger.info(f"开始对设备 {device.hostname} 执行配置回滚")
            import asyncio
            await asyncio.sleep(2)

            if device.ip_address == "0.0.0.0":
                return False, "模拟回滚失败：设备连接超时"

            new_snapshot = await self.snapshot_service.create_snapshot(
                device=device,
                config_content=config_content,
                status=SnapshotStatus.SUCCESS,
                collected_by="rollback"
            )

            logger.info(f"设备 {device.hostname} 配置回滚完成，新快照ID: {new_snapshot.id}")
            return True, None
        except Exception as e:
            logger.error(f"回滚设备 {device.hostname} 失败: {str(e)}")
            return False, str(e)

    async def _verify_rollback(self, device: Device, expected_config: str) -> Tuple[bool, Optional[str]]:
        try:
            current_hash = generate_hash(expected_config)
            latest = await self.snapshot_service.get_latest_for_device(device.id)
            if latest and latest.config_hash == current_hash:
                return True, None
            return False, "配置哈希不匹配"
        except Exception as e:
            return False, str(e)

    async def _handle_rollback_failure(self, ticket: Ticket, device: Device):
        ticket.escalated_at = now_utc()
        ticket.escalation_count = 1
        ticket.status = TicketStatus.ESCALATED

        await self.notification.notify_rollback_failed(
            ticket.ticket_no, device.hostname, ticket.rollback_error or "未知错误"
        )

    async def check_and_escalate_overdue(self) -> int:
        now = now_utc()
        overdue_query = select(Ticket).where(
            and_(
                Ticket.deadline < now,
                Ticket.status.in_([
                    TicketStatus.PENDING_APPROVAL,
                    TicketStatus.IN_PROGRESS,
                    TicketStatus.ESCALATED
                ])
            )
        )
        result = await self.db.execute(overdue_query)
        overdue_tickets = result.scalars().all()

        count = 0
        for ticket in overdue_tickets:
            should_escalate = False
            if ticket.last_reminder_at is None:
                should_escalate = True
            else:
                time_since_reminder = (now - ticket.last_reminder_at).total_seconds() / 60
                if time_since_reminder >= 30:
                    should_escalate = True

            if should_escalate:
                ticket.escalation_count += 1
                ticket.status = TicketStatus.ESCALATED
                ticket.escalated_at = now
                ticket.last_reminder_at = now

                device = await self.db.get(Device, ticket.device_id)
                hostname = device.hostname if device else "未知设备"

                await self.notification.notify_ticket_escalated(
                    ticket.ticket_no, ticket.title, ticket.escalation_count
                )
                count += 1

        if count > 0:
            await self.db.commit()

        return count

    async def update(self, ticket_id: int, data: TicketUpdate, current_user: User) -> Optional[Ticket]:
        ticket = await self.get_by_id(ticket_id)
        if not ticket:
            return None

        update_data = data.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(ticket, field, value)

        if "deadline" in update_data:
            ticket.escalation_count = 0
            ticket.last_reminder_at = None

        ticket.updated_at = now_utc()
        await self.db.commit()
        await self.db.refresh(ticket)

        await self.audit_service.log(
            action=AuditAction.UPDATE,
            resource_type="ticket",
            resource_id=str(ticket.id),
            description=f"更新工单 {ticket.ticket_no}",
            user=current_user,
            details={"changes": list(update_data.keys())}
        )

        return ticket

    async def close(self, ticket_id: int, current_user: User, comment: Optional[str] = None) -> Optional[Ticket]:
        ticket = await self.get_by_id(ticket_id)
        if not ticket:
            return None

        ticket.status = TicketStatus.CLOSED
        ticket.completion_time = now_utc()
        ticket.updated_at = now_utc()
        await self.db.commit()
        await self.db.refresh(ticket)

        await self.audit_service.log(
            action=AuditAction.UPDATE,
            resource_type="ticket",
            resource_id=str(ticket.id),
            description=f"关闭工单 {ticket.ticket_no}",
            user=current_user
        )

        return ticket

    async def get_statistics(self) -> dict:
        statuses = [
            TicketStatus.PENDING_APPROVAL,
            TicketStatus.APPROVED,
            TicketStatus.IN_PROGRESS,
            TicketStatus.ESCALATED,
            TicketStatus.COMPLETED,
            TicketStatus.FAILED,
            TicketStatus.CLOSED,
            TicketStatus.REJECTED,
        ]
        result = {}
        for status in statuses:
            count_query = select(func.count(Ticket.id)).where(Ticket.status == status)
            r = await self.db.execute(count_query)
            result[status.value] = r.scalar_one() or 0

        today_start = datetime.combine(datetime.now().date(), datetime.min.time())
        today_count = await self.db.execute(
            select(func.count(Ticket.id)).where(Ticket.created_at >= today_start)
        )
        result["today_created"] = today_count.scalar_one() or 0

        rollback_result = await self.db.execute(
            select(func.count(Ticket.id)).where(
                and_(
                    Ticket.ticket_type == TicketType.ROLLBACK,
                    Ticket.status == TicketStatus.COMPLETED
                )
            )
        )
        success_count = rollback_result.scalar_one() or 0

        total_rollback = await self.db.execute(
            select(func.count(Ticket.id)).where(
                and_(
                    Ticket.ticket_type == TicketType.ROLLBACK,
                    Ticket.status.in_([TicketStatus.COMPLETED, TicketStatus.FAILED])
                )
            )
        )
        total_count = total_rollback.scalar_one() or 0
        result["rollback_success_rate"] = (success_count / total_count * 100) if total_count > 0 else 100.0

        return result
