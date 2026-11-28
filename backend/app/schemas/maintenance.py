"""维护任务与打卡 DTO。"""

from __future__ import annotations

from datetime import date
from typing import Any

from pydantic import Field, field_validator

from app.models.enums import CreatureCategory, MaintenanceStatus, MaintenanceType
from app.schemas.common import CamelModel


class MaintenanceDTO(CamelModel):
    """维护任务响应。"""

    id: int
    title: str
    type: MaintenanceType
    last_done_on: str | None = None
    interval_days: int
    next_due_on: str
    status: MaintenanceStatus
    note: str | None = None
    created_at: str | None = None
    updated_at: str | None = None


class MaintenanceLogDTO(CamelModel):
    """打卡日志响应。"""

    id: int
    task_id: int
    done_on: str
    done_at: str
    previous_due_on: str | None = None
    next_due_on: str
    event_type: str | None = None
    metadata: dict[str, Any] | None = None
    note: str | None = None


class MaintenanceCreate(CamelModel):
    """新增维护任务请求。"""

    title: str = Field(min_length=1, max_length=120)
    type: MaintenanceType
    interval_days: int = Field(gt=0)
    last_done_on: str | None = None
    next_due_on: str
    note: str | None = None
    status: MaintenanceStatus = MaintenanceStatus.PENDING


class MaintenanceUpdate(CamelModel):
    """编辑维护任务请求。"""

    title: str | None = Field(default=None, min_length=1, max_length=120)
    type: MaintenanceType | None = None
    interval_days: int | None = Field(default=None, gt=0)
    last_done_on: str | None = None
    next_due_on: str | None = None
    status: MaintenanceStatus | None = None
    note: str | None = None


class CreatureEventPayload(CamelModel):
    """加鱼/加水草联动载荷。"""

    name: str = Field(min_length=1, max_length=80)
    category: CreatureCategory = CreatureCategory.FISH
    count: int = Field(default=1, ge=1)
    added_on: str | None = None
    unit_price: float | None = Field(default=None, ge=0)

    @field_validator("added_on")
    @classmethod
    def _validate_added_on(cls, value: str | None) -> str | None:
        if value is None:
            return None
        date.fromisoformat(value)
        return value


class CheckInWaterPayload(CamelModel):
    """周期换水打卡时可选携带的水量/水源（缺省则按缸容 1/3 记录）。"""

    volume_l: float | None = Field(default=None, gt=0, le=2000)
    water_type: str | None = None
    water_temp_c: float | None = Field(default=None, ge=0, le=45)
    dechlorinated: bool | None = None


class CheckInPayload(CamelModel):
    """打卡请求（加鱼/加水草/换水时可选携带联动载荷）。"""

    done_on: str | None = None
    note: str | None = None
    creature: CreatureEventPayload | None = None
    water: CheckInWaterPayload | None = None


class CheckInResponseDTO(CamelModel):
    """打卡响应。"""

    task: MaintenanceDTO
    log: MaintenanceLogDTO


class MaintenanceRecordDTO(CamelModel):
    """维护时间线记录（含关联任务标题与生物联动摘要）。"""

    id: int
    type: str
    type_label: str
    title: str | None = None
    done_on: str
    done_at: str
    note: str | None = None
    metadata: dict[str, Any] | None = None
    creature_link: dict[str, Any] | None = None


class MaintenanceRecordCreate(CamelModel):
    """一次性维护记录请求。"""

    type: MaintenanceType
    done_on: str | None = None
    note: str | None = None
    creature: CreatureEventPayload | None = None
    water: CheckInWaterPayload | None = None

    @field_validator("done_on")
    @classmethod
    def _validate_done_on(cls, value: str | None) -> str | None:
        if value is None:
            return None
        date.fromisoformat(value)
        return value


class MaintenanceStatsDTO(CamelModel):
    """维护统计。"""

    pending: int = 0
    overdue: int = 0
    done_this_week: int = 0


class MaintenanceListDTO(CamelModel):
    """维护列表响应。"""

    items: list[MaintenanceDTO] = Field(default_factory=list)
    stats: MaintenanceStatsDTO = Field(default_factory=MaintenanceStatsDTO)
