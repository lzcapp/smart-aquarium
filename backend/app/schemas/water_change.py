"""换水事件 DTO。"""

from __future__ import annotations

from typing import Any

from pydantic import Field, field_validator

from app.models.enums import WaterEventType, WaterType
from app.schemas.common import CamelModel


class AdditiveDTO(CamelModel):
    """添加剂：名称 + 剂量 + 单位。"""

    name: str = Field(min_length=1, max_length=80)
    dose: float = Field(ge=0)
    unit: str = Field(default="ml", max_length=16)


class WaterChangeDTO(CamelModel):
    """换水事件响应。"""

    id: int
    tank_id: int
    event_type: str
    volume_l: float
    water_type: str
    water_temp_c: float | None = None
    dechlorinated: bool = False
    dechlorinator_product: str | None = None
    additives: list[dict[str, Any]] = Field(default_factory=list)
    ph_before: float | None = None
    ph_after: float | None = None
    tds_before: float | None = None
    tds_after: float | None = None
    event_at: str
    note: str | None = None
    client_request_id: str
    maintenance_log_id: int | None = None
    created_at: str | None = None
    change_ratio: float = 0.0
    warning: str | None = None


class WaterChangeCreate(CamelModel):
    """新增换水事件请求。"""

    client_request_id: str = Field(min_length=1, max_length=64)
    event_type: WaterEventType = WaterEventType.CHANGE
    volume_l: float = Field(gt=0, le=2000)
    water_type: WaterType = WaterType.TAP
    water_temp_c: float | None = Field(default=None, ge=0, le=45)
    dechlorinated: bool = False
    dechlorinator_product: str | None = Field(default=None, max_length=80)
    additives: list[AdditiveDTO] = Field(default_factory=list)
    ph_before: float | None = Field(default=None, ge=0, le=14)
    ph_after: float | None = Field(default=None, ge=0, le=14)
    tds_before: float | None = Field(default=None, ge=0)
    tds_after: float | None = Field(default=None, ge=0)
    event_at: str | None = None
    note: str | None = None
    tank_id: int | None = None
    maintenance_log_id: int | None = None
    confirm_large_volume: bool = False
    write_readings: bool = False

    @field_validator("additives")
    @classmethod
    def _limit_additives(cls, value: list[AdditiveDTO]) -> list[AdditiveDTO]:
        if len(value) > 20:
            raise ValueError("添加剂条目过多")
        return value


class WaterChangeUpdate(CamelModel):
    """编辑换水事件请求（部分字段）。"""

    event_type: WaterEventType | None = None
    volume_l: float | None = Field(default=None, gt=0, le=2000)
    water_type: WaterType | None = None
    water_temp_c: float | None = Field(default=None, ge=0, le=45)
    dechlorinated: bool | None = None
    dechlorinator_product: str | None = None
    additives: list[AdditiveDTO] | None = None
    ph_before: float | None = Field(default=None, ge=0, le=14)
    ph_after: float | None = Field(default=None, ge=0, le=14)
    tds_before: float | None = Field(default=None, ge=0)
    tds_after: float | None = Field(default=None, ge=0)
    note: str | None = None


class WaterStatsDTO(CamelModel):
    """换水统计。"""

    total_volume_l: float = 0.0
    change_count: int = 0


class WaterChangeListDTO(CamelModel):
    """换水事件列表响应。"""

    items: list[WaterChangeDTO] = Field(default_factory=list)
    next_cursor: str | None = None
    stats: WaterStatsDTO = Field(default_factory=WaterStatsDTO)


__all__: list[str] = [
    "AdditiveDTO",
    "WaterChangeDTO",
    "WaterChangeCreate",
    "WaterChangeUpdate",
    "WaterChangeListDTO",
    "WaterStatsDTO",
]
