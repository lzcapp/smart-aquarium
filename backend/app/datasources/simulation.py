"""仿真数据源：固定种子生成连续曲线，永不伪装真实数据。"""

from __future__ import annotations

import math
import random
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
from app.utils.timeutil import CHINA_TZ, UTC, iso_utc, today_china

SIM_METRICS: tuple[MetricType, ...] = (
    MetricType.WATER_TEMP,
    MetricType.PH,
    MetricType.TDS,
    MetricType.AIR_TEMP,
    MetricType.HUMIDITY,
    MetricType.OUTDOOR_TEMP,
    MetricType.OUTDOOR_HUMIDITY,
    MetricType.FILTER_LIFE_PERCENT,
    MetricType.FILTER_REMAINING_HOURS,
)
SIM_POWER_DEVICES: tuple[tuple[str, float], ...] = (
    ("sim-heater", 38.0),
    ("sim-filter", 12.4),
    ("sim-light", 8.6),
)

_METRIC_CONFIG: dict[MetricType, tuple[str, float, float, float]] = {
    # metric: (unit, 基线, 波动幅度, 噪声幅度)
    MetricType.WATER_TEMP: ("°C", 23.4, 0.42, 0.18),
    MetricType.PH: ("", 6.72, 0.11, 0.04),
    MetricType.TDS: ("ppm", 42.0, 3.6, 1.4),
    MetricType.AIR_TEMP: ("°C", 25.2, 1.8, 0.6),
    MetricType.HUMIDITY: ("%", 55.0, 6.0, 2.0),
    MetricType.OUTDOOR_TEMP: ("°C", 22.0, 2.4, 0.8),
    MetricType.OUTDOOR_HUMIDITY: ("%", 58.0, 8.0, 2.5),
    # 寿命基线：缓慢衰减，固定种子可复现（趋势图历史演示）
    MetricType.FILTER_LIFE_PERCENT: ("%", 82.0, 1.5, 0.4),
    MetricType.FILTER_REMAINING_HOURS: ("h", 108.0, 2.0, 0.8),
}


def _metric_value(metric: MetricType, day_index: int, slot: int, seed: int) -> float:
    """按天序号与采样槽计算确定性指标值（不依赖字符串 hash，跨进程可复现）。"""
    unit, baseline, amplitude, noise = _METRIC_CONFIG[metric]
    del unit
    metric_index = list(MetricType).index(metric)
    rng = random.Random(seed + day_index * 997 + slot * 31 + metric_index * 1013)
    wave = math.sin(day_index / 4.7 + slot * 0.42) * amplitude
    daily = math.sin(day_index / 13.0) * amplitude * 0.35
    jitter = rng.uniform(-noise, noise)
    value = baseline + wave + daily + jitter
    if metric == MetricType.PH:
        return round(min(7.0, max(6.3, value)), 2)
    if metric == MetricType.TDS:
        return round(max(20.0, value), 1)
    if metric in (MetricType.HUMIDITY, MetricType.OUTDOOR_HUMIDITY, MetricType.FILTER_LIFE_PERCENT):
        return round(min(100.0, max(0.0, value)), 1)
    if metric == MetricType.FILTER_REMAINING_HOURS:
        return round(max(0.0, value), 1)
    return round(value, 2)


def generate_series(
    seed: int,
    since: datetime,
    until: datetime,
    metrics: tuple[MetricType, ...] | None = None,
    with_power: bool = True,
) -> list[Reading]:
    """生成 [since, until] 区间内的确定性仿真序列（每日 4 个采样点）。"""
    target_metrics = metrics or SIM_METRICS
    results: list[Reading] = []
    start_day = since.astimezone(CHINA_TZ).date()
    end_day = until.astimezone(CHINA_TZ).date()
    day_count = (end_day - start_day).days + 1

    for day_offset in range(max(0, day_count)):
        current_day = start_day + timedelta(days=day_offset)
        for slot, hour in enumerate((0, 6, 12, 18)):
            ts_local = datetime(current_day.year, current_day.month, current_day.day, hour, tzinfo=CHINA_TZ)
            ts = ts_local.astimezone(UTC)
            if ts < since or ts > until:
                continue
            for metric in target_metrics:
                unit, _, _, _ = _METRIC_CONFIG[metric]
                results.append(
                    Reading(
                        source=SourceKind.SIMULATION,
                        metric=metric,
                        value=_metric_value(metric, day_offset, slot, seed),
                        unit=unit,
                        ts=ts,
                        quality=DataQuality.SIMULATED,
                    )
                )
            if with_power:
                for device_id, power in SIM_POWER_DEVICES:
                    rng = random.Random(seed + day_offset * 131 + slot * 7 + len(device_id))
                    wave = 1.0 + 0.06 * math.sin(day_offset / 3 + slot)
                    results.append(
                        Reading(
                            source=SourceKind.SIMULATION,
                            metric=MetricType.POWER_W,
                            value=round(power * wave + rng.uniform(-0.4, 0.4), 2),
                            unit="W",
                            ts=ts,
                            quality=DataQuality.SIMULATED,
                            source_device_id=device_id,
                        )
                    )
    return results


class SimulationSource:
    """仿真数据源：兜底可用，所有控制指令均标记为 simulated。"""

    name = "仿真数据"
    kind = SourceKind.SIMULATION

    def __init__(self, seed: int | None = None) -> None:
        settings: Settings = get_settings()
        self.seed: int = seed if seed is not None else settings.sim_seed

    def capabilities(self) -> SourceCapabilities:
        return SourceCapabilities(
            read_metrics=True,
            read_devices=True,
            control_device=True,
            run_scene=True,
            statistics=True,
        )

    def credential_configured(self) -> bool:
        """仿真源无需凭证。"""
        return True

    def health(self) -> HealthStatus:
        return HealthStatus(SourceHealth.OK, "仿真数据已就绪", datetime.now(UTC))

    def read_metrics(
        self,
        metric: MetricType,
        since: datetime,
        until: datetime,
        device_id: str | None = None,
        property_key: str | None = None,
    ) -> list[Reading]:
        # 仿真虚拟属性名即语义 key，可直接映射到对应序列
        target = metric
        if property_key:
            try:
                candidate = MetricType(str(property_key).upper())
                if candidate in SIM_METRICS:
                    target = candidate
            except ValueError:
                pass
        include_power = target == MetricType.POWER_W
        items = generate_series(
            self.seed,
            since,
            until,
            metrics=(target,) if target in SIM_METRICS else (),
            with_power=include_power,
        )
        if device_id:
            items = [item for item in items if item.source_device_id == device_id]
        elif target != MetricType.POWER_W:
            items = [item for item in items if item.source_device_id is None]
        return items

    def read_devices(self) -> list[Device]:
        return [
            Device(
                id="sim-heater",
                name="加热棒插座",
                type=DeviceType.SMART_PLUG,
                online=True,
                properties={"powerW": 38.0, "state": "ON", "targetBand": "23–24°C"},
                source=SourceKind.SIMULATION,
                capabilities=["ON", "OFF"],
            ),
            Device(
                id="sim-filter",
                name="过滤泵插座",
                type=DeviceType.FILTER,
                online=True,
                properties={"powerW": 12.4, "state": "ON"},
                source=SourceKind.SIMULATION,
                capabilities=["ON", "OFF"],
            ),
            Device(
                id="sim-light",
                name="缸灯",
                type=DeviceType.LIGHT,
                online=True,
                properties={"powerW": 8.6, "state": "OFF"},
                source=SourceKind.SIMULATION,
                capabilities=["ON", "OFF"],
            ),
            Device(
                id="sim-thermo",
                name="仿真温湿度计",
                type=DeviceType.THERMOMETER,
                online=True,
                properties={"temperature": 25.2, "humidity": 55.0, "state": "ON"},
                source=SourceKind.SIMULATION,
                capabilities=[],
            ),
        ]

    def control_device(
        self, device_id: str, command: DeviceCommand, value: str | float | None = None
    ) -> CommandResult:
        """仿真控制：只返回结果，绝不向真实设备发指令。"""
        known = {device.id for device in self.read_devices()}
        ok = device_id in known
        command_value = command.value if isinstance(command, DeviceCommand) else str(command)
        return CommandResult(
            ok=ok,
            device_id=device_id,
            command=command_value,
            message="仿真指令已模拟执行，未下发真实设备" if ok else "未知的仿真设备",
            executed_at=datetime.now(UTC),
            simulated=True,
            requested_value=value,
            actual_value=value if ok and command_value == "SET_LEVEL" else None,
            mode="LEVEL" if command_value == "SET_LEVEL" else "SWITCH",
        )

    def run_scene(self, scene_id: str) -> CommandResult:
        """仿真场景：只返回结果。"""
        return CommandResult(
            ok=True,
            device_id=scene_id,
            command="RUN_SCENE",
            message="仿真场景已模拟执行，未下发真实设备",
            executed_at=datetime.now(UTC),
            simulated=True,
        )

    def get_statistics(self, device_id: str, days: int = 7) -> list[EnergyPoint]:
        """返回近 N 日合理耗电基线。"""
        base = {"sim-heater": 0.92, "sim-filter": 0.30, "sim-light": 0.21}.get(device_id, 0.3)
        today = today_china()
        result: list[EnergyPoint] = []
        for offset in range(days - 1, -1, -1):
            day = today - timedelta(days=offset)
            rng = random.Random(self.seed + offset + len(device_id))
            result.append(
                EnergyPoint(
                    date=day.strftime("%Y-%m-%d"),
                    kwh=round(base * (1 + rng.uniform(-0.12, 0.15)), 3),
                )
            )
        return result


def simulation_baseline_series(days: int = 30, seed: int | None = None) -> list[dict[str, object]]:
    """供 seed 使用的序列化基线数据（默认近 30 天）。"""
    settings = get_settings()
    chosen_seed = seed if seed is not None else settings.sim_seed
    until = datetime.now(UTC)
    since = until - timedelta(days=days - 1)
    series = generate_series(chosen_seed, since, until)
    return [
        {
            "metric": item.metric.value,
            "value": item.value,
            "unit": item.unit,
            "source": item.source.value,
            "source_device_id": item.source_device_id,
            "quality": item.quality.value,
            "ts": iso_utc(item.ts),
        }
        for item in series
    ]


__all__ = ["SimulationSource", "generate_series", "simulation_baseline_series", "DataSourceUnavailable"]
