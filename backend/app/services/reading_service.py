"""指标记录服务：语义绑定读取、趋势、最新值、手动录入、寿命推导与数据新鲜度。"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from sqlalchemy.orm import Session

from app.config import get_settings
from app.datasources.base import Reading
from app.datasources.manager import DataSourceManager, get_manager
from app.middleware.auth import current_owner_id
from app.middleware.errors import ConflictError, NotFoundError
from app.metrics.registry import REGISTRY
from app.models.enums import DataQuality, METRIC_UNITS, MetricType, SourceKind
from app.repositories.reading_repo import ReadingRepo
from app.schemas.metric import MetricDefinitionDTO, MetricGroupDTO
from app.schemas.reading import ReadingCreate
from app.services.derivation_service import derive_consumable_metrics
from app.utils.timeutil import UTC, iso_utc, parse_iso

DEFAULT_CHART_KEYS: tuple[str, ...] = (
    "WATER_TEMP",
    "PH",
    "TDS",
    "INDOOR_TEMP",
    "INDOOR_HUMIDITY",
)

LIFETIME_KEYS: tuple[str, ...] = ("FILTER_LIFE_PERCENT", "FILTER_REMAINING_HOURS")


def _freshness(item: Reading, owner_id: int, now: datetime) -> tuple[int, bool]:
    """后端计算 ageSeconds/stale；ts 为 ISO8601 UTC。"""
    definition = REGISTRY.get(
        item.metric.value if isinstance(item.metric, MetricType) else str(item.metric), owner_id
    )
    threshold = definition.freshness_threshold_sec if definition else 900
    try:
        ts = item.ts if item.ts.tzinfo else item.ts.replace(tzinfo=UTC)
        age = max(0, int((now - ts).total_seconds()))
    except Exception:  # noqa: BLE001
        age = 0
    return age, age > threshold


def reading_to_dict(
    item: Reading | Any,
    item_id: int | None = None,
    owner_id: int = 1,
    now: datetime | None = None,
) -> dict[str, Any]:
    """数据源 Reading 或 ORM Reading 转 API 字典（含新鲜度）。"""
    now = now or datetime.now(UTC)
    if isinstance(item, Reading):
        data = item.to_dict()
    else:
        data = {
            "id": item.id,
            "metric": str(item.metric),
            "value": float(item.value),
            "unit": item.unit,
            "source": str(item.source),
            "quality": str(item.quality),
            "ts": item.ts if isinstance(item.ts, str) else iso_utc(item.ts),
            "sourceDeviceId": item.source_device_id or None,
            "note": item.note,
            "propertyKey": getattr(item, "property_key", None),
            "bindingId": getattr(item, "binding_id", None),
        }
    # 新鲜度：只对数据源 Reading 计算（ts 为 datetime）；ORM 记录 ts 为字符串，简单处理
    if isinstance(item, Reading):
        age, stale = _freshness(item, owner_id, now)
        data["ageSeconds"] = age
        data["stale"] = stale
    else:
        data.setdefault("ageSeconds", 0)
        data.setdefault("stale", False)
    return data


class ReadingService:
    """指标记录服务。"""

    def __init__(
        self,
        db: Session,
        manager: DataSourceManager | None = None,
        owner_id: int | None = None,
    ) -> None:
        self.owner_id = int(owner_id) if owner_id is not None else int(current_owner_id.get())
        self.repo = ReadingRepo(db, owner_id=self.owner_id)
        self.manager = manager or get_manager(self.owner_id)

    def _target_band(self) -> dict[str, Any]:
        """目标水温带（环境变量为准）。"""
        settings = get_settings()
        return {
            "min": float(settings.target_temp_min),
            "max": float(settings.target_temp_max),
            "unit": "°C",
        }

    def trend(
        self,
        metric: str | None = None,
        days: int = 7,
        from_ts: str | None = None,
        to_ts: str | None = None,
        source: str | None = None,
    ) -> dict[str, Any]:
        """查询趋势：多来源、多语义、quality 原样透传。"""
        now = datetime.now(UTC)
        until = parse_iso(to_ts) if to_ts else now
        since = parse_iso(from_ts) if from_ts else until - timedelta(days=max(1, days))
        raw_keys = [metric] if metric else list(DEFAULT_CHART_KEYS)
        keys: list[str] = []
        for raw in raw_keys:
            for expanded in REGISTRY.expand(raw, self.owner_id):
                if expanded not in keys:
                    keys.append(expanded)

        items: list[Reading] = []
        for key in keys:
            if key in LIFETIME_KEYS:
                derived = derive_consumable_metrics(self.owner_id, key, self.repo, now)
                items.extend(derived)
            else:
                items.extend(self.manager.read_semantic_metric(key, since, until))

        if source:
            items = [item for item in items if item.source.value == source.upper()]
        items.sort(key=lambda item: item.ts)

        definitions: list[dict[str, Any]] = []
        seen_keys: set[str] = set()
        for key in keys:
            definition = REGISTRY.get(key, self.owner_id)
            if definition and definition.key not in seen_keys:
                seen_keys.add(definition.key)
                definitions.append(
                    MetricDefinitionDTO.model_validate(definition.to_dict()).model_dump(
                        by_alias=True, exclude_none=True
                    )
                )

        return {
            "items": [reading_to_dict(item, owner_id=self.owner_id, now=now) for item in items],
            "targetBand": self._target_band(),
            "range": {"from": iso_utc(since), "to": iso_utc(until)},
            "definitions": definitions,
            "groups": [
                MetricGroupDTO.model_validate(group).model_dump(by_alias=True)
                for group in REGISTRY.dictionary(self.owner_id)["groups"]
            ],
        }

    def latest(self, metrics: list[str] | None = None) -> dict[str, Any]:
        """取若干语义指标最新值，并保留 waterTemp/ph/tds 旧字段。"""
        target = metrics or ["WATER_TEMP", "PH", "TDS"]
        now = datetime.now(UTC)
        since = now - timedelta(days=120)
        result: dict[str, Any] = {}
        for raw in target:
            canonical = REGISTRY.canonical(raw, self.owner_id)
            if canonical in LIFETIME_KEYS:
                items = derive_consumable_metrics(self.owner_id, canonical, self.repo, now)
            else:
                items = self.manager.read_semantic_metric(canonical, since, now)
            result[canonical] = (
                reading_to_dict(items[-1], owner_id=self.owner_id, now=now) if items else None
            )

        # 兼容字段：DashboardService 与旧前端仍按这三个 key 读取
        result["waterTemp"] = result.get("WATER_TEMP")
        result["ph"] = result.get("PH")
        result["tds"] = result.get("TDS")
        return {"metrics": result}

    def create_manual(self, payload: ReadingCreate) -> dict[str, Any]:
        """手动补录：来源强制 MANUAL，语义 key 归一，属性标记 MANUAL_VALUE。

        source_device_id 归一为空串 ''（而非 NULL），使唯一约束
        (owner_id, metric, ts, source, source_device_id) 在 SQLite 下真正生效；
        并对同 (metric, ts, source=MANUAL) 先查后写，重复提交幂等返回已存在记录。
        """
        canonical = REGISTRY.canonical(payload.metric.value, self.owner_id)
        ts = parse_iso(payload.ts) if payload.ts else datetime.now(UTC)
        ts_str = iso_utc(ts)
        existing = self.repo.find_manual_at(canonical, ts_str)
        if existing is not None:
            return reading_to_dict(existing, owner_id=self.owner_id)
        unit = payload.unit if payload.unit is not None else METRIC_UNITS.get(canonical, "")
        row = self.repo.create(
            {
                "metric": canonical,
                "value": payload.value,
                "unit": unit,
                "source": SourceKind.MANUAL.value,
                "source_device_id": "",
                "quality": DataQuality.MANUAL.value,
                "ts": ts_str,
                "note": payload.note,
                "property_key": "MANUAL_VALUE",
                "binding_id": None,
            }
        )
        return reading_to_dict(row, owner_id=self.owner_id)

    def delete(self, item_id: int) -> bool:
        """删除记录；非 MANUAL 来源返回冲突。"""
        row = self.repo.get(item_id)
        if row is None:
            raise NotFoundError("记录不存在")
        if row.source != SourceKind.MANUAL.value:
            raise ConflictError("仅可删除手动录入的记录")
        return self.repo.delete(item_id)


__all__ = ["ReadingService", "reading_to_dict", "DEFAULT_CHART_KEYS"]
