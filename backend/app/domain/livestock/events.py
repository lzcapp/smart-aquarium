"""livestock 领域对象与领域事件（纯 Python，无 ORM 依赖）。

这些对象表达业务语义与不变量，供应用服务编排时使用；持久化由 models 承担。
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Species:
    """物种值对象（品种名 + 分类）。"""

    name: str
    category: str

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("品种名称不能为空")


@dataclass(frozen=True)
class BodyLength:
    """体长值对象：单位 cm，必须为正。"""

    cm: float

    def __post_init__(self) -> None:
        if self.cm <= 0:
            raise ValueError("体长必须大于 0")


# 数量增减方向：ADD 增加，REMOVE/DEATH/TRANSFER 减少，SICK/RECOVER 不变
_INCREASE_EVENTS = {"ADD"}
_DECREASE_EVENTS = {"REMOVE", "DEATH", "TRANSFER"}


def count_delta(event_type: str, count: int) -> int:
    """按事件类型计算档案数量变化（正/负/零）。"""
    if count <= 0:
        raise ValueError("数量必须大于 0")
    if event_type in _INCREASE_EVENTS:
        return count
    if event_type in _DECREASE_EVENTS:
        return -count
    return 0


@dataclass(frozen=True)
class FishAdded:
    """领域事件：一批鱼/草被加入（供 insights 缓存失效等 best-effort 订阅）。"""

    owner_id: int
    tank_id: int
    creature_id: int
    species_name: str
    count: int


@dataclass(frozen=True)
class LivestockReduced:
    """领域事件：一批鱼/草数量减少（移除/死亡/转移）。"""

    owner_id: int
    tank_id: int
    creature_id: int
    species_name: str
    count: int


__all__ = [
    "Species",
    "BodyLength",
    "count_delta",
    "FishAdded",
    "LivestockReduced",
]
