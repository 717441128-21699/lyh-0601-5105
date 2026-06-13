import hashlib
import uuid
from datetime import datetime, timezone
from typing import Optional, Any, Dict
import json
import re


def generate_hash(content: str) -> str:
    return hashlib.sha256(content.encode('utf-8')).hexdigest()


def generate_ticket_no(prefix: str = "TCKT") -> str:
    now = datetime.now(timezone.utc)
    rand = uuid.uuid4().hex[:6].upper()
    return f"{prefix}-{now.strftime('%Y%m%d%H%M%S')}-{rand}"


def now_utc() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def safe_get(d: Dict[str, Any], key: str, default: Any = None) -> Any:
    try:
        return d.get(key, default)
    except Exception:
        return default


def format_bytes(num_bytes: int) -> str:
    for unit in ['B', 'KB', 'MB', 'GB']:
        if abs(num_bytes) < 1024.0:
            return f"{num_bytes:.1f} {unit}"
        num_bytes /= 1024.0
    return f"{num_bytes:.1f} TB"


def clean_config_content(content: str) -> str:
    lines = content.split('\n')
    cleaned_lines = []
    for line in lines:
        cleaned = line.rstrip()
        if cleaned.strip() or len(cleaned_lines) == 0:
            cleaned_lines.append(cleaned)
    while cleaned_lines and not cleaned_lines[-1].strip():
        cleaned_lines.pop()
    return '\n'.join(cleaned_lines)


def extract_ip_addresses(text: str) -> list:
    ip_pattern = r'\b(?:\d{1,3}\.){3}\d{1,3}\b'
    return re.findall(ip_pattern, text)


def mask_sensitive_data(text: str) -> str:
    text = re.sub(r'(password|secret|pass|key|token)\s+\S+', r'\1 ********', text, flags=re.IGNORECASE)
    text = re.sub(r'([a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,})', '***@***', text)
    text = re.sub(r'(\d{3})\d{4}(\d{4})', r'\1****\2', text)
    return text


def chunk_list(lst: list, chunk_size: int) -> list:
    return [lst[i:i + chunk_size] for i in range(0, len(lst), chunk_size)]
