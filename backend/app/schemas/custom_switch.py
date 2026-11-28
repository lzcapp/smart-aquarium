"""自定义开关与分类 DTO。"""

from __future__ import annotations

from typing import Any

from pydantic import Field, field_validator

from app.models.enums import SourceKind
from app.schemas.common import CamelModel

CONTROL_KINDS = {"SWITCH", "LEVEL", "GAUGE"}


class CustomSwitchCreate(CamelModel):
    """新增开关请求。"""

    name: str = Field(min_length=1, max_length=80)
    icon_key: str = "power"
    category: str = "OTHER"
    control_kind: str = "SWITCH"
    options_json: str | None = None
    value_unit: str | None = None
    gauge_metric_key: str | None = None
    source_kind: SourceKind = SourceKind.SIMULATION
    external_id: str | None = None
    config_ref: str | None = None
    command_map_json: str | None = None
    state_property: str = "state"
    power_property: str = "powerW"
    freshness_threshold_sec: int = Field(default=900, ge=1)
    typical_power_w: float = 0.0
    enabled: bool = True
    sort_order: int = 0
    note: str | None = None

    @field_validator("name")
    @classmethod
    def _name(cls, value: str) -> str:
        return value.strip()

    @field_validator("control_kind")
    @classmethod
    def _kind(cls, value: str) -> str:
        normalized = value.strip().upper()
        if normalized not in CONTROL_KINDS:
            raise ValueError("controlKind 必须是 SWITCH / LEVEL / GAUGE")
        return normalized


class CustomSwitchUpdate(CamelModel):
    """编辑开关请求（部分字段）。"""

    name: str | None = Field(default=None, min_length=1, max_length=80)
    icon_key: str | None = None
    category: str | None = None
    control_kind: str | None = None
    options_json: str | None = None
    value_unit: str | None = None
    gauge_metric_key: str | None = None
    source_kind: SourceKind | None = None
    external_id: str | None = None
    config_ref: str | None = None
    command_map_json: str | None = None
    state_property: str | None = None
    power_property: str | None = None
    freshness_threshold_sec: int | None = Field(default=None, ge=1)
    typical_power_w: float | None = None
    enabled: bool | None = None
    sort_order: int | None = None
    note: str | None = None

    @field_validator("control_kind")
    @classmethod
    def _kind(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip().upper()
        if normalized not in CONTROL_KINDS:
            raise ValueError("controlKind 必须是 SWITCH / LEVEL / GAUGE")
        return normalized


class CustomSwitchDTO(CamelModel):
    """开关响应（含运行时回读状态与新鲜度）。"""

    id: int
    name: str
    icon_key: str
    category: str
    control_kind: str
    options_json: str | None = None
    value_unit: str | None = None
    gauge_metric_key: str | None = None
    current_value: str | float | None = None
    current_value_label: str | None = None
    source_kind: SourceKind
    external_id: str | None = None
    config_ref: str | None = None
    state_property: str = "state"
    power_property: str = "powerW"
    freshness_threshold_sec: int = 900
    typical_power_w: float = 0.0
    enabled: bool = True
    sort_order: int = 0
    note: str | None = None
    runtime_state: str | None = None  # ON / OFF / UNKNOWN；GAUGE 为 None
    online: bool = False
    power_w: float | None = None
    simulated: bool = True
    age_seconds: int = 0
    stale: bool = False
    source_label: str | None = None
    options: list[dict[str, Any]] = Field(default_factory=list)


class SwitchCommandPayload(CamelModel):
    """控制命令请求；GAUGE 下发控制返回 1001。"""

    command: str
    value: str | float | None = None
    ids: list[int] | None = None


class BatchCommandPayload(CamelModel):
    """批量控制请求。"""

    command: str
    value: str | float | None = None
    ids: list[int] | None = None


class ReorderPayload(CamelModel):
    """排序请求（完整 id 顺序）。"""

    ids: list[int] = Field(default_factory=list)


class ImportPayload(CamelModel):
    """从已发现真实设备导入开关。"""

    source_kind: SourceKind = SourceKind.CLOUD
    devices: list[str] | None = None


class SwitchCategoryCreate(CamelModel):
    """新增分类请求。"""

    key: str = Field(min_length=1, max_length=32)
    label: str = Field(min_length=1, max_length=80)
    icon_keys: list[str] = Field(default_factory=list)
    default_control_kind: str = "SWITCH"

    @field_validator("key")
    @classmethod
    def _key(cls, value: str) -> str:
        return value.strip().upper()


class SwitchCategoryDTO(CamelModel):
    """分类响应。"""

    key: str
    label: str
    icon_keys: list[str] = Field(default_factory=list)
    default_control_kind: str = "SWITCH"
    sort_order: int = 0
    enabled: bool = True
    is_system: bool = False
