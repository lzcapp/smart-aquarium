"""告警阈值判定；仿真或非真实指标不产生伪告警。"""

from __future__ import annotations

from typing import Any

from app.metrics.registry import REGISTRY
from app.utils.timeutil import iso_utc


class AlertService:
    """阈值判定服务。"""

    @staticmethod
    def evaluate(
        metrics: dict[str, Any],
        devices: list[dict[str, Any]],
        settings: dict[str, Any],
        is_simulation: bool = False,
    ) -> list[dict[str, Any]]:
        """返回告警列表，按 (metric, level) 去重。"""
        if is_simulation:
            return []

        alerts: list[dict[str, Any]] = []
        seen: set[tuple[str, str]] = set()

        def add(level: str, code: str, message: str, metric: str, value: float | None) -> None:
            key = (metric, level)
            if key in seen:
                return
            seen.add(key)
            alerts.append(
                {
                    "level": level,
                    "code": code,
                    "kind": "THRESHOLD",
                    "message": message,
                    "metric": metric,
                    "value": value,
                    "detectedAt": iso_utc(),
                }
            )

        qualities: dict[str, str] = metrics.get("metricQualities") or {}
        if (qualities.get("WATER_TEMP") or metrics.get("waterTempQuality") or "") == "SIMULATED":
            # 仿真水温不告警
            pass
        else:
            rules = settings.get("alert_rules") or {}
            definition = REGISTRY.get("WATER_TEMP")
            registry_thresholds = (definition.thresholds if definition else None) or {}
            temp = metrics.get("waterTemp")
            if isinstance(temp, (int, float)):
                low = float(rules.get("waterTempMin", registry_thresholds.get("min", 20.0)))
                high = float(rules.get("waterTempMax", registry_thresholds.get("max", 30.0)))
                if temp < low:
                    add(
                        "DANGER",
                        "WATER_TEMP_LOW",
                        f"水温 {temp:.1f}°C 低于安全下限 {low:.0f}°C，请检查加热设备",
                        "WATER_TEMP",
                        float(temp),
                    )
                elif temp > high:
                    add(
                        "DANGER",
                        "WATER_TEMP_HIGH",
                        f"水温 {temp:.1f}°C 高于安全上限 {high:.0f}°C，请注意散热",
                        "WATER_TEMP",
                        float(temp),
                    )

        power_min = float((settings.get("alert_rules") or {}).get("powerMinW", 5.0))
        for device in devices:
            if not device.get("online"):
                add(
                    "WARN",
                    "DEVICE_OFFLINE",
                    f"设备「{device.get('name', '未知设备')}」当前离线",
                    f"DEVICE:{device.get('id', '')}",
                    None,
                )
                continue
            props = device.get("properties") or {}
            power = props.get("powerW")
            if isinstance(power, (int, float)) and 0 < float(power) < power_min:
                add(
                    "WARN",
                    "POWER_LOW",
                    f"设备「{device.get('name', '未知设备')}」功率仅 {power:.1f}W，可能未正常工作",
                    "POWER_W",
                    float(power),
                )
        return alerts


__all__ = ["AlertService"]
