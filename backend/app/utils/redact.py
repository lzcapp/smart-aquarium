"""凭证脱敏工具。

所有对外展示的凭证、异常信息都必须经过本模块处理，禁止明文外泄。
"""

from __future__ import annotations

import re
from typing import Any

# 疑似敏感字段名（大小写不敏感）
SENSITIVE_KEYS: frozenset[str] = frozenset(
    {
        "token",
        "ssecurity",
        "password",
        "secret",
        "apikey",
        "api_key",
        "userid",
        "user_id",
        "deviceid",
        "device_id",
        "ip",
        "accesstoken",
        "refresh_token",
        "service_token",
    }
)

_MASK = "****"


def redact(value: Any) -> str:
    """把凭证脱敏为 ****尾4位；不足 4 位时全部打码。"""
    if value is None:
        return ""
    text = str(value)
    if not text:
        return ""
    if len(text) <= 4:
        return _MASK
    return f"{_MASK}{text[-4:]}"


def redact_detail(detail: Any) -> str:
    """清洗自由文本中的敏感片段与常见凭证模式。"""
    if detail is None:
        return ""
    text = str(detail)
    # 形如 token=abc123... / ssecurity=xxx / userId=123 的键值
    text = re.sub(
        r"(?i)\b(token|ssecurity|password|secret|service[_-]?token|user[_-]?id|device[_-]?id|ip)\s*[:=]\s*([^\s,;，；)\]}]+)",
        lambda m: f"{m.group(1)}={redact(m.group(2))}",
        text,
    )
    # 32 位及以上连续字母数字（典型 miIO token）
    text = re.sub(r"\b[A-Za-z0-9]{32,}\b", lambda m: redact(m.group(0)), text)
    # IPv4 地址
    text = re.sub(
        r"\b(?:\d{1,3}\.){3}\d{1,3}\b",
        lambda m: redact(m.group(0)),
        text,
    )
    return text


def redact_mapping(data: dict[str, Any]) -> dict[str, Any]:
    """递归清洗字典中的敏感字段值。"""
    result: dict[str, Any] = {}
    for key, value in data.items():
        normalized = re.sub(r"[^a-z0-9]", "", str(key).lower())
        if normalized in SENSITIVE_KEYS:
            result[key] = redact(value)
        elif isinstance(value, dict):
            result[key] = redact_mapping(value)
        elif isinstance(value, list):
            result[key] = [redact_mapping(v) if isinstance(v, dict) else v for v in value]
        else:
            result[key] = value
    return result


def safe_message(exc: BaseException) -> str:
    """从异常生成可安全展示的中文文案。"""
    raw = str(exc).strip()
    if not raw:
        return "操作失败，请稍后重试"
    return redact_detail(raw)
