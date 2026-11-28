"""手动录入数据源：从 SQLite 读取用户补录的水质记录。"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy.orm import Session

from app.datasources.base import (
    CommandResult,
    DataSourceUnavailable,
    Device,
    EnergyPoint,
    HealthStatus,
    Reading,
    SourceCapabilities,
)
from app.db.base import SessionLocal
from app.models.enums import (
    DataQuality,
    DeviceCommand,
    MetricType,
    SourceHealth,
    SourceKind,
)
from app.repositories.reading_repo import ReadingRepo
from app.utils.timeutil import iso_utc


class ManualSource:
    """手动数据源：始终可用，只提供指标读取能力。"""

    name = "手动录入"
    kind = SourceKind.MANUAL

    def __init__(self, session_factory=SessionLocal) -> None:
        self._session_factory = session_factory

    def capabilities(self) -> SourceCapabilities:
        return SourceCapabilities(read_metrics=True)

    def credential_configured(self) -> bool:
        """手动源无需凭证。"""
        return True

    def health(self) -> HealthStatus:
        return HealthStatus(SourceHealth.OK, "手动录入数据源可用", datetime.now())

    def read_metrics(
        self,
        metric: MetricType,
        since: datetime,
        until: datetime,
        device_id: str | None = None,
        property_key: str | None = None,
    ) -> list[Reading]:
        """读取来源为 MANUAL 的记录，并转换为规范化 Reading。"""
        db: Session = self._session_factory()
        try:
            repo = ReadingRepo(db)
            rows = repo.query(
                metric=metric.value,
                since=iso_utc(since),
                until=iso_utc(until),
                sources=[SourceKind.MANUAL.value],
            )
            if device_id:
                rows = [row for row in rows if row.source_device_id == device_id]
            if property_key:
                rows = [row for row in rows if (row.property_key or "") == property_key]
            return [
                Reading(
                    source=SourceKind.MANUAL,
                    metric=MetricType(row.metric),
                    value=float(row.value),
                    unit=row.unit,
                    ts=datetime.fromisoformat(row.ts.replace("Z", "+00:00")),
                    quality=DataQuality.MANUAL,
                    source_device_id=row.source_device_id,
                    note=row.note,
                    id=row.id,
                    property_key=row.property_key,
                )
                for row in rows
            ]
        finally:
            db.close()

    def read_devices(self) -> list[Device]:
        """手动源不提供设备。"""
        return []

    def control_device(
        self, device_id: str, command: DeviceCommand, value: str | float | None = None
    ) -> CommandResult:
        """手动源不支持控制；由管理器回退到仿真源。"""
        raise DataSourceUnavailable("手动录入数据源不支持设备控制")

    def run_scene(self, scene_id: str) -> CommandResult:
        """手动源不支持场景。"""
        raise DataSourceUnavailable("手动录入数据源不支持场景执行")

    def get_statistics(self, device_id: str, days: int = 7) -> list[EnergyPoint]:
        """手动源不提供耗电统计。"""
        return []
