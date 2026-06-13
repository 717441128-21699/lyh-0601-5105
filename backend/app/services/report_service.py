import os
import io
import json
from typing import Optional, List, Dict, Any, Tuple
from datetime import datetime, timedelta
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, desc, func, or_

from app.models.device import Device, DeviceImportance
from app.models.snapshot import ConfigSnapshot, SnapshotStatus
from app.models.change import ConfigChange, ChangeType, RiskLevel, ChangeModule
from app.models.ticket import Ticket, TicketType, TicketStatus
from app.models.report import Report, ReportType, DeviceHealthScore
from app.models.user import User
from app.core.config import settings
from app.core.utils import now_utc
from app.services.audit_service import AuditService
from app.services.ticket_service import TicketService
from app.models.audit import AuditAction
from app.core.logging import logger


class ReportService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.audit_service = AuditService(db)
        self.ticket_service = TicketService(db)

        os.makedirs(settings.REPORT_DIR, exist_ok=True)

    async def generate_daily_compliance_report(
        self,
        report_date: Optional[datetime] = None
    ) -> Report:
        if report_date is None:
            report_date = now_utc()

        start_date = datetime.combine(report_date.date(), datetime.min.time())
        end_date = start_date + timedelta(days=1)

        statistics = await self._compute_compliance_statistics(start_date, end_date)
        trends = await self._compute_trends(30)
        summary = {
            "total_devices": statistics["total_devices"],
            "total_changes": statistics["total_changes"],
            "critical_changes": statistics["by_risk"].get("critical", 0),
            "high_changes": statistics["by_risk"].get("high", 0),
            "rollback_success_rate": statistics["rollback_success_rate"],
            "avg_recovery_seconds": statistics["avg_recovery_seconds"]
        }

        title = f"配置合规日报 - {report_date.strftime('%Y-%m-%d')}"
        report = Report(
            report_type=ReportType.DAILY_COMPLIANCE,
            title=title,
            report_date=report_date,
            period_start=start_date,
            period_end=end_date,
            summary=summary,
            statistics=statistics,
            trends=trends,
            created_at=now_utc()
        )
        self.db.add(report)
        await self.db.commit()
        await self.db.refresh(report)

        pdf_path = await self._generate_pdf(report)
        excel_path = await self._generate_excel(report)

        report.pdf_path = pdf_path
        report.excel_path = excel_path
        if pdf_path and os.path.exists(pdf_path):
            report.file_size = os.path.getsize(pdf_path)
        await self.db.commit()

        logger.info(f"生成日报: {report.title}, PDF: {pdf_path}, Excel: {excel_path}")
        return report

    async def _compute_compliance_statistics(self, start_date: datetime, end_date: datetime) -> dict:
        device_count_q = await self.db.execute(
            select(func.count(Device.id)).where(Device.is_archived == False)
        )
        total_devices = device_count_q.scalar_one() or 0

        changes_q = await self.db.execute(
            select(
                ConfigChange.risk_level,
                func.count(ConfigChange.id)
            ).where(
                and_(
                    ConfigChange.detected_at >= start_date,
                    ConfigChange.detected_at < end_date
                )
            ).group_by(ConfigChange.risk_level)
        )
        by_risk = {str(k): v for k, v in changes_q.all()}

        changes_module_q = await self.db.execute(
            select(
                ConfigChange.module,
                func.count(ConfigChange.id)
            ).where(
                and_(
                    ConfigChange.detected_at >= start_date,
                    ConfigChange.detected_at < end_date
                )
            ).group_by(ConfigChange.module)
        )
        by_module = {str(k): v for k, v in changes_module_q.all()}

        total_changes = sum(by_risk.values())

        devices_with_drift_q = await self.db.execute(
            select(func.count(func.distinct(ConfigChange.device_id))).where(
                and_(
                    ConfigChange.detected_at >= start_date,
                    ConfigChange.detected_at < end_date
                )
            )
        )
        devices_with_drift = devices_with_drift_q.scalar_one() or 0
        drift_rate = (devices_with_drift / total_devices * 100) if total_devices > 0 else 0

        rollback_tickets_q = await self.db.execute(
            select(Ticket).where(
                and_(
                    Ticket.ticket_type == TicketType.ROLLBACK,
                    Ticket.created_at >= start_date,
                    Ticket.created_at < end_date
                )
            )
        )
        rollback_tickets = rollback_tickets_q.scalars().all()
        completed = [t for t in rollback_tickets if t.status == TicketStatus.COMPLETED]
        failed = [t for t in rollback_tickets if t.status == TicketStatus.FAILED]
        rollback_success_rate = (len(completed) / (len(completed) + len(failed)) * 100) if (len(completed) + len(failed)) > 0 else 100.0

        durations = [t.rollback_duration_seconds for t in completed if t.rollback_duration_seconds]
        avg_recovery_seconds = int(sum(durations) / len(durations)) if durations else 0

        unauthorized_q = await self.db.execute(
            select(func.count(ConfigChange.id)).where(
                and_(
                    ConfigChange.detected_at >= start_date,
                    ConfigChange.detected_at < end_date,
                    ConfigChange.is_unauthorized == True
                )
            )
        )
        unauthorized_changes = unauthorized_q.scalar_one() or 0

        device_drift_list = []
        device_drift_q = await self.db.execute(
            select(
                ConfigChange.device_id,
                func.count(ConfigChange.id).label("drift_count")
            ).where(
                and_(
                    ConfigChange.detected_at >= start_date,
                    ConfigChange.detected_at < end_date
                )
            ).group_by(ConfigChange.device_id).order_by(desc("drift_count")).limit(10)
        )
        for device_id, count in device_drift_q.all():
            device = await self.db.get(Device, device_id)
            if device:
                device_drift_list.append({
                    "device_id": device_id,
                    "hostname": device.hostname,
                    "drift_count": count
                })

        return {
            "total_devices": total_devices,
            "total_changes": total_changes,
            "devices_with_drift": devices_with_drift,
            "drift_rate": round(drift_rate, 2),
            "by_risk": by_risk,
            "by_module": by_module,
            "rollback_total": len(rollback_tickets),
            "rollback_completed": len(completed),
            "rollback_failed": len(failed),
            "rollback_success_rate": round(rollback_success_rate, 2),
            "avg_recovery_seconds": avg_recovery_seconds,
            "unauthorized_changes": unauthorized_changes,
            "top_drifting_devices": device_drift_list
        }

    async def _compute_trends(self, days: int) -> dict:
        daily_changes = []
        daily_drifts = []

        for i in range(days - 1, -1, -1):
            day_start = datetime.combine((now_utc() - timedelta(days=i)).date(), datetime.min.time())
            day_end = day_start + timedelta(days=1)

            count_q = await self.db.execute(
                select(func.count(ConfigChange.id)).where(
                    and_(
                        ConfigChange.detected_at >= day_start,
                        ConfigChange.detected_at < day_end
                    )
                )
            )
            count = count_q.scalar_one() or 0

            device_q = await self.db.execute(
                select(func.count(func.distinct(ConfigChange.device_id))).where(
                    and_(
                        ConfigChange.detected_at >= day_start,
                        ConfigChange.detected_at < day_end
                    )
                )
            )
            drift_count = device_q.scalar_one() or 0

            daily_changes.append({"date": day_start.strftime("%Y-%m-%d"), "count": count})
            daily_drifts.append({"date": day_start.strftime("%Y-%m-%d"), "count": drift_count})

        return {
            "daily_changes": daily_changes,
            "daily_drifts": daily_drifts,
            "days": days
        }

    async def calculate_monthly_health_scores(self, month: Optional[str] = None) -> List[DeviceHealthScore]:
        if month is None:
            month = now_utc().strftime("%Y-%m")

        year, month_num = map(int, month.split("-"))
        start_date = datetime(year, month_num, 1)
        if month_num == 12:
            end_date = datetime(year + 1, 1, 1)
        else:
            end_date = datetime(year, month_num + 1, 1)

        prev_month = month_num - 1 if month_num > 1 else 12
        prev_year = year if month_num > 1 else year - 1
        prev_month_str = f"{prev_year:04d}-{prev_month:02d}"

        result = await self.db.execute(
            select(Device).where(Device.is_archived == False)
        )
        all_devices = result.scalars().all()

        scores: List[DeviceHealthScore] = []

        for device in all_devices:
            score_data = await self._calculate_device_health(device, start_date, end_date)

            existing_q = await self.db.execute(
                select(DeviceHealthScore).where(
                    and_(
                        DeviceHealthScore.device_id == device.id,
                        DeviceHealthScore.month == month
                    )
                )
            )
            existing = existing_q.scalar_one_or_none()

            if existing:
                for k, v in score_data.items():
                    setattr(existing, k, v)
                existing.created_at = now_utc()
                health_score = existing
            else:
                health_score = DeviceHealthScore(
                    device_id=device.id,
                    month=month,
                    **score_data
                )
                self.db.add(health_score)

            prev_score_q = await self.db.execute(
                select(DeviceHealthScore).where(
                    and_(
                        DeviceHealthScore.device_id == device.id,
                        DeviceHealthScore.month == prev_month_str
                    )
                )
            )
            prev_score = prev_score_q.scalar_one_or_none()

            if prev_score and prev_score.drift_rate > 10 and health_score.drift_rate > 10:
                if not health_score.needs_review:
                    health_score.needs_review = True
                    await self._create_compliance_ticket(device, health_score)

            device.health_score = health_score.score
            scores.append(health_score)

        await self.db.commit()
        return scores

    async def _calculate_device_health(self, device: Device, start_date: datetime, end_date: datetime) -> dict:
        score = 100

        changes_q = await self.db.execute(
            select(ConfigChange).where(
                and_(
                    ConfigChange.device_id == device.id,
                    ConfigChange.detected_at >= start_date,
                    ConfigChange.detected_at < end_date
                )
            )
        )
        changes = changes_q.scalars().all()
        drift_count = len(changes)

        snapshots_q = await self.db.execute(
            select(func.count(func.distinct(func.date_trunc('day', ConfigSnapshot.collected_at)))).where(
                and_(
                    ConfigSnapshot.device_id == device.id,
                    ConfigSnapshot.collected_at >= start_date,
                    ConfigSnapshot.collected_at < end_date,
                    ConfigSnapshot.status == SnapshotStatus.SUCCESS
                )
            )
        )
        days_with_snapshots = snapshots_q.scalar_one() or 1
        drift_rate = (drift_count / max(days_with_snapshots, 1)) * 10

        critical_count = sum(1 for c in changes if c.risk_level == RiskLevel.CRITICAL)
        high_count = sum(1 for c in changes if c.risk_level == RiskLevel.HIGH)
        unauthorized_count = sum(1 for c in changes if c.is_unauthorized)

        score -= critical_count * 15
        score -= high_count * 8
        score -= unauthorized_count * 10
        score -= min(drift_rate * 2, 20)
        score = max(score, 0)

        rollback_q = await self.db.execute(
            select(Ticket).where(
                and_(
                    Ticket.device_id == device.id,
                    Ticket.ticket_type == TicketType.ROLLBACK,
                    Ticket.created_at >= start_date,
                    Ticket.created_at < end_date
                )
            )
        )
        rollback_tickets = rollback_q.scalars().all()
        completed = [t for t in rollback_tickets if t.status == TicketStatus.COMPLETED]
        total_rollback = [t for t in rollback_tickets if t.status in [TicketStatus.COMPLETED, TicketStatus.FAILED]]
        rollback_success_rate = (len(completed) / len(total_rollback) * 100) if total_rollback else 100.0

        durations = [t.rollback_duration_seconds for t in completed if t.rollback_duration_seconds]
        avg_recovery = int(sum(durations) / len(durations)) if durations else 0

        return {
            "score": int(score),
            "drift_count": drift_count,
            "drift_rate": round(drift_rate, 2),
            "rollback_success_rate": round(rollback_success_rate, 2),
            "avg_recovery_seconds": avg_recovery,
            "unauthorized_changes": unauthorized_count,
            "critical_risk_count": critical_count,
            "details": {
                "high_risk_count": high_count,
                "medium_risk_count": sum(1 for c in changes if c.risk_level == RiskLevel.MEDIUM),
                "low_risk_count": sum(1 for c in changes if c.risk_level == RiskLevel.LOW),
            }
        }

    async def _create_compliance_ticket(self, device: Device, health_score: DeviceHealthScore) -> Optional[Ticket]:
        from app.schemas.ticket import TicketCreate
        from app.models.user import UserRole

        admin_q = await self.db.execute(
            select(Device).where(User.role == UserRole.ADMIN)
        )
        admins = await self.db.execute(select(User).where(User.role == UserRole.ADMIN))
        admin = admins.scalars().first()
        if not admin:
            return None

        ticket_data = TicketCreate(
            title=f"专项审查 - {device.hostname} 连续两月漂移率超标",
            description=f"设备 {device.hostname} (IP: {device.ip_address}) 连续两个月配置漂移率超过10%，请进行专项审查和整改。\n\n当月漂移率: {health_score.drift_rate}%\n当月健康评分: {health_score.score}",
            device_id=device.id,
            ticket_type=TicketType.COMPLIANCE,
            priority="P1" if device.importance in [DeviceImportance.CRITICAL, DeviceImportance.HIGH] else "P2",
            deadline=now_utc() + timedelta(days=7),
            assignee_id=admin.id
        )

        ticket = await self.ticket_service.create(ticket_data, admin)
        health_score.review_ticket_id = ticket.id
        return ticket

    async def _generate_pdf(self, report: Report) -> Optional[str]:
        try:
            from reportlab.lib.pagesizes import A4
            from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
            from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
            from reportlab.lib import colors
            from reportlab.lib.units import cm

            pdf_dir = os.path.join(settings.REPORT_DIR, "pdf")
            os.makedirs(pdf_dir, exist_ok=True)

            filename = f"{report.report_type.value}_{report.report_date.strftime('%Y%m%d')}_{report.id}.pdf"
            filepath = os.path.join(pdf_dir, filename)

            doc = SimpleDocTemplate(filepath, pagesize=A4)
            styles = getSampleStyleSheet()
            title_style = ParagraphStyle('CustomTitle', parent=styles['Heading1'], fontSize=18, spaceAfter=20)
            h2_style = ParagraphStyle('CustomH2', parent=styles['Heading2'], fontSize=14, spaceAfter=10)
            normal_style = styles['Normal']

            story = []
            story.append(Paragraph(report.title, title_style))
            story.append(Paragraph(f"生成时间: {report.created_at.strftime('%Y-%m-%d %H:%M:%S')}", normal_style))
            story.append(Spacer(1, 0.5 * cm))

            story.append(Paragraph("一、摘要", h2_style))
            summary_data = [
                ["指标", "数值"],
                ["设备总数", str(report.summary.get("total_devices", 0))],
                ["配置变更总数", str(report.summary.get("total_changes", 0))],
                ["严重变更", str(report.summary.get("critical_changes", 0))],
                ["高危变更", str(report.summary.get("high_changes", 0))],
                ["回滚成功率", f"{report.summary.get('rollback_success_rate', 100)}%"],
                ["平均恢复时长", f"{report.summary.get('avg_recovery_seconds', 0)}秒"],
            ]
            summary_table = Table(summary_data, colWidths=[8 * cm, 5 * cm])
            summary_table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                ('GRID', (0, 0), (-1, -1), 1, colors.black)
            ]))
            story.append(summary_table)
            story.append(Spacer(1, 0.5 * cm))

            story.append(Paragraph("二、变更风险分布", h2_style))
            by_risk = report.statistics.get("by_risk", {})
            risk_data = [["风险等级", "数量"]]
            for k, v in by_risk.items():
                risk_data.append([k.upper(), str(v)])
            if len(risk_data) == 1:
                risk_data.append(["无", "0"])
            risk_table = Table(risk_data, colWidths=[8 * cm, 5 * cm])
            risk_table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('GRID', (0, 0), (-1, -1), 1, colors.black)
            ]))
            story.append(risk_table)
            story.append(Spacer(1, 0.5 * cm))

            story.append(Paragraph("三、变更模块分布", h2_style))
            by_module = report.statistics.get("by_module", {})
            module_data = [["模块", "数量"]]
            for k, v in by_module.items():
                module_data.append([k, str(v)])
            if len(module_data) == 1:
                module_data.append(["无", "0"])
            module_table = Table(module_data, colWidths=[8 * cm, 5 * cm])
            module_table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('GRID', (0, 0), (-1, -1), 1, colors.black)
            ]))
            story.append(module_table)

            doc.build(story)
            return filepath
        except Exception as e:
            logger.error(f"生成PDF失败: {e}")
            return None

    async def _generate_excel(self, report: Report) -> Optional[str]:
        try:
            from openpyxl import Workbook
            from openpyxl.styles import Font, Alignment, PatternFill, Border, Side

            excel_dir = os.path.join(settings.REPORT_DIR, "excel")
            os.makedirs(excel_dir, exist_ok=True)

            filename = f"{report.report_type.value}_{report.report_date.strftime('%Y%m%d')}_{report.id}.xlsx"
            filepath = os.path.join(excel_dir, filename)

            wb = Workbook()

            header_font = Font(bold=True, color="FFFFFF")
            header_fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
            center_align = Alignment(horizontal="center", vertical="center")
            thin_border = Border(
                left=Side(style='thin'),
                right=Side(style='thin'),
                top=Side(style='thin'),
                bottom=Side(style='thin')
            )

            ws_summary = wb.active
            ws_summary.title = "摘要"
            summary_headers = ["指标", "数值"]
            ws_summary.append(summary_headers)
            summary_items = [
                ["设备总数", report.summary.get("total_devices", 0)],
                ["配置变更总数", report.summary.get("total_changes", 0)],
                ["严重变更", report.summary.get("critical_changes", 0)],
                ["高危变更", report.summary.get("high_changes", 0)],
                ["漂移设备数", report.statistics.get("devices_with_drift", 0)],
                ["漂移率", f"{report.statistics.get('drift_rate', 0)}%"],
                ["回滚成功率", f"{report.statistics.get('rollback_success_rate', 100)}%"],
                ["平均恢复时长(秒)", report.statistics.get("avg_recovery_seconds", 0)],
                ["未授权变更数", report.statistics.get("unauthorized_changes", 0)],
            ]
            for row in summary_items:
                ws_summary.append(row)
            for col in range(1, 3):
                cell = ws_summary.cell(row=1, column=col)
                cell.font = header_font
                cell.fill = header_fill
                cell.alignment = center_align
                cell.border = thin_border

            ws_risk = wb.create_sheet("风险分布")
            ws_risk.append(["风险等级", "数量"])
            for k, v in report.statistics.get("by_risk", {}).items():
                ws_risk.append([k.upper(), v])
            for col in range(1, 3):
                cell = ws_risk.cell(row=1, column=col)
                cell.font = header_font
                cell.fill = header_fill
                cell.alignment = center_align
                cell.border = thin_border

            ws_module = wb.create_sheet("模块分布")
            ws_module.append(["模块", "数量"])
            for k, v in report.statistics.get("by_module", {}).items():
                ws_module.append([k, v])
            for col in range(1, 3):
                cell = ws_module.cell(row=1, column=col)
                cell.font = header_font
                cell.fill = header_fill
                cell.alignment = center_align
                cell.border = thin_border

            ws_devices = wb.create_sheet("漂移设备TOP10")
            ws_devices.append(["设备ID", "主机名", "漂移次数"])
            for item in report.statistics.get("top_drifting_devices", []):
                ws_devices.append([item["device_id"], item["hostname"], item["drift_count"]])
            for col in range(1, 4):
                cell = ws_devices.cell(row=1, column=col)
                cell.font = header_font
                cell.fill = header_fill
                cell.alignment = center_align
                cell.border = thin_border

            ws_trends = wb.create_sheet("趋势数据")
            ws_trends.append(["日期", "变更数", "漂移设备数"])
            changes_trend = {item["date"]: item["count"] for item in report.trends.get("daily_changes", [])}
            drifts_trend = {item["date"]: item["count"] for item in report.trends.get("daily_drifts", [])}
            all_dates = sorted(set(list(changes_trend.keys()) + list(drifts_trend.keys())))
            for date in all_dates:
                ws_trends.append([date, changes_trend.get(date, 0), drifts_trend.get(date, 0)])
            for col in range(1, 4):
                cell = ws_trends.cell(row=1, column=col)
                cell.font = header_font
                cell.fill = header_fill
                cell.alignment = center_align
                cell.border = thin_border

            wb.save(filepath)
            return filepath
        except Exception as e:
            logger.error(f"生成Excel失败: {e}")
            return None

    async def list_reports(
        self,
        skip: int = 0,
        limit: int = 50,
        report_type: Optional[ReportType] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None
    ) -> Tuple[int, List[Report]]:
        query = select(Report)
        conditions = []

        if report_type:
            conditions.append(Report.report_type == report_type)
        if start_date:
            conditions.append(Report.report_date >= start_date)
        if end_date:
            conditions.append(Report.report_date <= end_date)

        if conditions:
            query = query.where(and_(*conditions))

        count_query = select(func.count()).select_from(query.subquery())
        total = await self.db.execute(count_query)
        total_count = total.scalar_one()

        query = query.order_by(desc(Report.created_at)).offset(skip).limit(limit)
        result = await self.db.execute(query)
        reports = result.scalars().all()

        return total_count, list(reports)

    async def get_health_scores(
        self,
        month: Optional[str] = None,
        device_id: Optional[int] = None,
        skip: int = 0,
        limit: int = 50
    ) -> Tuple[int, List[DeviceHealthScore]]:
        query = select(DeviceHealthScore)
        conditions = []

        if month:
            conditions.append(DeviceHealthScore.month == month)
        if device_id:
            conditions.append(DeviceHealthScore.device_id == device_id)

        if conditions:
            query = query.where(and_(*conditions))

        count_query = select(func.count()).select_from(query.subquery())
        total = await self.db.execute(count_query)
        total_count = total.scalar_one()

        query = query.order_by(desc(DeviceHealthScore.month), DeviceHealthScore.score).offset(skip).limit(limit)
        result = await self.db.execute(query)
        scores = result.scalars().all()

        return total_count, list(scores)
