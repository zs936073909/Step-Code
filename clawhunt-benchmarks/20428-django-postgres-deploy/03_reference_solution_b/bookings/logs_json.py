import json
import logging
import re
from datetime import datetime, timezone

PHONE_RX = re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)")
BEARER_RX = re.compile(r"(?i)bearer\s+[A-Za-z0-9._\-+/=]{3,}")
URLCRED_RX = re.compile(r"([a-zA-Z][a-zA-Z0-9+.-]*://[^:/\s@]+:)[^@\s]+(@)")
KV_RX = re.compile(r"(?i)\b(password|token|secret(?:_key)?|api_?key|access_token)(=|:|%3D)([^\s&,;]+)")


def scrub(message: str) -> str:
    s = BEARER_RX.sub("bearer ***", str(message))
    s = URLCRED_RX.sub(r"\1***\2", s)
    s = KV_RX.sub(lambda m: f"{m.group(1)}{m.group(2)}***", s)
    s = PHONE_RX.sub("1**********", s)
    return s


class SafeJsonFormatter(logging.Formatter):
    """白名单结构化 JSON 日志格式化器：仅输出固定安全字段，且对消息体做脱敏，绝不序列化请求头字典。"""
    def format(self, record):
        msg = record.getMessage()
        payload = {
            "ts": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "level": record.levelname,
            "logger": record.name,
            "msg": scrub(msg),
        }
        return json.dumps(payload, ensure_ascii=False)
