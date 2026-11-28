"""共享解析基类：解析绑定目标、统一异常→记失败→仿真回退逻辑。

指标绑定与自定义开关共用 try_call 与 resolve_target，避免各写一套 try/except。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, TypeVar

from app.bindings.target import BindingTarget
from app.datasources.base import CommandResult, DataSource, DataSourceUnavailable
from app.datasources.manager import DataSourceManager
from app.models.enums import SourceHealth, SourceKind
from app.utils.redact import safe_message

T = TypeVar("T")


@dataclass(slots=True)
class ResolutionResult:
    """一次解析/调用的结果：数据 + 是否走了仿真回退。"""

    value: Any
    simulated: bool = False
    detail: str = ""


class BindingResolver:
    """共享解析基类（非 ORM 缓存，仅负责目标解析与失败回退）。"""

    def __init__(self, manager: DataSourceManager) -> None:
        self.manager = manager

    def resolve_target(self, target: BindingTarget) -> DataSource | None:
        """按 source_kind 取适配器，并校验凭证与健康；不可用返回 None。"""
        source = self.manager.sources.get(target.source_kind)
        if source is None:
            return None
        try:
            if not source.credential_configured():
                return None
            if source.health().state != SourceHealth.OK:
                return None
        except Exception:  # noqa: BLE001
            return None
        return source

    def try_call(
        self,
        target: BindingTarget,
        fn: Callable[[DataSource], T],
        fallback: Callable[[], T],
    ) -> ResolutionResult:
        """尝试在真实源执行；任何失败都记失败并回退，绝不外抛异常。"""
        source = self.resolve_target(target)
        if source is not None:
            try:
                return ResolutionResult(value=fn(source), simulated=False)
            except Exception as exc:  # noqa: BLE001
                self.manager._record_failure(source, safe_message(exc))
        return ResolutionResult(value=fallback(), simulated=True, detail="已回退仿真")

    def control(
        self,
        target: BindingTarget,
        fn: Callable[[DataSource], CommandResult],
    ) -> ResolutionResult:
        """控制指令：真实源失败回退仿真，并强制标记 simulated=true。"""
        source = self.resolve_target(target)
        if source is not None:
            try:
                result = fn(source)
                if result.ok:
                    return ResolutionResult(value=result, simulated=result.simulated)
                self.manager._record_failure(source, result.message)
            except Exception as exc:  # noqa: BLE001
                self.manager._record_failure(source, safe_message(exc))
        simulation = self.manager.sources.get(SourceKind.SIMULATION)
        if simulation is None:
            raise DataSourceUnavailable("仿真源不可用")
        sim_result = simulation.control_device(target.source_device_id or "", "ON")
        # 设计 §1.4：解析不到目标设备时回退仿真，返回 simulated=true 且 ok=true。
        sim_result.ok = True
        sim_result.simulated = True
        return ResolutionResult(value=sim_result, simulated=True)


__all__ = ["BindingResolver", "ResolutionResult"]
