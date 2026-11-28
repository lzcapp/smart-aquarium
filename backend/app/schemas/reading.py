"""指标记录 DTO。"""

from __future__ import annotations

from typing import Any

from pydantic import Field

from app.models.enums import DataQuality, MetricType, SourceKind
from app.schemas.common import CamelModel


class ReadingDTO(CamelModel):
    """单条指标记录。"""

    id: int | None = None
    metric: MetricType
    value: float
    unit: str = ""
    source: SourceKind
    quality: DataQuality
    ts: str
    source_device_id: str | None = None
    note: str | None = None
    property_key: str | None = None
    binding_id: int | None = None
    # 数据新鲜度（后端计算，前端不自行用本地时钟）
    age_seconds: int = 0
    stale: bool = False


class ReadingCreate(CamelModel):
    """手动补录请求（来源强制 MANUAL）。"""

    metric: MetricType
    value: float
    unit: str | None = None
    ts: str | None = None
    note: str | None = None


class TargetBandDTO(CamelModel):
    """目标水温带。"""

    min: float = 23.0
    max: float = 24.0
    unit: str = "°C"


class ReadingListDTO(CamelModel):
    """趋势查询响应。"""

    items: list[ReadingDTO] = Field(default_factory=list)
    target_band: TargetBandDTO = Field(default_factory=TargetBandDTO)
    range: dict[str, str] = Field(default_factory=dict)
    definitions: list[dict[str, Any]] = Field(default_factory=list)
    groups: list[dict[str, Any]] = Field(default_factory=list)


class LatestMetricsDTO(CamelModel):
    """最新指标集合。"""

    water_temp: ReadingDTO | None = None
    ph: ReadingDTO | None = None
    tds: ReadingDTO | None = None


class LatestResponseDTO(CamelModel):
    """最新指标响应。"""

    metrics: LatestMetricsDTO = Field(default_factory=LatestMetricsDTO)
