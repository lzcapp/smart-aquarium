"""共享发现接口：生成可绑定数据源 / 设备 / 属性选项。

硬性契约：账户无真实凭证时返回 sources:[]，绝不列仿真虚拟设备或凭证值。
"""

from __future__ import annotations

from typing import Any

from app.datasources.manager import DataSourceManager
from app.models.enums import SourceHealth, SourceKind

# 常见温湿度/功率属性，供 UI 下拉展示（仅属性名，无值）
_COMMON_PROPERTIES: dict[str, list[str]] = {
    "THERMOMETER": ["temperature", "humidity"],
    "SMART_PLUG": ["powerW", "state", "on"],
    "LIGHT": ["on", "brightness"],
    "FILTER": ["powerW", "state", "filterLifeLevel"],
    "FAN": ["on", "speed"],
}

# 具备开关控制能力的设备类型（供 switch options 过滤）
_SWITCH_CAPABLE = {"SMART_PLUG", "LIGHT", "FAN", "FILTER", "OTHER"}


def _property_options(properties: dict[str, Any]) -> list[dict[str, Any]]:
    """把设备属性字典转为选项列表（脱敏，仅原始值类型）。"""
    result: list[dict[str, Any]] = []
    for key, value in properties.items():
        if key in ("model", "targetBand"):
            continue
        sample = float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else None
        result.append({"key": key, "label": key, "unit": "", "sampleValue": sample})
    return result


def describe_binding_targets(
    manager: DataSourceManager,
    *,
    filter: str = "metric",
    credential_configured: dict[str, bool] | None = None,
) -> dict[str, Any]:
    """生成级联选项；无真实凭证返回空 sources，绝不列仿真设备。

    Args:
        manager: 账户级数据源管理器。
        filter: 'metric' 返回全部设备属性；'switch' 仅返回具备开关能力的设备。
        credential_configured: 可选，各来源是否配置了凭证（默认从适配器读取）。
    """
    sources: list[dict[str, Any]] = []
    for kind in (SourceKind.CLOUD, SourceKind.LAN):
        source = manager.sources.get(kind)
        if source is None:
            continue
        configured = credential_configured.get(kind.value) if credential_configured else None
        if configured is None:
            try:
                configured = bool(source.credential_configured())
            except Exception:  # noqa: BLE001
                configured = False
        if not configured:
            # 硬性契约：无凭证不展示任何来源，也不列仿真虚拟设备
            continue
        try:
            devices = source.read_devices()
        except Exception:  # noqa: BLE001
            devices = []
        device_options: list[dict[str, Any]] = []
        for device in devices:
            # 仿真来源永不进入选项
            if device.source == SourceKind.SIMULATION:
                continue
            if filter == "switch" and device.type.value not in _SWITCH_CAPABLE:
                continue
            properties = _property_options(device.properties)
            if not properties and filter == "metric":
                properties = [
                    {"key": key, "label": key, "unit": "", "sampleValue": None}
                    for key in _COMMON_PROPERTIES.get(device.type.value, [])
                ]
            device_options.append(
                {
                    "id": device.id,
                    "name": device.name,
                    "properties": properties,
                }
            )
        sources.append(
            {
                "kind": kind.value,
                "name": source.name,
                "configured": True,
                "devices": device_options,
            }
        )
    return {"sources": sources, "virtualProperties": []}


__all__ = ["describe_binding_targets"]
