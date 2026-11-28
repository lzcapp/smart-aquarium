"""aquarium 领域对象：目标水质带（温度/pH/TDS）值对象与校验。"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class TargetBand:
    """区间值对象：min 必须小于 max。"""

    min: float
    max: float

    def __post_init__(self) -> None:
        if self.min >= self.max:
            raise ValueError("区间下限必须小于上限")

    def contains(self, value: float) -> bool:
        """值是否落在区间内（闭区间）。"""
        return self.min <= value <= self.max


@dataclass(frozen=True)
class TargetWater:
    """鱼缸目标水质带集合（温度 / pH / TDS）。"""

    temp: TargetBand
    ph: TargetBand
    tds: TargetBand


__all__ = ["TargetBand", "TargetWater"]
