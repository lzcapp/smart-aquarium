"""数据源端口定义与规范化数据类。

上层业务只依赖本模块的 Protocol 与数据类，不感知米家 SDK 细节。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Protocol

from app.models.enums import (
    DataQuality,
    DeviceCommand,
    DeviceType,
    MetricType,
    SourceHealth,
    SourceKind,
)
from app.utils.timeutil import iso_utc


class DataSourceError(Exception):
    """数据源通用异常。"""

    def __init__(self, message: str = "数据源操作失败") -> None:
        super().__init__(message)
        self.message = message


class DataSourceUnavailable(DataSourceError):
    """数据源不可用（缺凭证 / 缺依赖 / 网络超时）。"""

    def __init__(self, message: str = "数据源当前不可用") -> None:
        super().__init__(message)


@dataclass(slots=True)
class Reading:
    """规范化指标记录。"""

    source: SourceKind
    metric: MetricType
    value: float
    unit: str
    ts: datetime
    quality: DataQuality
    source_device_id: str | None = None
    note: str | None = None
    id: int | None = None
    property_key: str | None = None
    binding_id: int | None = None

    def to_dict(self) -> dict[str, Any]:
        """转换为 API 可序列化字典（camelCase 键）。"""
        return {
            "id": self.id,
            "metric": self.metric.value if isinstance(self.metric, MetricType) else str(self.metric),
            "value": self.value,
            "unit": self.unit,
            "source": self.source.value if isinstance(self.source, SourceKind) else str(self.source),
            "quality": self.quality.value if isinstance(self.quality, DataQuality) else str(self.quality),
            "ts": iso_utc(self.ts),
            "sourceDeviceId": self.source_device_id,
            "note": self.note,
            "propertyKey": self.property_key,
            "bindingId": self.binding_id,
        }


@dataclass(slots=True)
class Device:
    """规范化设备视图。"""

    id: str
    name: str
    type: DeviceType
    online: bool
    properties: dict[str, Any] = field(default_factory=dict)
    source: SourceKind = SourceKind.SIMULATION
    enabled: bool = True
    capabilities: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        """转换为 API 可序列化字典。"""
        return {
            "id": self.id,
            "name": self.name,
            "type": self.type.value if isinstance(self.type, DeviceType) else str(self.type),
            "online": self.online,
            "properties": self.properties,
            "source": self.source.value if isinstance(self.source, SourceKind) else str(self.source),
            "enabled": self.enabled,
            "capabilities": self.capabilities,
        }


@dataclass(slots=True)
class CommandResult:
    """设备控制 / 场景执行结果。"""

    ok: bool
    device_id: str
    command: str
    message: str
    executed_at: datetime
    simulated: bool = False
    # v1.1 新增：多值控制回显；旧前端忽略即可
    requested_value: str | float | None = None
    actual_value: str | float | None = None
    level_label: str | None = None
    mode: str = "SWITCH"

    def to_dict(self) -> dict[str, Any]:
        """转换为 API 可序列化字典。"""
        return {
            "ok": self.ok,
            "deviceId": self.device_id,
            "command": self.command,
            "message": self.message,
            "executedAt": iso_utc(self.executed_at),
            "simulated": self.simulated,
            "requestedValue": self.requested_value,
            "actualValue": self.actual_value,
            "levelLabel": self.level_label,
            "mode": self.mode,
        }


@dataclass(slots=True)
class EnergyPoint:
    """单日耗电点。"""

    date: str
    kwh: float

    def to_dict(self) -> dict[str, Any]:
        """转换为 API 可序列化字典。"""
        return {"date": self.date, "kwh": self.kwh}


@dataclass(slots=True)
class SourceCapabilities:
    """数据源能力声明。"""

    read_metrics: bool = False
    read_devices: bool = False
    control_device: bool = False
    run_scene: bool = False
    statistics: bool = False

    def to_dict(self) -> dict[str, Any]:
        """转换为 API 可序列化字典。"""
        return {
            "readMetrics": self.read_metrics,
            "readDevices": self.read_devices,
            "controlDevice": self.control_device,
            "runScene": self.run_scene,
            "statistics": self.statistics,
        }


@dataclass(slots=True)
class HealthStatus:
    """健康检查结果；detail 必须已脱敏。"""

    state: SourceHealth
    detail: str
    checked_at: datetime

    def to_dict(self) -> dict[str, Any]:
        """转换为 API 可序列化字典。"""
        return {
            "state": self.state.value if isinstance(self.state, SourceHealth) else str(self.state),
            "detail": self.detail,
            "checkedAt": iso_utc(self.checked_at),
        }


class DataSource(Protocol):
    """数据源统一端口；四个适配器均实现该协议。"""

    name: str
    kind: SourceKind

    def capabilities(self) -> SourceCapabilities: ...

    def credential_configured(self) -> bool: ...

    def health(self) -> HealthStatus: ...

    def read_metrics(
        self,
        metric: MetricType,
        since: datetime,
        until: datetime,
        device_id: str | None = None,
        property_key: str | None = None,
    ) -> list[Reading]: ...

    def read_devices(self) -> list[Device]: ...

    def control_device(
        self, device_id: str, command: DeviceCommand, value: str | float | None = None
    ) -> CommandResult: ...

    def run_scene(self, scene_id: str) -> CommandResult: ...

    def get_statistics(self, device_id: str, days: int = 7) -> list[EnergyPoint]: ...
