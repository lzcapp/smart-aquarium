"""绑定目标值对象：指标绑定与自定义开关共用的不可变软引用。"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.models.enums import SourceKind


@dataclass(frozen=True, slots=True)
class BindingTarget:
    """指向一个数据源实体的软引用；绝不携带凭证值。"""

    source_kind: SourceKind
    source_device_id: str | None = None
    property_key: str | None = None
    config_ref: str | None = None

    def to_dict(self) -> dict[str, Any]:
        """转换为 API 字典（camelCase）。"""
        return {
            "sourceKind": self.source_kind.value
            if isinstance(self.source_kind, SourceKind)
            else str(self.source_kind),
            "sourceDeviceId": self.source_device_id,
            "propertyKey": self.property_key,
            "configRef": self.config_ref,
        }
