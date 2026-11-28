"""时间与日期工具。

存储统一 ISO8601 UTC（带 Z），业务日期 YYYY-MM-DD 按 Asia/Shanghai 自然日。
使用固定 UTC+8 偏移，避免 Windows 环境缺少 tzdata 导致运行失败。
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

# Asia/Shanghai 自 1991 年起固定为 UTC+8，使用固定偏移可避免 tzdata 依赖
CHINA_TZ = timezone(timedelta(hours=8), name="Asia/Shanghai")
UTC = timezone.utc

ISO_FORMAT = "%Y-%m-%dT%H:%M:%SZ"
DATE_FORMAT = "%Y-%m-%d"


def utc_now() -> datetime:
    """返回当前 UTC 时间（带时区）。"""
    return datetime.now(UTC)


def iso_utc(value: datetime | None = None) -> str:
    """把时间序列化为 ISO8601 UTC 字符串（秒精度、带 Z）。"""
    target = value or utc_now()
    if target.tzinfo is None:
        target = target.replace(tzinfo=UTC)
    return target.astimezone(UTC).strftime(ISO_FORMAT)


def parse_iso(value: str) -> datetime:
    """解析 ISO8601 字符串；兼容带 Z 与带偏移量两种写法。"""
    text = value.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    parsed = datetime.fromisoformat(text)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


def today_china() -> date:
    """返回 Asia/Shanghai 当前自然日。"""
    return datetime.now(CHINA_TZ).date()


def today_str() -> str:
    """返回 Asia/Shanghai 当前自然日字符串。"""
    return today_china().strftime(DATE_FORMAT)


def parse_date(value: str) -> date:
    """解析 YYYY-MM-DD。"""
    return datetime.strptime(value, DATE_FORMAT).date()


def add_days(value: str | date, days: int) -> str:
    """自然日加天数，返回 YYYY-MM-DD。"""
    base = parse_date(value) if isinstance(value, str) else value
    return (base + timedelta(days=days)).strftime(DATE_FORMAT)


def days_between(start: str | date, end: str | date) -> int:
    """计算两个自然日相差天数（end - start）。"""
    start_date = parse_date(start) if isinstance(start, str) else start
    end_date = parse_date(end) if isinstance(end, str) else end
    return (end_date - start_date).days


def day_bounds_utc(target: date) -> tuple[datetime, datetime]:
    """返回某个上海自然日对应的 UTC 起止时间（左闭右开）。"""
    start_local = datetime(target.year, target.month, target.day, tzinfo=CHINA_TZ)
    start_utc = start_local.astimezone(UTC)
    end_utc = (start_local + timedelta(days=1)).astimezone(UTC)
    return start_utc, end_utc


def days_ago_utc(days: int) -> datetime:
    """返回 N 个自然日前的 UTC 时刻（以上海自然日边界计算）。"""
    return day_bounds_utc(today_china() - timedelta(days=days))[0]


def format_date(value: str | date | None) -> str:
    """安全格式化日期，空值返回空串。"""
    if value is None:
        return ""
    return value.strftime(DATE_FORMAT) if isinstance(value, date) else value
