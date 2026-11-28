"""周报 DTO。"""

from __future__ import annotations

from typing import Any

from pydantic import Field

from app.schemas.common import CamelModel


class PeriodDTO(CamelModel):
    """统计周期。"""

    from_: str = Field(alias="from")
    to: str
    week_label: str

    model_config = CamelModel.model_config.copy()


class MetricStatsDTO(CamelModel):
    """指标聚合统计。"""

    min: float | None = None
    max: float | None = None
    avg: float | None = None
    count: int = 0


class MaintenanceStatsDTO(CamelModel):
    """维护统计（周报）。"""

    total: int = 0
    by_type: dict[str, int] = Field(default_factory=dict)
    completed: int = 0
    overdue_ended: int = 0


class CreatureReportStatsDTO(CamelModel):
    """生物统计（周报）。"""

    active: int = 0
    total: int = 0
    added: int = 0
    removed: int = 0


class DayScoreDTO(CamelModel):
    """健康分趋势单日快照。"""

    date: str
    score: float | None = None


class WeeklyReportDTO(CamelModel):
    """周报聚合响应。"""

    period: PeriodDTO
    water_temp: MetricStatsDTO = Field(default_factory=MetricStatsDTO)
    water_quality: dict[str, MetricStatsDTO | None] = Field(default_factory=dict)
    maintenance: MaintenanceStatsDTO = Field(default_factory=MaintenanceStatsDTO)
    creatures: CreatureReportStatsDTO = Field(default_factory=CreatureReportStatsDTO)
    readings_added: int = 0
    health_score_trend: list[DayScoreDTO] = Field(default_factory=list)
    anomalies_count: int = 0
    generated_at: str = ""
