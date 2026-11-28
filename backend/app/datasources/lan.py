"""米家局域网 miIO 适配器（可选依赖，缺失时自动 UNAVAILABLE）。

设备 IP / token 仅在运行时从 .env 读取，不入库、不写日志、不返回前端。
"""

from __future__ import annotations

import json
from datetime import datetime

from app.config import Settings, get_settings
from app.datasources.base import (
    CommandResult,
    DataSourceUnavailable,
    Device,
    EnergyPoint,
    HealthStatus,
    Reading,
    SourceCapabilities,
)
from app.models.enums import (
    DataQuality,
    DeviceCommand,
    DeviceType,
    MetricType,
    SourceHealth,
    SourceKind,
)
from app.utils.redact import redact_detail
from app.utils.timeutil import UTC

try:  # 可选依赖：未安装时本模块仍可导入
    from miio import Device as MiioDevice  # type: ignore[import-not-found]
    from miio import DeviceException  # type: ignore[import-not-found]

    _AVAILABLE = True
except ImportError:  # pragma: no cover
    MiioDevice = None  # type: ignore[assignment]

    class DeviceException(Exception):  # type: ignore[no-redef]
        """依赖缺失时的占位异常类型。"""

    _AVAILABLE = False


class MijiaMiIOSource:
    """局域网 miIO 数据源适配器。"""

    name = "局域网 miIO"
    kind = SourceKind.LAN

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or get_settings()
        self._devices_cfg: list[dict[str, str]] = self._parse_devices()
        self._handles: dict[str, object] = {}

    def _parse_devices(self) -> list[dict[str, str]]:
        """解析 MIIO_DEVICES_JSON；配置非法时视为未配置。"""
        raw = self._settings.miio_devices_json.strip()
        if not raw:
            return []
        try:
            parsed = json.loads(raw)
        except (ValueError, TypeError):
            return []
        if not isinstance(parsed, list):
            return []
        result: list[dict[str, str]] = []
        for item in parsed:
            if not isinstance(item, dict):
                continue
            name = str(item.get("name") or "未命名设备")
            ip = str(item.get("ip") or "")
            token = str(item.get("token") or "")
            if not ip or not token:
                continue
            result.append(
                {
                    "name": name,
                    "ip": ip,
                    "token": token,
                    "type": str(item.get("type") or "SMART_PLUG"),
                    "external_id": str(item.get("external_id") or f"lan-{len(result) + 1}"),
                }
            )
        return result

    def capabilities(self) -> SourceCapabilities:
        return SourceCapabilities(
            read_metrics=True,
            read_devices=True,
            control_device=True,
            statistics=False,
        )

    def credential_configured(self) -> bool:
        """是否至少配置了一台局域网设备。"""
        return bool(self._devices_cfg)

    def health(self) -> HealthStatus:
        checked = datetime.now(UTC)
        if not _AVAILABLE:
            return HealthStatus(SourceHealth.UNAVAILABLE, "依赖未安装（可选，安装 python-miio 后可用）", checked)
        if not self.credential_configured():
            return HealthStatus(SourceHealth.UNAVAILABLE, "尚未配置局域网设备（MIIO_DEVICES_JSON 为空）", checked)
        # 不主动连接真实设备，避免探活造成控制延迟；配置齐全即视为可用
        return HealthStatus(SourceHealth.OK, f"已配置 {len(self._devices_cfg)} 台局域网设备", checked)

    def _handle(self, cfg: dict[str, str]):
        """惰性创建 miIO 设备句柄（IP/token 不写日志）。"""
        device_id = cfg["external_id"]
        if device_id not in self._handles:
            if MiioDevice is None:
                raise DataSourceUnavailable("miIO 依赖未安装")
            self._handles[device_id] = MiioDevice(cfg["ip"], cfg["token"])  # type: ignore[operator]
        return self._handles[device_id]

    def read_metrics(
        self,
        metric: MetricType,
        since: datetime,
        until: datetime,
        device_id: str | None = None,
        property_key: str | None = None,
    ) -> list[Reading]:
        """读取插座功率等属性；property_key 可指定原始属性名。"""
        if metric not in (MetricType.POWER_W, MetricType.AIR_TEMP, MetricType.HUMIDITY) and not property_key:
            return []
        if not _AVAILABLE or not self.credential_configured():
            raise DataSourceUnavailable("局域网数据源不可用")
        results: list[Reading] = []
        for cfg in self._devices_cfg:
            if device_id and cfg["external_id"] != device_id:
                continue
            try:
                props = self._handle(cfg).status()  # type: ignore[attr-defined]
            except Exception as exc:  # noqa: BLE001
                raise DataSourceUnavailable(redact_detail(exc) or "读取局域网设备状态失败") from None
            value = _extract_status(props, metric, property_key)
            if value is None:
                continue
            results.append(
                Reading(
                    source=SourceKind.LAN,
                    metric=metric,
                    value=value,
                    unit=_unit_for(metric),
                    ts=datetime.now(UTC),
                    quality=DataQuality.REAL,
                    source_device_id=cfg["external_id"],
                    property_key=property_key,
                )
            )
        del since, until
        return results

    def read_devices(self) -> list[Device]:
        if not _AVAILABLE or not self.credential_configured():
            raise DataSourceUnavailable("局域网数据源不可用")
        result: list[Device] = []
        for cfg in self._devices_cfg:
            online = True
            properties: dict[str, object] = {}
            try:
                status = self._handle(cfg).status()  # type: ignore[attr-defined]
                if hasattr(status, "__dict__"):
                    properties = {
                        str(key): value
                        for key, value in vars(status).items()
                        if not str(key).startswith("_")
                    }
            except Exception:  # noqa: BLE001 - 单设备离线不影响其他设备
                online = False
            result.append(
                Device(
                    id=cfg["external_id"],
                    name=cfg["name"],
                    type=_map_type(cfg["type"]),
                    online=online,
                    properties=properties,
                    source=SourceKind.LAN,
                    capabilities=["ON", "OFF"],
                )
            )
        return result

    def control_device(
        self, device_id: str, command: DeviceCommand, value: str | float | None = None
    ) -> CommandResult:
        if not _AVAILABLE or not self.credential_configured():
            raise DataSourceUnavailable("局域网数据源不可用")
        cfg = next((item for item in self._devices_cfg if item["external_id"] == device_id), None)
        if cfg is None:
            raise DataSourceUnavailable("未找到该局域网设备")
        command_value = command.value if isinstance(command, DeviceCommand) else str(command)
        try:
            handle = self._handle(cfg)
            if command_value == "SET_LEVEL":
                if value is None:
                    raise DataSourceUnavailable("档位控制缺少 value 参数")
                setter = getattr(handle, "set_level", None)
                if callable(setter):
                    setter(value)
                else:
                    # 设备不支持档位时抛出明确异常，由共享 resolver 回退仿真
                    raise DataSourceUnavailable("该局域网设备不支持档位控制")
            else:
                action = "on" if command_value == "ON" else "off"
                getattr(handle, action)()
            ok = True
            message = "局域网指令已下发"
        except DataSourceUnavailable:
            raise
        except Exception as exc:  # noqa: BLE001
            ok = False
            message = redact_detail(exc) or "局域网设备控制失败（设备可能离线）"
        return CommandResult(
            ok=ok,
            device_id=device_id,
            command=command_value,
            message=message,
            executed_at=datetime.now(UTC),
            simulated=False,
            requested_value=value,
            actual_value=value if ok and command_value == "SET_LEVEL" else None,
            mode="LEVEL" if command_value == "SET_LEVEL" else "SWITCH",
        )

    def run_scene(self, scene_id: str) -> CommandResult:
        """miIO 不支持米家云场景，返回明确失败。"""
        raise DataSourceUnavailable("局域网直连不支持米家场景，请切换到云端模式")

    def get_statistics(self, device_id: str, days: int = 7) -> list[EnergyPoint]:
        """miIO 不提供历史耗电统计。"""
        del device_id, days
        return []


def _extract_status(status: object, metric: MetricType, property_key: str | None = None) -> float | None:
    """从 miIO status 对象中提取指标数值；优先精确匹配 property_key。"""
    if status is None:
        return None
    source = vars(status) if hasattr(status, "__dict__") else status if isinstance(status, dict) else {}
    if property_key and isinstance(source, dict):
        for candidate in (property_key, property_key.lower()):
            value = source.get(candidate)
            if isinstance(value, (int, float)):
                return float(value)
    keys = {
        MetricType.POWER_W: ("power", "power_w", "load_power", "consumption"),
        MetricType.AIR_TEMP: ("temperature", "temp"),
        MetricType.HUMIDITY: ("humidity", "relative_humidity"),
    }.get(metric, ())
    for key in keys:
        value = source.get(key) if isinstance(source, dict) else None
        if isinstance(value, (int, float)):
            return float(value)
    return None


def _unit_for(metric: MetricType) -> str:
    """指标单位映射。"""
    return {
        MetricType.POWER_W: "W",
        MetricType.AIR_TEMP: "°C",
        MetricType.HUMIDITY: "%",
    }.get(metric, "")


def _map_type(raw: str) -> DeviceType:
    """配置类型字符串映射为规范设备类型。"""
    mapping = {
        "SMART_PLUG": DeviceType.SMART_PLUG,
        "THERMOMETER": DeviceType.THERMOMETER,
        "FAN": DeviceType.FAN,
        "LIGHT": DeviceType.LIGHT,
        "FILTER": DeviceType.FILTER,
    }
    return mapping.get(raw.upper(), DeviceType.SMART_PLUG)


__all__ = ["MijiaMiIOSource", "DeviceException", "_AVAILABLE"]
