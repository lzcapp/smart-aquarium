"""仪表盘聚合 DTO。"""

from __future__ import annotations

from typing import Any

from pydantic import Field

from app.schemas.common import CamelModel
from app.schemas.datasource import SourceStatusDTO
from app.schemas.device import DeviceDTO
from app.schemas.maintenance import MaintenanceDTO
from app.schemas.reading import ReadingDTO


class MetricSummaryDTO(CamelModel):
    """仪表盘关键指标快照。"""

    water_temp: float | None = None
    ph: float | None = None
    tds: float | None = None
    fish_count: int = 0
    device_online_count: int = 0
    water_temp_quality: str | None = None


class AlertDTO(CamelModel):
    """告警提示（阈值或异常）。"""

    level: str
    code: str
    kind: str = "THRESHOLD"
    message: str
    metric: str
    value: float | None = None
    delta: float | None = None
    detected_at: str | None = None


class DashboardSummaryDTO(CamelModel):
    """仪表盘单接口聚合响应。"""

    metrics: MetricSummaryDTO = Field(default_factory=MetricSummaryDTO)
    trend: list[ReadingDTO] = Field(default_factory=list)
    today_tasks: list[MaintenanceDTO] = Field(default_factory=list)
    devices: list[DeviceDTO] = Field(default_factory=list)
    alerts: list[AlertDTO] = Field(default_factory=list)
    source: SourceStatusDTO
    generated_at: str = ""
    metric_groups: list[dict[str, Any]] = Field(default_factory=list)
    target_bands: dict[str, Any] = Field(default_factory=dict)
