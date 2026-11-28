"""米家云端适配器（可选依赖，缺失时自动 UNAVAILABLE，绝不崩溃）。

真实 SDK 的方法签名差异全部封装在 MijiaCloudClient 内，便于后续联调微调。
"""

from __future__ import annotations

from datetime import datetime, timedelta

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
    from mijiaAPI import mijiaAPI  # type: ignore[import-not-found]

    _AVAILABLE = True
except ImportError:  # pragma: no cover - 取决于环境是否安装可选库
    mijiaAPI = None  # type: ignore[assignment]
    _AVAILABLE = False

# 米家云端适合提供的指标（室温/湿度/功率；不把室温当缸内水温）
CLOUD_METRICS: frozenset[MetricType] = frozenset(
    {MetricType.AIR_TEMP, MetricType.HUMIDITY, MetricType.POWER_W, MetricType.ENERGY_KWH}
)


class MijiaCloudClient:
    """米家云端 SDK 的薄封装，隔离第三方 API 差异。"""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._client: object | None = None
        self._init_client()

    def _init_client(self) -> None:
        """按常见 mijiaAPI 用法构造客户端；任何失败都置空，不外抛。"""
        if not _AVAILABLE or mijiaAPI is None:
            return
        try:
            credentials = self._settings.cloud_credential_keys
            self._client = mijiaAPI(  # type: ignore[operator]
                userId=credentials["MIJIA_USER_ID"],
                ssecurity=credentials["MIJIA_SSECURITY"],
                deviceId=credentials["MIJIA_DEVICE_ID"],
                serviceToken=credentials["MIJIA_SERVICE_TOKEN"],
            )
        except Exception:  # noqa: BLE001 - SDK 构造异常必须被吞掉
            self._client = None

    @property
    def ready(self) -> bool:
        """SDK 是否构造成功。"""
        return self._client is not None

    def list_devices(self) -> list[dict]:
        """获取设备列表。"""
        if self._client is None:
            raise DataSourceUnavailable("米家云端未初始化")
        result = self._client.get_devices_list()  # type: ignore[attr-defined]
        return list(result or [])

    def get_props(self, did: str, props: list[str]) -> dict:
        """读取设备属性。"""
        if self._client is None:
            raise DataSourceUnavailable("米家云端未初始化")
        result = self._client.get_devices_prop([{"did": did, "props": props}])  # type: ignore[attr-defined]
        if isinstance(result, dict):
            return result
        if isinstance(result, list) and result:
            first = result[0]
            return first if isinstance(first, dict) else {}
        return {}

    def set_prop(self, did: str, prop: str, value: object) -> object:
        """写入设备属性。"""
        if self._client is None:
            raise DataSourceUnavailable("米家云端未初始化")
        return self._client.set_devices_prop([{"did": did, "props": {prop: value}}])  # type: ignore[attr-defined]

    def run_scene(self, scene_id: str) -> object:
        """触发米家场景。"""
        if self._client is None:
            raise DataSourceUnavailable("米家云端未初始化")
        return self._client.run_scene(scene_id)  # type: ignore[attr-defined]

    def get_statistics(self, did: str, days: int) -> object:
        """读取设备耗电统计。"""
        if self._client is None:
            raise DataSourceUnavailable("米家云端未初始化")
        return self._client.get_statistics(did, days)  # type: ignore[attr-defined]


class MijiaCloudSource:
    """米家云端数据源适配器。"""

    name = "米家云端"
    kind = SourceKind.CLOUD

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or get_settings()
        self._client = MijiaCloudClient(self._settings)

    def capabilities(self) -> SourceCapabilities:
        return SourceCapabilities(
            read_metrics=True,
            read_devices=True,
            control_device=True,
            run_scene=True,
            statistics=True,
        )

    def credential_configured(self) -> bool:
        """四个云端凭证键是否均已填写。"""
        return all(value.strip() for value in self._settings.cloud_credential_keys.values())

    def health(self) -> HealthStatus:
        checked = datetime.now(UTC)
        if not _AVAILABLE:
            return HealthStatus(SourceHealth.UNAVAILABLE, "依赖未安装（可选，安装 mijiaAPI 后可用）", checked)
        if not self.credential_configured():
            return HealthStatus(SourceHealth.UNAVAILABLE, "尚未配置米家云端凭证", checked)
        if not self._client.ready:
            return HealthStatus(SourceHealth.UNAVAILABLE, "云端客户端初始化失败（原因已脱敏）", checked)
        try:
            self._client.list_devices()
            return HealthStatus(SourceHealth.OK, "米家云端连接正常", checked)
        except Exception as exc:  # noqa: BLE001
            return HealthStatus(SourceHealth.UNAVAILABLE, redact_detail(exc) or "云端连接失败", checked)

    def read_metrics(
        self,
        metric: MetricType,
        since: datetime,
        until: datetime,
        device_id: str | None = None,
        property_key: str | None = None,
    ) -> list[Reading]:
        if metric not in CLOUD_METRICS and not property_key:
            return []
        if not self.credential_configured() or not _AVAILABLE:
            raise DataSourceUnavailable("米家云端不可用")
        results: list[Reading] = []
        try:
            devices = self._client.list_devices()
        except Exception as exc:  # noqa: BLE001
            raise DataSourceUnavailable(redact_detail(exc) or "读取设备列表失败") from None
        for raw in devices:
            if not isinstance(raw, dict):
                continue
            did = str(raw.get("did", ""))
            if device_id and did != device_id:
                continue
            try:
                props = self._client.get_props(did, [property_key or metric.value])
            except Exception as exc:  # noqa: BLE001
                raise DataSourceUnavailable(redact_detail(exc) or "读取设备属性失败") from None
            value = _extract_value(props, property_key or metric.value)
            if value is None:
                continue
            results.append(
                Reading(
                    source=SourceKind.CLOUD,
                    metric=metric,
                    value=value,
                    unit=_unit_for(metric),
                    ts=datetime.now(UTC),
                    quality=DataQuality.REAL,
                    source_device_id=did or None,
                    property_key=property_key,
                )
            )
        del since, until
        return results

    def read_devices(self) -> list[Device]:
        if not self.credential_configured() or not _AVAILABLE:
            raise DataSourceUnavailable("米家云端不可用")
        try:
            devices = self._client.list_devices()
        except Exception as exc:  # noqa: BLE001
            raise DataSourceUnavailable(redact_detail(exc) or "读取设备列表失败") from None
        result: list[Device] = []
        for raw in devices:
            if not isinstance(raw, dict):
                continue
            did = str(raw.get("did", ""))
            properties: dict[str, object] = {"model": str(raw.get("model", ""))}
            # 暴露常见属性供绑定下拉选择；读取失败不影响设备列表
            try:
                extra = self._client.get_props(did, ["temperature", "humidity", "power"])
                for key, value in extra.items():
                    if isinstance(value, (int, float, str, bool)):
                        properties[key] = value
            except Exception:  # noqa: BLE001
                pass
            result.append(
                Device(
                    id=did,
                    name=str(raw.get("name") or f"云端设备 {did[:6]}"),
                    type=_map_device_type(str(raw.get("model", ""))),
                    online=bool(raw.get("online", True)),
                    properties=properties,
                    source=SourceKind.CLOUD,
                )
            )
        return result

    def control_device(
        self, device_id: str, command: DeviceCommand, value: str | float | None = None
    ) -> CommandResult:
        if not self.credential_configured() or not _AVAILABLE:
            raise DataSourceUnavailable("米家云端不可用")
        command_value = command.value if isinstance(command, DeviceCommand) else str(command)
        try:
            if command_value == "SET_LEVEL":
                if value is None:
                    raise DataSourceUnavailable("档位控制缺少 value 参数")
                self._client.set_prop(device_id, "level", value)
            else:
                self._client.set_prop(device_id, "on", command_value == "ON")
            ok = True
            message = "云端指令已下发"
        except DataSourceUnavailable:
            raise
        except Exception as exc:  # noqa: BLE001
            ok = False
            message = redact_detail(exc) or "云端指令下发失败"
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
        if not self.credential_configured() or not _AVAILABLE:
            raise DataSourceUnavailable("米家云端不可用")
        try:
            self._client.run_scene(scene_id)
            ok = True
            message = "场景已执行"
        except Exception as exc:  # noqa: BLE001
            ok = False
            message = redact_detail(exc) or "场景执行失败"
        return CommandResult(
            ok=ok,
            device_id=scene_id,
            command="RUN_SCENE",
            message=message,
            executed_at=datetime.now(UTC),
            simulated=False,
        )

    def get_statistics(self, device_id: str, days: int = 7) -> list[EnergyPoint]:
        if not self.credential_configured() or not _AVAILABLE:
            raise DataSourceUnavailable("米家云端不可用")
        try:
            raw = self._client.get_statistics(device_id, days)
        except Exception as exc:  # noqa: BLE001
            raise DataSourceUnavailable(redact_detail(exc) or "耗电统计读取失败") from None
        points: list[EnergyPoint] = []
        if isinstance(raw, list):
            for index, item in enumerate(raw):
                if isinstance(item, dict):
                    date_value = str(item.get("date") or (datetime.now(UTC) - timedelta(days=days - 1 - index)).date())
                    kwh = float(item.get("value") or item.get("kwh") or 0.0)
                    points.append(EnergyPoint(date=date_value, kwh=kwh))
        return points


def _extract_value(props: dict, metric: str) -> float | None:
    """从云端属性字典中提取数值字段。"""
    if not isinstance(props, dict):
        return None
    candidates = [metric, metric.lower(), "value", "temperature", "humidity", "power"]
    for key in candidates:
        value = props.get(key)
        if isinstance(value, (int, float)):
            return float(value)
        if isinstance(value, dict) and "value" in value:
            try:
                return float(value["value"])
            except (TypeError, ValueError):
                continue
    return None


def _unit_for(metric: MetricType) -> str:
    """指标单位映射。"""
    return {
        MetricType.AIR_TEMP: "°C",
        MetricType.HUMIDITY: "%",
        MetricType.POWER_W: "W",
        MetricType.ENERGY_KWH: "kWh",
    }.get(metric, "")


def _map_device_type(model: str) -> DeviceType:
    """米家型号粗粒度映射为规范设备类型。"""
    lowered = model.lower()
    if "plug" in lowered or "outlet" in lowered or "socket" in lowered:
        return DeviceType.SMART_PLUG
    if "thermo" in lowered or "sensor" in lowered or "humid" in lowered:
        return DeviceType.THERMOMETER
    if "fan" in lowered:
        return DeviceType.FAN
    if "light" in lowered or "lamp" in lowered:
        return DeviceType.LIGHT
    if "filter" in lowered or "purifier" in lowered:
        return DeviceType.FILTER
    return DeviceType.OTHER if hasattr(DeviceType, "OTHER") else DeviceType.SMART_PLUG


__all__ = ["MijiaCloudClient", "MijiaCloudSource", "_AVAILABLE"]
