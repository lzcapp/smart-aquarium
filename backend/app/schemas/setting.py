"""设置读写 DTO。"""

from __future__ import annotations

from pydantic import Field

from app.schemas.common import CamelModel


class AlertRulesDTO(CamelModel):
    """告警阈值。"""

    water_temp_min: float = 20.0
    water_temp_max: float = 30.0
    power_min_w: float = 5.0
    power_min_minutes: int = 3


class TargetBandSettingsDTO(CamelModel):
    """目标水温带。"""

    min: float = 23.0
    max: float = 24.0
    unit: str = "°C"


class SettingsDTO(CamelModel):
    """设置响应。"""

    alert_rules: AlertRulesDTO = Field(default_factory=AlertRulesDTO)
    scene_ids: list[str] = Field(default_factory=list)
    target_band: TargetBandSettingsDTO = Field(default_factory=TargetBandSettingsDTO)


class SettingsUpdate(CamelModel):
    """设置更新请求（部分字段）。"""

    alert_rules: AlertRulesDTO | None = None
    scene_ids: list[str] | None = None
    target_band: TargetBandSettingsDTO | None = None
