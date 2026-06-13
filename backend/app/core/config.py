from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    APP_NAME: str = "NetCMDB - 网络设备配置管理系统"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = True

    DATABASE_URL: str = "postgresql+asyncpg://netcmdb:netcmdb_pass@localhost:5432/netcmdb"
    REDIS_URL: str = "redis://localhost:6379/0"
    RABBITMQ_URL: str = "amqp://netcmdb:netcmdb_pass@localhost:5672/"

    SECRET_KEY: str = "your-secret-key-change-in-production-please-very-long"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440

    BACKUP_DIR: str = "./backups"
    REPORT_DIR: str = "./reports"

    MAX_CONCURRENT_TASKS: int = 100
    SCAN_BATCH_SIZE: int = 50
    DIFF_TIMEOUT: int = 30

    WECHAT_WEBHOOK_URL: Optional[str] = None
    DINGTALK_WEBHOOK_URL: Optional[str] = None
    EMAIL_SMTP_HOST: Optional[str] = None
    EMAIL_SMTP_PORT: int = 465
    EMAIL_USER: Optional[str] = None
    EMAIL_PASSWORD: Optional[str] = None

    HIGH_RISK_PATTERNS: list = [
        r"permit\s+ip\s+any\s+any",
        r"username.*password.*(level\s+15|privilege\s+15)",
        r"aaa.*local",
        r"enable\s+password",
        r"service\s+password\s+encryption",
        r"ip\s+http\s+server",
        r"ip\s+ssh\s+.*password",
        r"line\s+vty\s+0\s+\d+.*transport\s+input\s+telnet",
        r"access-list.*permit.*any.*eq\s+(23|3389|445|135|139)",
    ]

    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()
