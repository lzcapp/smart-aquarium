"""寿命指标推导服务：由维护周期推算滤芯寿命与剩余时间（quality=DERIVED）。

来源优先级（由读取链路保证）：设备属性绑定 > 手动录入 > 本服务推导。
无到期日返回空列表，绝不伪造 0%。
"""

from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.datasources.base import Reading
from app.models.enums import DataQuality, MetricType, SourceKind
from app.models.maintenance import MaintenanceTask
from app.utils.timeutil import CHINA_TZ, UTC

# 参与寿命推导的维护任务类型（滤芯相关）
FILTER_TASK_TYPES = ("FILTER_COTTON", "PRE_FILTER", "MAIN_MEDIA")


def _end_of_china_day(day_str: str) -> datetime:
    """业务日期当日 23:59:59（Asia/Shanghai）转 UTC。"""
    from datetime import datetime as dt

    year, month, day = (int(part) for part in day_str.split("-"))
    local_end = dt(year, month, day, 23, 59, 59, tzinfo=CHINA_TZ)
    return local_end.astimezone(UTC)


def _primary_filter_task(db: Session, owner_id: int) -> MaintenanceTask | None:
    """选取距今天最近的滤芯类维护任务作为推导依据。"""
    rows = list(
        db.scalars(
            select(MaintenanceTask).where(
                MaintenanceTask.owner_id == owner_id,
                MaintenanceTask.type.in_(FILTER_TASK_TYPES),
            )
        ).all()
    )
    if not rows:
        return None
    today = datetime.now(UTC).date().isoformat()
    # 优先选择最近的未来到期任务；若全部过期则取最近过期的那条
    future = [row for row in rows if row.next_due_on >= today]
    return min(future or rows, key=lambda row: row.next_due_on)


def derive_consumable_metrics(
    owner_id: int,
    key: str,
    reading_repo,
    now: datetime | None = None,
) -> list[Reading]:
    """按 key 返回单条推导 Reading；无到期日或非法 key 返回空列表。

    优先检查手动录入（MANUAL）是否已提供该指标，避免覆盖用户真值。
    """
    now = now or datetime.now(UTC)
    manual = reading_repo.latest_by_metric(key) if hasattr(reading_repo, "latest_by_metric") else None
    if manual is not None and getattr(manual, "source", "") == SourceKind.MANUAL.value:
        return [
            Reading(
                source=SourceKind.MANUAL,
                metric=MetricType(key),
                value=float(manual.value),
                unit=str(manual.unit or ""),
                ts=now,
                quality=DataQuality.MANUAL,
                note=manual.note,
                property_key="MANUAL_VALUE",
            )
        ]

    from app.db.base import SessionLocal

    db = SessionLocal()
    try:
        task = _primary_filter_task(db, owner_id)
    finally:
        db.close()

    if task is None or not task.next_due_on:
        return []

    due = _end_of_china_day(task.next_due_on)
    remaining_hours = (due - now).total_seconds() / 3600.0
    interval_hours = max(1, int(task.interval_days)) * 24
    life_percent = max(0.0, min(100.0, remaining_hours / interval_hours * 100.0))

    if key == "FILTER_LIFE_PERCENT":
        return [
            Reading(
                source=SourceKind.MANUAL,
                metric=MetricType.FILTER_LIFE_PERCENT,
                value=round(life_percent, 1),
                unit="%",
                ts=now,
                quality=DataQuality.DERIVED,
                note="由维护周期推算",
                property_key="MAINTENANCE_DERIVED",
            )
        ]
    if key == "FILTER_REMAINING_HOURS":
        return [
            Reading(
                source=SourceKind.MANUAL,
                metric=MetricType.FILTER_REMAINING_HOURS,
                value=round(max(0.0, remaining_hours), 1),
                unit="h",
                ts=now,
                quality=DataQuality.DERIVED,
                note="由维护周期推算",
                property_key="MAINTENANCE_DERIVED",
            )
        ]
    return []


__all__ = ["derive_consumable_metrics", "FILTER_TASK_TYPES"]
