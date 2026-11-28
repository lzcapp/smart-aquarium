"""语义指标注册表：DB 驱动 + 代码种子兜底 + TTL 缓存。

运行时以 metric_definitions / metric_groups 表为准；代码中的 DEFAULT_METRICS
仅作为首次种子的来源。前端字典完全由 GET /api/metrics/dictionary 下发。
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from typing import Any

from app.middleware.auth import current_owner_id
from app.utils.timeutil import iso_utc

METRIC_DICT_VERSION = "2"

GROUP_LABELS: dict[str, str] = {
    "TANK": "鱼缸内",
    "INDOOR": "室内",
    "OUTDOOR": "室外",
    "DEVICE": "设备",
    "CONSUMABLE": "耗材",
}


@dataclass(frozen=True, slots=True)
class MetricDefinition:
    """单个语义指标定义（通用渲染字段供前端使用）。"""

    key: str
    label: str
    unit: str
    group: str
    color_token: str
    target_band: dict[str, float] | None = None
    reference_band: dict[str, float] | None = None
    thresholds: dict[str, Any] | None = None
    deprecated: bool = False
    canonical_key: str | None = None
    aliases: tuple[str, ...] = field(default_factory=tuple)
    value_type: str = "NUMBER"
    display_rule: str = "plain"
    freshness_threshold_sec: int = 900
    source_hint: str = "DEVICE"
    is_system: bool = False
    enabled: bool = True
    sort_order: int = 0

    @property
    def group_label(self) -> str:
        """分组中文名。"""
        return GROUP_LABELS.get(self.group, self.group)

    def to_dict(self) -> dict[str, Any]:
        """序列化为 API 字典（snake_case，Pydantic 别名转 camelCase）。"""
        return {
            "key": self.key,
            "label": self.label,
            "unit": self.unit,
            "group": self.group,
            "group_label": self.group_label,
            "color_token": self.color_token,
            "target_band": self.target_band,
            "reference_band": self.reference_band,
            "thresholds": self.thresholds,
            "deprecated": self.deprecated,
            "canonical_key": self.canonical_key,
            "aliases": list(self.aliases),
            "value_type": self.value_type,
            "display_rule": self.display_rule,
            "freshness_threshold_sec": self.freshness_threshold_sec,
            "source_hint": self.source_hint,
            "is_system": self.is_system,
            "enabled": self.enabled,
            "sort_order": self.sort_order,
        }


# 代码种子：首次启动时写入 metric_definitions；运行时以数据库为准。
DEFAULT_METRICS: tuple[MetricDefinition, ...] = (
    MetricDefinition("WATER_TEMP", "鱼缸水温", "°C", "TANK", "--temp",
                     target_band={"min": 23.0, "max": 24.0},
                     reference_band={"min": 22.0, "max": 26.0},
                     thresholds={"min": 20.0, "max": 30.0}, value_type="NUMBER",
                     freshness_threshold_sec=900, source_hint="MANUAL", is_system=True),
    MetricDefinition("PH", "酸碱度 pH", "", "TANK", "--ph",
                     reference_band={"min": 6.0, "max": 6.8}, value_type="NUMBER",
                     freshness_threshold_sec=900, source_hint="MANUAL", is_system=True),
    MetricDefinition("TDS", "总溶解固体", "ppm", "TANK", "--tds",
                     reference_band={"min": 20.0, "max": 60.0}, value_type="NUMBER",
                     freshness_threshold_sec=900, source_hint="MANUAL", is_system=True),
    MetricDefinition("NH3", "氨氮", "mg/L", "TANK", "--warn",
                     reference_band={"min": 0.0, "max": 0.02},
                     thresholds={"max": 0.02, "level": "WARN"}, value_type="NUMBER",
                     freshness_threshold_sec=900, source_hint="MANUAL", is_system=True),
    MetricDefinition("NO2", "亚硝酸盐", "mg/L", "TANK", "--warn",
                     reference_band={"min": 0.0, "max": 0.1},
                     thresholds={"max": 0.1, "level": "WARN"}, value_type="NUMBER",
                     freshness_threshold_sec=900, source_hint="MANUAL", is_system=True),
    MetricDefinition("INDOOR_TEMP", "室内温度", "°C", "INDOOR", "--temp",
                     reference_band={"min": 18.0, "max": 28.0}, aliases=("AIR_TEMP",),
                     is_system=True),
    MetricDefinition("INDOOR_HUMIDITY", "室内湿度", "%", "INDOOR", "--ph",
                     reference_band={"min": 40.0, "max": 70.0}, aliases=("HUMIDITY",),
                     is_system=True),
    MetricDefinition("OUTDOOR_TEMP", "室外温度", "°C", "OUTDOOR", "--temp",
                     reference_band={"min": -10.0, "max": 40.0}, is_system=True),
    MetricDefinition("OUTDOOR_HUMIDITY", "室外湿度", "%", "OUTDOOR", "--ph",
                     reference_band={"min": 30.0, "max": 95.0}, is_system=True),
    MetricDefinition("POWER_W", "设备功率", "W", "DEVICE", "--accent",
                     value_type="NUMBER", is_system=True),
    MetricDefinition("ENERGY_KWH", "耗电量", "kWh", "DEVICE", "--accent",
                     value_type="NUMBER", is_system=True),
    MetricDefinition("FILTER_LIFE_PERCENT", "滤芯寿命", "%", "CONSUMABLE", "--warn",
                     reference_band={"min": 20.0, "max": 100.0},
                     thresholds={"min": 20.0}, value_type="PERCENT",
                     display_rule="progress", freshness_threshold_sec=86400,
                     source_hint="MAINTENANCE_DERIVED", is_system=True),
    MetricDefinition("FILTER_REMAINING_HOURS", "滤芯剩余时间", "h", "CONSUMABLE", "--warn",
                     thresholds={"min": 24.0}, value_type="NUMBER",
                     display_rule="countdown", freshness_threshold_sec=86400,
                     source_hint="MAINTENANCE_DERIVED", is_system=True),
    MetricDefinition("AIR_TEMP", "环境温度（旧）", "°C", "INDOOR", "--temp",
                     deprecated=True, canonical_key="INDOOR_TEMP", is_system=True),
    MetricDefinition("HUMIDITY", "湿度（旧）", "%", "INDOOR", "--ph",
                     deprecated=True, canonical_key="INDOOR_HUMIDITY", is_system=True),
)

DEFAULT_GROUPS: tuple[dict[str, Any], ...] = (
    {"key": "TANK", "label": "鱼缸内", "sort_order": 0},
    {"key": "INDOOR", "label": "室内", "sort_order": 1},
    {"key": "OUTDOOR", "label": "室外", "sort_order": 2},
    {"key": "DEVICE", "label": "设备", "sort_order": 3},
    {"key": "CONSUMABLE", "label": "耗材", "sort_order": 4},
)


def _json_load(value: str | None, default: Any) -> Any:
    """安全解析 JSON 字段。"""
    if not value:
        return default
    try:
        return json.loads(value)
    except (ValueError, TypeError):
        return default


def definition_from_row(row: Any) -> MetricDefinition:
    """ORM 行 / 字典转 MetricDefinition。"""
    get = row.get if isinstance(row, dict) else lambda key, default=None: getattr(row, key, default)
    return MetricDefinition(
        key=str(get("key", "")),
        label=str(get("label", "")),
        unit=str(get("unit", "") or ""),
        group=str(get("group_key", "TANK") or "TANK"),
        color_token=str(get("color_token", "--text") or "--text"),
        target_band=_json_load(get("target_band_json"), None),
        reference_band=_json_load(get("reference_band_json"), None),
        thresholds=_json_load(get("thresholds_json"), None),
        deprecated=bool(get("deprecated", False)),
        canonical_key=get("canonical_key"),
        aliases=tuple(_json_load(get("aliases_json"), []) or []),
        value_type=str(get("value_type", "NUMBER") or "NUMBER"),
        display_rule=str(get("display_rule", "plain") or "plain"),
        freshness_threshold_sec=int(get("freshness_threshold_sec", 900) or 900),
        source_hint=str(get("source_hint", "DEVICE") or "DEVICE"),
        is_system=bool(get("is_system", False)),
        enabled=bool(get("enabled", True)),
        sort_order=int(get("sort_order", 0) or 0),
    )


class MetricRegistry:
    """定义查询与别名归一；优先缓存，miss 时从库加载并缓存 TTL 秒。"""

    def __init__(self, ttl: float = 60.0) -> None:
        self.ttl = ttl
        self._cache: dict[int, tuple[float, dict[str, MetricDefinition]]] = {}
        self._groups_cache: dict[int, tuple[float, list[dict[str, Any]]]] = {}

    def _load(self, owner_id: int) -> dict[str, MetricDefinition]:
        """从数据库加载定义；失败时回退代码种子。"""
        now = time.monotonic()
        cached = self._cache.get(owner_id)
        if cached and now - cached[0] < self.ttl:
            return cached[1]
        definitions: dict[str, MetricDefinition] = {}
        try:
            from app.db.base import SessionLocal
            from app.repositories.metric_definition_repo import MetricDefinitionRepo

            db = SessionLocal()
            try:
                for row in MetricDefinitionRepo(db, owner_id=owner_id).ordered():
                    if row.enabled:
                        definition = definition_from_row(row)
                        definitions[definition.key] = definition
            finally:
                db.close()
        except Exception:  # noqa: BLE001 - 表不存在时回退种子
            pass
        if not definitions:
            definitions = {item.key: item for item in DEFAULT_METRICS}
        self._cache[owner_id] = (now, definitions)
        return definitions

    def definitions(self, owner_id: int | None = None) -> dict[str, MetricDefinition]:
        """获取账户的定义字典。"""
        return self._load(_oid(owner_id))

    def get(self, key: str, owner_id: int | None = None) -> MetricDefinition | None:
        """查询定义。"""
        return self._load(owner_id).get(str(key).upper())

    def is_known(self, key: str, owner_id: int | None = None) -> bool:
        """key 是否合法。"""
        return self.get(key, _oid(owner_id)) is not None

    validate = is_known

    def require(self, key: str, owner_id: int | None = None) -> MetricDefinition:
        """查询定义，不存在抛 ValueError。"""
        definition = self.get(key, _oid(owner_id))
        if definition is None:
            raise ValueError(f"未知的语义指标：{key}")
        return definition

    def canonical(self, key: str, owner_id: int | None = None) -> str:
        """旧别名归一为规范 key。"""
        definition = self.get(key, _oid(owner_id))
        if definition is None:
            return str(key).upper()
        return definition.canonical_key or definition.key

    def expand(self, key: str, owner_id: int | None = None) -> list[str]:
        """展开查询 key：规范 key + 旧别名。"""
        canonical = self.canonical(key, _oid(owner_id))
        definition = self.get(canonical, _oid(owner_id))
        if definition is None:
            return [canonical]
        result = [canonical, *definition.aliases]
        # 反向纳入指向该 key 的废弃别名（如 AIR_TEMP -> INDOOR_TEMP 已在前向定义）
        for other in self._load(_oid(owner_id)).values():
            if other.deprecated and other.canonical_key == canonical and other.key not in result:
                result.append(other.key)
        return result

    def groups(self, owner_id: int | None = None) -> list[dict[str, Any]]:
        """获取分组列表（DB 优先）。"""
        owner_id = _oid(owner_id)
        now = time.monotonic()
        cached = self._groups_cache.get(owner_id)
        if cached and now - cached[0] < self.ttl:
            return cached[1]
        groups: list[dict[str, Any]] = []
        try:
            from app.db.base import SessionLocal
            from app.repositories.metric_definition_repo import MetricGroupRepo

            db = SessionLocal()
            try:
                groups = [
                    {"key": row.key, "label": row.label, "sort_order": row.sort_order}
                    for row in MetricGroupRepo(db, owner_id=owner_id).ordered(enabled_only=True)
                ]
            finally:
                db.close()
        except Exception:  # noqa: BLE001
            groups = []
        if not groups:
            groups = [dict(item) for item in DEFAULT_GROUPS]
        self._groups_cache[owner_id] = (now, groups)
        return groups

    def group_label(self, group_key: str) -> str:
        """分组中文名。"""
        for group in self.groups():
            if group["key"] == group_key:
                return str(group["label"])
        return GROUP_LABELS.get(group_key, group_key)

    def dictionary(self, owner_id: int | None = None) -> dict[str, Any]:
        """生成 GET /api/metrics/dictionary 的 data。"""
        definitions = self._load(_oid(owner_id))
        groups: list[dict[str, Any]] = []
        for group in self.groups(_oid(owner_id)):
            items = [
                item.to_dict()
                for item in sorted(definitions.values(), key=lambda d: (d.sort_order, d.key))
                if item.group == group["key"]
            ]
            if items:
                groups.append({"key": group["key"], "label": group["label"], "metrics": items})
        aliases: dict[str, str] = {}
        for item in definitions.values():
            if item.deprecated and item.canonical_key:
                aliases[item.key] = item.canonical_key
        version = iso_utc()
        return {"version": version, "groups": groups, "aliases": aliases}

    def active_keys(self, owner_id: int | None = None) -> list[str]:
        """未废弃且启用的规范 key。"""
        return [
            item.key
            for item in sorted(self._load(_oid(owner_id)).values(), key=lambda d: (d.sort_order, d.key))
            if not item.deprecated and item.enabled
        ]

    def invalidate(self, owner_id: int | None = None) -> None:
        """定义/分组 CRUD 后清空缓存。"""
        if owner_id is None:
            self._cache.clear()
            self._groups_cache.clear()
        else:
            self._cache.pop(owner_id, None)
            self._groups_cache.pop(owner_id, None)


def _oid(owner_id: int | None) -> int:
    """解析账户 id：显式优先，否则取当前请求上下文（默认 bootstrap=1）。"""
    return int(owner_id) if owner_id is not None else int(current_owner_id.get())

REGISTRY = MetricRegistry()


def dictionary(owner_id: int | None = None) -> dict[str, Any]:
    """获取字典响应体。"""
    return REGISTRY.dictionary(_oid(owner_id))


def expand_metric(key: str, owner_id: int | None = None) -> list[str]:
    """readings 查询用别名展开。"""
    return REGISTRY.expand(key, _oid(owner_id))


def is_known_metric(key: str, owner_id: int | None = None) -> bool:
    """API 参数校验。"""
    return REGISTRY.is_known(key, _oid(owner_id))


__all__ = [
    "METRIC_DICT_VERSION",
    "DEFAULT_METRICS",
    "DEFAULT_GROUPS",
    "REGISTRY",
    "MetricDefinition",
    "MetricRegistry",
    "definition_from_row",
    "dictionary",
    "expand_metric",
    "is_known_metric",
]
