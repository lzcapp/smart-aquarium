"""生物档案 DTO。"""

from __future__ import annotations

from datetime import date

from pydantic import Field, field_validator

from app.models.enums import CreatureCategory, CreatureStatus
from app.schemas.common import CamelModel


class CreatureDTO(CamelModel):
    """生物档案响应。"""

    id: int
    name: str
    category: CreatureCategory
    count: int
    added_on: str
    status: CreatureStatus
    note: str | None = None
    unit_price: float | None = None
    created_at: str | None = None
    updated_at: str | None = None


class CreatureCreate(CamelModel):
    """新增生物请求。"""

    name: str = Field(min_length=1, max_length=80)
    category: CreatureCategory = CreatureCategory.FISH
    count: int = Field(default=1, ge=0)
    added_on: str = Field(description="入缸日期 YYYY-MM-DD")
    status: CreatureStatus = CreatureStatus.ACTIVE
    note: str | None = None
    unit_price: float | None = Field(default=None, ge=0)

    @field_validator("added_on")
    @classmethod
    def _validate_added_on(cls, value: str) -> str:
        date.fromisoformat(value)
        return value


class CreatureUpdate(CamelModel):
    """编辑生物请求（全部字段可选）。"""

    name: str | None = Field(default=None, min_length=1, max_length=80)
    category: CreatureCategory | None = None
    count: int | None = Field(default=None, ge=0)
    added_on: str | None = None
    status: CreatureStatus | None = None
    note: str | None = None
    unit_price: float | None = Field(default=None, ge=0)


class CreatureStatsDTO(CamelModel):
    """生物统计。"""

    species_count: int = 0
    total_count: int = 0
    active_count: int = 0


class CreatureListDTO(CamelModel):
    """生物列表响应。"""

    items: list[CreatureDTO] = Field(default_factory=list)
    stats: CreatureStatsDTO = Field(default_factory=CreatureStatsDTO)
