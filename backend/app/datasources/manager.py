"""数据源管理器：策略路由、探活、连续失败降级与凭证热重载。

这是所有上层业务访问数据源的唯一出口。
"""

from __future__ import annotations

import asyncio
import time
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from app.config import Settings, get_settings, settings_with_credentials
from app.datasources.base import (
    CommandResult,
    DataSource,
    DataSourceUnavailable,
    Device,
    EnergyPoint,
    HealthStatus,
    Reading,
)
from app.datasources.cloud import MijiaCloudSource
from app.datasources.lan import MijiaMiIOSource
from app.datasources.manual import ManualSource
from app.datasources.simulation import SimulationSource
from app.db.base import SessionLocal
from app.metrics.registry import REGISTRY
from app.models.enums import DeviceCommand, MetricType, SourceHealth, SourceKind, SourceMode
from app.repositories.metric_binding_repo import MetricBindingRepo
from app.utils.redact import redact_detail, safe_message
from app.utils.timeutil import iso_utc


def build_sources(
    settings: Settings | None = None, credentials: dict[str, str] | None = None
) -> dict[SourceKind, DataSource]:
    """构建四个数据源实例；credentials 为账户级解密后的凭证覆盖。"""
    chosen = settings or get_settings()
    effective = settings_with_credentials(chosen, credentials or {})
    return {
        SourceKind.CLOUD: MijiaCloudSource(effective),
        SourceKind.LAN: MijiaMiIOSource(effective),
        SourceKind.MANUAL: ManualSource(),
        SourceKind.SIMULATION: SimulationSource(effective.sim_seed),
    }


@dataclass(frozen=True, slots=True)
class BindingCandidate:
    """绑定候选快照，避免跨 Session 持有 ORM 对象。"""

    id: int
    semantic_key: str
    source_kind: str
    source_device_id: str | None
    property_key: str
    unit: str
    scale_factor: float
    offset: float
    priority: int
    is_primary: bool


class BindingResolver:
    """绑定候选查询与短 TTL 缓存；CRUD 后可 invalidate。"""

    def __init__(
        self, session_factory=SessionLocal, cache_ttl: float = 5.0, owner_id: int = 1
    ) -> None:
        self._session_factory = session_factory
        self.cache_ttl = cache_ttl
        self.owner_id = owner_id
        self._cache: dict[str, tuple[float, list[BindingCandidate]]] = {}

    def resolve(self, semantic_key: str) -> list[BindingCandidate]:
        """返回启用候选（primary → priority → id），按账户过滤。"""
        now = time.monotonic()
        cached = self._cache.get(semantic_key)
        if cached and now - cached[0] < self.cache_ttl:
            return cached[1]
        db = self._session_factory()
        try:
            rows = MetricBindingRepo(db, owner_id=self.owner_id).candidates(semantic_key)
            candidates = [
                BindingCandidate(
                    id=row.id,
                    semantic_key=row.semantic_key,
                    source_kind=row.source_kind,
                    source_device_id=row.source_device_id,
                    property_key=row.property_key,
                    unit=row.unit,
                    scale_factor=float(row.scale_factor),
                    offset=float(row.offset),
                    priority=int(row.priority),
                    is_primary=bool(row.is_primary),
                )
                for row in rows
            ]
        finally:
            db.close()
        self._cache[semantic_key] = (now, candidates)
        return candidates

    def invalidate(self) -> None:
        """清空全部候选缓存。"""
        self._cache.clear()


class DataSourceManager:
    """数据源组合根：统一选择、合并、降级与状态上报。"""

    def __init__(
        self,
        settings: Settings | None = None,
        owner_id: int = 1,
        credentials: dict[str, str] | None = None,
    ) -> None:
        self.owner_id = int(owner_id)
        self.settings: Settings = settings or get_settings()
        self._credentials: dict[str, str] = dict(credentials or {})
        self.sources: dict[SourceKind, DataSource] = build_sources(self.settings, self._credentials)
        self.mode: SourceMode = self._parse_mode(self.settings.data_source_mode)
        self.failure_counts: dict[str, int] = defaultdict(int)
        self.degraded_reason: str | None = None
        self.updated_at: str = iso_utc()
        self._active: DataSource = self.sources[SourceKind.SIMULATION]
        self._bindings = BindingResolver(owner_id=self.owner_id)
        self._probe_task: asyncio.Task | None = None
        self._pick_active()

    @staticmethod
    def _parse_mode(raw: str) -> SourceMode:
        """安全解析运行模式，非法值回退 auto。"""
        try:
            return SourceMode(str(raw).strip().upper())
        except ValueError:
            return SourceMode.AUTO

    # ------------------------------------------------------------------
    # 选择与降级
    # ------------------------------------------------------------------
    @staticmethod
    def _healthy(source: DataSource) -> bool:
        """凭证齐备且健康检查通过才算可用；异常一律视为不可用。"""
        try:
            return source.credential_configured() and source.health().state == SourceHealth.OK
        except Exception:  # noqa: BLE001
            return False

    def _set_active(self, source: DataSource, reason: str | None = None) -> None:
        """切换当前生效源并记录时间。"""
        self._active = source
        self.degraded_reason = reason
        self.updated_at = iso_utc()

    def _pick_active(self) -> None:
        """按模式选择生效源；任何不可用都落到仿真，绝不误报真实数据。"""
        simulation = self.sources[SourceKind.SIMULATION]
        if self.mode == SourceMode.AUTO:
            # 自动模式仅让真实源（云端/局域网）抢占 active；
            # 手动录入作为补充源始终并入趋势，不独占 active，
            # 否则空 .env 会因手动源“始终可用”而错误地退出演示模式。
            for kind in (SourceKind.CLOUD, SourceKind.LAN):
                source = self.sources[kind]
                if self._healthy(source):
                    self._set_active(source)
                    return
            self._set_active(simulation)
            return

        if self.mode == SourceMode.SIMULATION:
            self._set_active(simulation)
            return

        kind = SourceKind(self.mode.value)
        source = self.sources[kind]
        if self._healthy(source):
            self._set_active(source)
            return
        self._set_active(
            simulation,
            f"{kind.value} 数据源不可用，已自动切换为仿真数据",
        )

    def active(self) -> DataSource:
        """返回当前生效的数据源。"""
        return self._active

    def _record_failure(self, source: DataSource, message: str = "") -> None:
        """累计失败次数，达到阈值切换到仿真。"""
        key = source.kind.value
        self.failure_counts[key] += 1
        threshold = max(1, int(self.settings.degrade_after_failures))
        if self.failure_counts[key] >= threshold and self._active.kind == source.kind:
            detail = redact_detail(message) or "数据源连续失败"
            self._set_active(
                self.sources[SourceKind.SIMULATION],
                f"{source.name}连续失败 {self.failure_counts[key]} 次，已降级为仿真数据（{detail}）",
            )

    def _record_success(self, source: DataSource) -> None:
        """成功后清零失败计数，并在满足条件时尝试恢复真实源。"""
        self.failure_counts[source.kind.value] = 0
        if self._active.kind == SourceKind.SIMULATION and self.degraded_reason and self._healthy(source):
            self._pick_active()

    # ------------------------------------------------------------------
    # 业务读取
    # ------------------------------------------------------------------
    def read_metrics(
        self,
        metric: MetricType,
        since: datetime,
        until: datetime,
        device_id: str | None = None,
        property_key: str | None = None,
    ) -> list[Reading]:
        """读取当前源指标，并始终并入手动补录；按时间戳去重后排序。"""
        results: list[Reading] = []
        try:
            results.extend(self._active.read_metrics(metric, since, until, device_id, property_key))
            self._record_success(self._active)
        except Exception as exc:  # noqa: BLE001 - 数据源异常不得冒泡到路由层
            self._record_failure(self._active, safe_message(exc))
            results.extend(self.sources[SourceKind.SIMULATION].read_metrics(metric, since, until, device_id))

        if self._active.kind != SourceKind.MANUAL:
            try:
                results.extend(
                    self.sources[SourceKind.MANUAL].read_metrics(metric, since, until, device_id)
                )
            except Exception:  # noqa: BLE001 - 手动源读取失败不影响主源
                pass

        seen: set[tuple[str, str, str, str]] = set()
        unique: list[Reading] = []
        for item in results:
            key = (
                item.metric.value if isinstance(item.metric, MetricType) else str(item.metric),
                iso_utc(item.ts),
                item.source.value if isinstance(item.source, SourceKind) else str(item.source),
                item.source_device_id or "",
            )
            if key in seen:
                continue
            seen.add(key)
            unique.append(item)
        unique.sort(key=lambda item: item.ts)
        return unique

    def read_semantic_metric(self, key: str, since: datetime, until: datetime) -> list[Reading]:
        """按语义 key 读取实时视图；不写库，绑定失败逐个候选回退，全失败落仿真。"""
        canonical = REGISTRY.canonical(key)
        candidates = self._bindings.resolve(canonical)
        results: list[Reading] = []

        if not candidates:
            results.extend(self._read_by_kind(MetricType(canonical), since, until))
        else:
            for binding in candidates:
                source = self.sources.get(SourceKind(binding.source_kind))
                if source is None:
                    continue
                try:
                    items = source.read_metrics(
                        metric=MetricType(canonical),
                        since=since,
                        until=until,
                        device_id=binding.source_device_id,
                        property_key=binding.property_key,
                    )
                except Exception as exc:  # noqa: BLE001 - 逐候选降级
                    self._record_failure(source, safe_message(exc))
                    continue
                self._record_success(source)
                for item in items:
                    raw = float(item.value) * binding.scale_factor + binding.offset
                    item.metric = canonical
                    item.value = round(raw, 4)
                    item.unit = binding.unit or item.unit or (REGISTRY.get(canonical).unit if REGISTRY.get(canonical) else "")
                    item.property_key = binding.property_key
                    item.binding_id = binding.id
                results.extend(items)
                if results:
                    break

        # 手动补录始终并入，确保「手动与仿真同图」；若候选本身是手动源则不重复叠加
        if not any(binding.source_kind == SourceKind.MANUAL.value for binding in candidates):
            try:
                results.extend(
                    self.sources[SourceKind.MANUAL].read_metrics(MetricType(canonical), since, until)
                )
            except Exception:  # noqa: BLE001
                pass

        if not results:
            results.extend(
                self.sources[SourceKind.SIMULATION].read_metrics(
                    MetricType(canonical), since, until
                )
            )
        return self._dedupe_and_sort(results)

    def _read_by_kind(self, metric: MetricType, since: datetime, until: datetime) -> list[Reading]:
        """未绑定时的旧链路读取（当前源 + 手动补录）。"""
        try:
            items = self._active.read_metrics(metric, since, until)
            self._record_success(self._active)
        except Exception as exc:  # noqa: BLE001
            self._record_failure(self._active, safe_message(exc))
            items = self.sources[SourceKind.SIMULATION].read_metrics(metric, since, until)
        try:
            items.extend(self.sources[SourceKind.MANUAL].read_metrics(metric, since, until))
        except Exception:  # noqa: BLE001
            pass
        return items

    @staticmethod
    def _dedupe_and_sort(items: list[Reading]) -> list[Reading]:
        """按 (metric, ts, source, device, property) 去重并升序。"""
        seen: set[tuple[str, str, str, str, str]] = set()
        result: list[Reading] = []
        for item in items:
            key = (
                item.metric.value if isinstance(item.metric, MetricType) else str(item.metric),
                iso_utc(item.ts),
                item.source.value if isinstance(item.source, SourceKind) else str(item.source),
                item.source_device_id or "",
                item.property_key or "",
            )
            if key in seen:
                continue
            seen.add(key)
            result.append(item)
        result.sort(key=lambda item: item.ts)
        return result

    def read_devices(self) -> list[Device]:
        """读取设备列表；当前源不支持时回退仿真设备。"""
        source = self._active
        if not source.capabilities().read_devices:
            source = self.sources[SourceKind.SIMULATION]
        try:
            devices = source.read_devices()
            self._record_success(source)
            return devices
        except Exception as exc:  # noqa: BLE001
            self._record_failure(source, safe_message(exc))
            return self.sources[SourceKind.SIMULATION].read_devices()

    def control_device(
        self, device_id: str, command: DeviceCommand, value: str | float | None = None
    ) -> CommandResult:
        """下发控制；不支持或失败时回退仿真并返回 simulated=true。"""
        source = self._active
        if source.capabilities().control_device:
            try:
                result = source.control_device(device_id, command, value)
                if result.ok:
                    self._record_success(source)
                else:
                    self._record_failure(source, result.message)
                return result
            except Exception as exc:  # noqa: BLE001
                self._record_failure(source, safe_message(exc))
        return self.sources[SourceKind.SIMULATION].control_device(device_id, command, value)

    def run_scene(self, scene_id: str) -> CommandResult:
        """执行场景；不支持或失败时回退仿真。"""
        source = self._active
        if source.capabilities().run_scene:
            try:
                result = source.run_scene(scene_id)
                if result.ok:
                    self._record_success(source)
                else:
                    self._record_failure(source, result.message)
                return result
            except Exception as exc:  # noqa: BLE001
                self._record_failure(source, safe_message(exc))
        return self.sources[SourceKind.SIMULATION].run_scene(scene_id)

    def get_statistics(self, device_id: str, days: int = 7) -> list[EnergyPoint]:
        """耗电统计；当前源不支持时回退仿真基线。"""
        source = self._active
        if not source.capabilities().statistics:
            source = self.sources[SourceKind.SIMULATION]
        try:
            points = source.get_statistics(device_id, days)
            self._record_success(source)
            return points
        except Exception as exc:  # noqa: BLE001
            self._record_failure(source, safe_message(exc))
            return self.sources[SourceKind.SIMULATION].get_statistics(device_id, days)

    # ------------------------------------------------------------------
    # 管理与状态
    # ------------------------------------------------------------------
    def test_connection(self, kind: SourceKind) -> dict[str, Any]:
        """测试指定数据源连接，返回脱敏结果。"""
        source = self.sources.get(kind)
        if source is None:
            return {
                "ok": False,
                "detail": "未知数据源",
                "latencyMs": 0,
                "checkedAt": iso_utc(),
            }
        started = time.monotonic()
        try:
            health = source.health()
            ok = health.state == SourceHealth.OK
            detail = health.detail
        except Exception as exc:  # noqa: BLE001
            ok = False
            detail = safe_message(exc)
        latency = int((time.monotonic() - started) * 1000)
        return {
            "ok": ok,
            "detail": redact_detail(detail),
            "latencyMs": latency,
            "checkedAt": iso_utc(),
        }

    def set_mode(self, mode: SourceMode) -> dict[str, Any]:
        """热切换运行模式。"""
        self.mode = self._parse_mode(str(mode.value if hasattr(mode, "value") else mode))
        self.failure_counts.clear()
        self._pick_active()
        return self.status()

    def set_credentials(self, credentials: dict[str, str]) -> dict[str, Any]:
        """用账户级凭证重建适配器（热生效）。"""
        self._credentials = dict(credentials)
        self.sources = build_sources(self.settings, self._credentials)
        self.failure_counts.clear()
        self._pick_active()
        return self.status()

    def reload_credentials(self) -> dict[str, Any]:
        """重建适配器；账户级凭证由管理器缓存层在调用前注入。"""
        self.sources = build_sources(self.settings, self._credentials)
        self.failure_counts.clear()
        self._pick_active()
        return self.status()

    def probe_once(self) -> None:
        """后台单次探活：真实源连续失败达阈值即降级。"""
        for kind in (SourceKind.CLOUD, SourceKind.LAN):
            source = self.sources[kind]
            if not source.credential_configured():
                continue
            try:
                health = source.health()
            except Exception as exc:  # noqa: BLE001
                health = HealthStatus(SourceHealth.UNAVAILABLE, safe_message(exc), datetime.now())

            if health.state == SourceHealth.OK:
                if self._active.kind == kind:
                    self.failure_counts[kind.value] = 0
                elif self._active.kind == SourceKind.SIMULATION and self.degraded_reason:
                    self._pick_active()
                continue

            self.failure_counts[kind.value] += 1
            threshold = max(1, int(self.settings.degrade_after_failures))
            if self._active.kind == kind and self.failure_counts[kind.value] >= threshold:
                self._set_active(
                    self.sources[SourceKind.SIMULATION],
                    f"{source.name}健康检查连续失败 {self.failure_counts[kind.value]} 次，已降级为仿真数据",
                )

    async def _probe_loop(self) -> None:
        """周期探活循环。"""
        while True:
            await asyncio.sleep(max(1, int(self.settings.probe_interval_sec)))
            try:
                self.probe_once()
            except Exception:  # noqa: BLE001 - 后台任务永不退出
                pass

    def start_probe(self) -> None:
        """启动后台探活任务（无事件循环时静默跳过）。"""
        if self._probe_task is not None and not self._probe_task.done():
            return
        try:
            self._probe_task = asyncio.create_task(self._probe_loop())
        except RuntimeError:  # pragma: no cover - 无运行中的事件循环
            self._probe_task = None

    async def stop_probe(self) -> None:
        """停止后台探活任务；跨事件循环时不 await，避免 RuntimeError。"""
        task = self._probe_task
        if task is None:
            return
        try:
            task.cancel()
        except Exception:  # noqa: BLE001
            self._probe_task = None
            return
        # 仅当任务归属当前运行的事件循环时才 await，否则跨循环 await 会抛
        # RuntimeError: await wasn't used with future（TestClient 多次 enter/exit 场景）。
        try:
            current_loop = asyncio.get_running_loop()
        except RuntimeError:
            current_loop = None
        if current_loop is not None and task.get_loop() is current_loop:
            try:
                await task
            except asyncio.CancelledError:
                pass
            except Exception:  # noqa: BLE001 - 关闭阶段吞掉任务异常
                pass
        self._probe_task = None

    def invalidate_bindings(self) -> None:
        """绑定 CRUD 后清空候选缓存，使下一次读取立即生效。"""
        self._bindings.invalidate()

    def status(self) -> dict[str, Any]:
        """生成 SourceStatusDTO 字典（camelCase 键，供 Pydantic 序列化）。"""
        descriptors: list[dict[str, Any]] = []
        for kind in (SourceKind.CLOUD, SourceKind.LAN, SourceKind.MANUAL, SourceKind.SIMULATION):
            source = self.sources.get(kind)
            if source is None:
                continue
            try:
                configured = bool(source.credential_configured())
            except Exception:  # noqa: BLE001
                configured = False
            try:
                health = source.health()
                health_value = health.state.value
                detail = health.detail
            except Exception as exc:  # noqa: BLE001
                health_value = SourceHealth.UNAVAILABLE.value
                detail = safe_message(exc)
            descriptors.append(
                {
                    "kind": kind.value,
                    "name": source.name,
                    "configured": configured,
                    "health": health_value,
                    "detail": redact_detail(detail),
                    "capabilities": source.capabilities().to_dict(),
                }
            )

        try:
            active_health = self._active.health().state.value
        except Exception:  # noqa: BLE001
            active_health = SourceHealth.UNAVAILABLE.value

        return {
            "mode": self.mode.value,
            "activeSource": self._active.kind.value,
            "sourceHealth": active_health,
            "isSimulation": self._active.kind == SourceKind.SIMULATION,
            "degradedReason": self.degraded_reason,
            "sources": descriptors,
            "updatedAt": iso_utc(),
        }


_managers: dict[int, DataSourceManager] = {}


def get_manager(user_id: int | None = None) -> DataSourceManager:
    """按账户 id 缓存管理器，杜绝跨账户串号。

    未传 user_id 时从 ContextVar 读取当前账户（默认 bootstrap=1，仅供启动/测试）。
    """
    if user_id is not None:
        owner = int(user_id)
    else:
        from app.middleware.auth import current_owner_id

        owner = int(current_owner_id.get())
    manager = _managers.get(owner)
    if manager is None:
        # 载入该账户的加密凭证（读不到按未配置处理），杜绝跨账户凭证串用
        try:
            from app.services.credential_service import load_credentials_for_user

            credentials = load_credentials_for_user(owner)
        except Exception:  # noqa: BLE001
            credentials = {}
        manager = DataSourceManager(owner_id=owner, credentials=credentials)
        _managers[owner] = manager
    return manager


def set_manager(manager: DataSourceManager | None, user_id: int | None = None) -> None:
    """替换指定账户的管理器（测试隔离使用）；None 表示清除默认实例。"""
    owner = int(user_id) if user_id is not None else 1
    if manager is None:
        _managers.pop(owner, None)
    else:
        _managers[owner] = manager


def invalidate_manager(user_id: int) -> None:
    """凭证变更后失效该账户的管理器，下次访问重建。"""
    _managers.pop(int(user_id), None)


__all__ = [
    "BindingCandidate",
    "BindingResolver",
    "DataSourceManager",
    "build_sources",
    "get_manager",
    "invalidate_manager",
    "set_manager",
    "DataSourceUnavailable",
]
