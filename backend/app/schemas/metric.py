"""指标字典与绑定 DTO。"""

from __future__ import annotations

from pydantic import Field, field_validator

from app.metrics.registry import REGISTRY
from app.models.enums import SourceKind
from app.schemas.common import CamelModel


class MetricDefinitionDTO(CamelModel):
    """字典中的单个指标定义。"""

    key: str
    label: str
    unit: str
    group: str
    group_label: str
    color_token: str
    target_band: dict | None = None
    reference_band: dict | None = None
    thresholds: dict | None = None
    deprecated: bool = False
    canonical_key: str | None = None
    aliases: list[str] = Field(default_factory=list)
    value_type: str = "NUMBER"
    display_rule: str = "plain"
    freshness_threshold_sec: int = 900
    source_hint: str = "DEVICE"
    is_system: bool = False
    enabled: bool = True
    sort_order: int = 0


class MetricGroupDTO(CamelModel):
    """字典分组。"""

    key: str
    label: str
    metrics: list[MetricDefinitionDTO] = Field(default_factory=list)


class MetricDictionaryDTO(CamelModel):
    """指标字典响应。"""

    version: str
    groups: list[MetricGroupDTO] = Field(default_factory=list)
    aliases: dict[str, str] = Field(default_factory=dict)


class PropertyOptionDTO(CamelModel):
    """可绑定的设备属性选项（不含凭证）。"""

    key: str
    label: str
    unit: str = ""
    sample_value: float | None = None


class DeviceOptionDTO(CamelModel):
    """可绑定的设备选项。"""

    id: str
    name: str
    properties: list[PropertyOptionDTO] = Field(default_factory=list)


class SourceOptionDTO(CamelModel):
    """数据源选项。"""

    kind: SourceKind
    name: str
    configured: bool
    devices: list[DeviceOptionDTO] = Field(default_factory=list)


class BindingOptionsDTO(CamelModel):
    """级联下拉数据源。"""

    sources: list[SourceOptionDTO] = Field(default_factory=list)
    virtual_properties: list[str] = Field(default_factory=list)


class MetricBindingDTO(CamelModel):
    """绑定响应。"""

    id: int
    semantic_key: str
    source_kind: SourceKind
    source_device_id: str | None = None
    property_key: str
    label: str | None = None
    unit: str = ""
    scale_factor: float = 1.0
    offset: float = 0.0
    enabled: bool = True
    priority: int = 100
    is_primary: bool = False
    metric_label: str | None = None
    group: str | None = None


class MetricBindingListDTO(CamelModel):
    """绑定列表响应。"""

    items: list[MetricBindingDTO] = Field(default_factory=list)


class MetricBindingCreate(CamelModel):
    """新增绑定请求。"""

    semantic_key: str
    source_kind: SourceKind
    source_device_id: str | None = None
    property_key: str = Field(min_length=1, max_length=64)
    label: str | None = None
    unit: str | None = None
    scale_factor: float = 1.0
    offset: float = 0.0
    enabled: bool = True
    priority: int = Field(default=100, ge=0)
    is_primary: bool = False

    @field_validator("semantic_key")
    @classmethod
    def _validate_key(cls, value: str) -> str:
        key = value.strip().upper()
        if not REGISTRY.validate(key):
            raise ValueError("未知的语义指标 key")
        return key


class MetricBindingUpdate(CamelModel):
    """编辑绑定请求（部分字段）。"""

    semantic_key: str | None = None
    source_kind: SourceKind | None = None
    source_device_id: str | None = None
    property_key: str | None = Field(default=None, min_length=1, max_length=64)
    label: str | None = None
    unit: str | None = None
    scale_factor: float | None = None
    offset: float | None = None
    enabled: bool | None = None
    priority: int | None = Field(default=None, ge=0)
    is_primary: bool | None = None

    @field_validator("semantic_key")
    @classmethod
    def _validate_key(cls, value: str | None) -> str | None:
        if value is None:
            return None
        key = value.strip().upper()
        if not REGISTRY.validate(key):
            raise ValueError("未知的语义指标 key")
        return key
