"""water 领域对象：换水量、水源、换水比例（纯 Python，无 ORM 依赖）。"""

from __future__ import annotations

from dataclasses import dataclass

# 换水量上限保护：超过缸容 2 倍需二次确认
LARGE_VOLUME_FACTOR = 2.0
MAX_VOLUME_L = 2000.0


@dataclass(frozen=True)
class Volume:
    """换水/加水量值对象（升），必须为正且不超过硬上限。"""

    liters: float

    def __post_init__(self) -> None:
        if self.liters <= 0:
            raise ValueError("水量必须大于 0")
        if self.liters > MAX_VOLUME_L:
            raise ValueError(f"水量不能超过 {MAX_VOLUME_L:g} L")


def change_ratio(volume_l: float, tank_volume_l: float) -> float:
    """换水比例 = 水量 / 缸容；缸容非法时返回 0。"""
    if tank_volume_l <= 0:
        return 0.0
    return round(volume_l / tank_volume_l, 4)


def exceeds_large_threshold(volume_l: float, tank_volume_l: float) -> bool:
    """水量是否超过缸容的 2 倍（需二次确认）。"""
    if tank_volume_l <= 0:
        return False
    return volume_l > tank_volume_l * LARGE_VOLUME_FACTOR


@dataclass(frozen=True)
class WaterChanged:
    """领域事件：一次换水/加水已记录。"""

    owner_id: int
    tank_id: int
    volume_l: float
    water_type: str


__all__ = [
    "Volume",
    "change_ratio",
    "exceeds_large_threshold",
    "WaterChanged",
    "LARGE_VOLUME_FACTOR",
    "MAX_VOLUME_L",
]
