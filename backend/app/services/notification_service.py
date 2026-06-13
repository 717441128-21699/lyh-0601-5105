import asyncio
import httpx
import json
from typing import Optional, Dict, Any, List
from app.core.config import settings
from app.core.logging import logger


class NotificationService:
    def __init__(self):
        pass

    async def send_wechat(self, content: str, at_mobiles: Optional[List[str]] = None) -> bool:
        if not settings.WECHAT_WEBHOOK_URL:
            logger.warning("微信Webhook未配置，跳过发送")
            return False

        payload = {
            "msgtype": "markdown",
            "markdown": {
                "content": content
            }
        }
        if at_mobiles:
            payload["at"] = {"atMobiles": at_mobiles, "isAtAll": False}

        try:
            async with httpx.AsyncClient(timeout=10) as client:
                resp = await client.post(settings.WECHAT_WEBHOOK_URL, json=payload)
                result = resp.json()
                if result.get("errcode") == 0:
                    logger.info("微信通知发送成功")
                    return True
                else:
                    logger.error(f"微信通知发送失败: {result}")
                    return False
        except Exception as e:
            logger.error(f"微信通知发送异常: {e}")
            return False

    async def send_dingtalk(self, content: str, at_mobiles: Optional[List[str]] = None) -> bool:
        if not settings.DINGTALK_WEBHOOK_URL:
            logger.warning("钉钉Webhook未配置，跳过发送")
            return False

        payload = {
            "msgtype": "markdown",
            "markdown": {
                "title": "NetCMDB告警",
                "text": content
            }
        }
        if at_mobiles:
            payload["at"] = {"atMobiles": at_mobiles, "isAtAll": False}

        try:
            async with httpx.AsyncClient(timeout=10) as client:
                resp = await client.post(settings.DINGTALK_WEBHOOK_URL, json=payload)
                result = resp.json()
                if result.get("errcode") == 0:
                    logger.info("钉钉通知发送成功")
                    return True
                else:
                    logger.error(f"钉钉通知发送失败: {result}")
                    return False
        except Exception as e:
            logger.error(f"钉钉通知发送异常: {e}")
            return False

    async def send_email(self, to_emails: List[str], subject: str, content: str) -> bool:
        if not settings.EMAIL_SMTP_HOST or not settings.EMAIL_USER:
            logger.warning("邮件服务未配置，跳过发送")
            return False

        import smtplib
        from email.mime.text import MIMEText
        from email.mime.multipart import MIMEMultipart

        try:
            msg = MIMEMultipart()
            msg["From"] = settings.EMAIL_USER
            msg["To"] = ", ".join(to_emails)
            msg["Subject"] = subject
            msg.attach(MIMEText(content, "html", "utf-8"))

            with smtplib.SMTP_SSL(settings.EMAIL_SMTP_HOST, settings.EMAIL_SMTP_PORT) as server:
                server.login(settings.EMAIL_USER, settings.EMAIL_PASSWORD or "")
                server.sendmail(settings.EMAIL_USER, to_emails, msg.as_string())

            logger.info(f"邮件发送成功到: {to_emails}")
            return True
        except Exception as e:
            logger.error(f"邮件发送异常: {e}")
            return False

    async def send_alert(self, title: str, content: str, level: str = "info", phones: Optional[List[str]] = None):
        full_content = f"## {title}\n\n{content}\n\n> 级别: **{level.upper()}**\n> 时间: {self._format_time()}"

        tasks = []
        if settings.WECHAT_WEBHOOK_URL:
            tasks.append(self.send_wechat(full_content, phones))
        if settings.DINGTALK_WEBHOOK_URL:
            tasks.append(self.send_dingtalk(full_content, phones))

        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)

    async def notify_unauthorized_change(self, device_hostname: str, ip_address: str, change_count: int, risk_level: str):
        title = f"⚠️ 未授权配置变更告警 - {device_hostname}"
        content = f"""
**设备信息**
- 主机名: <font color="warning">{device_hostname}</font>
- IP地址: {ip_address}

**变更详情**
- 变更数量: **{change_count}** 处
- 风险等级: <font color="warning">{risk_level.upper()}</font>

**请立即核查此变更是否经过审批！**
        """
        await self.send_alert(title, content.strip(), level="warning")

    async def notify_rollback_failed(self, ticket_no: str, device_hostname: str, error: str):
        title = f"🔴 配置回滚失败 - {ticket_no}"
        content = f"""
**工单信息**
- 工单号: <font color="warning">{ticket_no}</font>
- 设备: {device_hostname}

**错误信息**
```
{error}
```

**请立即联系主管处理！系统将自动升级并每30分钟催办。**
        """
        await self.send_alert(title, content.strip(), level="critical")

    async def notify_ticket_created(self, ticket_no: str, title: str, priority: str, device_hostname: str):
        content = f"""
**新工单通知**
- 工单号: {ticket_no}
- 标题: {title}
- 优先级: **{priority}**
- 设备: {device_hostname}

请及时登录系统审批处理。
        """
        await self.send_alert("📋 新配置恢复工单", content.strip(), level="info")

    async def notify_ticket_escalated(self, ticket_no: str, title: str, escalation_count: int):
        content = f"""
**工单升级提醒**
- 工单号: {ticket_no}
- 标题: {title}
- 升级次数: **{escalation_count}**

该工单已超期未处理，请立即处理！
        """
        await self.send_alert(f"⚠️ 工单升级 - 第{escalation_count}次催办", content.strip(), level="warning")

    def _format_time(self) -> str:
        from datetime import datetime
        return datetime.now().strftime("%Y-%m-%d %H:%M:%S")
