"""生物生命周期事件 DTO。"""

from __future__ import annotations

from datetime import date

from pydantic import Field, field_validator

from app.models.enums import CreatureCategory, LivestockEventType
from app.schemas.common import CamelModel


class LivestockEventDTO(CamelModel):
    """生物事件响应。"""

    id: int
    tank_id: int
    creature_id: int | None = None
    event_type: str
    species_name: str
    category: str
    count: int
    size_cm: float | None = None
    unit_price: float | None = None
    event_date: str
    event_at: str
    reason: str | None = None
    note: str | None = None
    client_request_id: str
    maintenance_log_id: int | None = None
    created_at: str | None = None


class LivestockEventCreate(CamelModel):
    """新增生物事件请求。"""

    client_request_id: str = Field(min_length=1, max_length=64)
    event_type: LivestockEventType
    species_name: str = Field(min_length=1, max_length=80)
    category: CreatureCategory = CreatureCategory.FISH
    count: int = Field(gt=0)
    size_cm: float | None = Field(default=None, gt=0)
    unit_price: float | None = Field(default=None, ge=0)
    event_date: str | None = None
    reason: str | None = Field(default=None, max_length=80)
    note: str | None = None
    tank_id: int | None = None
    maintenance_log_id: int | None = None

    @field_validator("event_date")
    @classmethod
    def _validate_date(cls, value: str | None) -> str | None:
        if value is not None:
            date.fromisoformat(value)
        return value


class LivestockEventUpdate(CamelModel):
    """编辑生物事件请求（部分字段，不回滚档案）。"""

    species_name: str | None = Field(default=None, min_length=1, max_length=80)
    category: CreatureCategory | None = None
    count: int | None = Field(default=None, gt=0)
    size_cm: float | None = Field(default=None, gt=0)
    unit_price: float | None = Field(default=None, ge=0)
    event_date: str | None = None
    reason: str | None = None
    note: str | None = None


class LivestockStatsDTO(CamelModel):
    """生物事件统计。"""

    total_added: int = 0
    avg_size_cm: float | None = None


class LivestockEventListDTO(CamelModel):
    """生物事件列表响应。"""

    items: list[LivestockEventDTO] = Field(default_factory=list)
    next_cursor: str | None = None
    stats: LivestockStatsDTO = Field(default_factory=LivestockStatsDTO)


class LivestockBySpeciesDTO(CamelModel):
    """按物种聚合。"""

    species: str
    count: int
    avg_size_cm: float | None = None


class LivestockStatsResponse(CamelModel):
    """按物种统计响应（接口 86）。"""

    by_species: list[LivestockBySpeciesDTO] = Field(default_factory=list)
    total_added: int = 0
    total_removed: int = 0


__all__: list[str] = [
    "LivestockEventDTO",
    "LivestockEventCreate",
    "LivestockEventUpdate",
    "LivestockEventListDTO",
    "LivestockStatsResponse",
]
