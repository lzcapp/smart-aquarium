"""配置驱动的指标定义与分组服务：CRUD + 系统定义保护 + 字典缓存失效。"""

from __future__ import annotations

import json
from typing import Any

from sqlalchemy.orm import Session

from app.middleware.auth import current_owner_id
from app.middleware.errors import BadRequestError, ConflictError, NotFoundError
from app.metrics.registry import DEFAULT_GROUPS, DEFAULT_METRICS, REGISTRY
from app.repositories.metric_definition_repo import MetricDefinitionRepo, MetricGroupRepo
from app.schemas.common import storage_dict

_ALLOWED_VALUE_TYPES = {"NUMBER", "PERCENT", "ENUM", "GAUGE"}
_ALLOWED_DISPLAY_RULES = {"plain", "progress", "countdown"}


def _row_to_dto(row: Any) -> dict[str, Any]:
    """ORM 行转 DTO 字典（camelCase）。"""
    load = lambda value, default: json.loads(value) if value else default  # noqa: E731
    return {
        "key": row.key,
        "label": row.label,
        "unit": row.unit,
        "group": row.group_key,
        "groupLabel": REGISTRY.group_label(row.group_key),
        "colorToken": row.color_token,
        "targetBand": load(row.target_band_json, None),
        "referenceBand": load(row.reference_band_json, None),
        "thresholds": load(row.thresholds_json, None),
        "deprecated": bool(row.deprecated),
        "canonicalKey": row.canonical_key,
        "aliases": load(row.aliases_json, []),
        "valueType": row.value_type,
        "displayRule": row.display_rule,
        "freshnessThresholdSec": row.freshness_threshold_sec,
        "sourceHint": row.source_hint,
        "isSystem": bool(row.is_system),
        "enabled": bool(row.enabled),
        "sortOrder": row.sort_order,
    }


class MetricDefinitionService:
    """指标定义/分组服务。"""

    def __init__(self, db: Session, owner_id: int | None = None) -> None:
        self.db = db
        self.owner_id = int(owner_id) if owner_id is not None else int(current_owner_id.get())
        self.repo = MetricDefinitionRepo(db, owner_id=self.owner_id)
        self.group_repo = MetricGroupRepo(db, owner_id=self.owner_id)

    def list(self) -> dict[str, Any]:
        """定义 + 分组列表。"""
        groups = [
            {"key": row.key, "label": row.label, "sortOrder": row.sort_order, "enabled": bool(row.enabled), "isSystem": bool(row.is_system)}
            for row in self.group_repo.ordered()
        ]
        return {"items": [_row_to_dto(row) for row in self.repo.ordered()], "groups": groups}

    def create(self, payload: Any) -> dict[str, Any]:
        """新增自定义指标 key。"""
        data = payload if isinstance(payload, dict) else payload.model_dump(by_alias=False, exclude_unset=True)
        key = str(data.get("key", "")).strip().upper()
        if not key or self.repo.find(key):
            raise ConflictError("指标 key 已存在")
        group_key = str(data.get("group_key") or data.get("group") or "TANK").upper()
        if self.group_repo.find(group_key) is None:
            raise BadRequestError("无效的分组")
        value_type = str(data.get("value_type", "NUMBER")).upper()
        if value_type not in _ALLOWED_VALUE_TYPES:
            raise BadRequestError("无效的 valueType")
        display_rule = str(data.get("display_rule", "plain"))
        if display_rule not in _ALLOWED_DISPLAY_RULES:
            raise BadRequestError("无效的 displayRule")
        row = self.repo.create(
            {
                "key": key,
                "label": str(data.get("label") or key),
                "unit": str(data.get("unit") or ""),
                "group_key": group_key,
                "value_type": value_type,
                "display_rule": display_rule,
                "color_token": str(data.get("color_token") or "--text"),
                "target_band_json": self._json_field(data.get("target_band")),
                "reference_band_json": self._json_field(data.get("reference_band")),
                "thresholds_json": self._json_field(data.get("thresholds")),
                "freshness_threshold_sec": int(data.get("freshness_threshold_sec") or 900),
                "source_hint": str(data.get("source_hint") or "DEVICE"),
                "aliases_json": json.dumps(data.get("aliases") or [], ensure_ascii=False),
                "is_system": False,
                "enabled": bool(data.get("enabled", True)),
                "sort_order": int(data.get("sort_order") or 0),
            }
        )
        REGISTRY.invalidate(self.owner_id)
        return _row_to_dto(row)

    @staticmethod
    def _json_field(value: Any) -> str | None:
        """把 band/阈值字段序列化为 JSON 字符串。"""
        if value is None:
            return None
        return json.dumps(value, ensure_ascii=False)

    def update(self, key: str, payload: Any) -> dict[str, Any]:
        """编辑定义；系统定义仅允许改显示名/单位/阈值/新鲜度/启用。"""
        row = self.repo.find(key.upper())
        if row is None:
            raise NotFoundError("指标定义不存在")
        data = payload if isinstance(payload, dict) else payload.model_dump(by_alias=False, exclude_unset=True)
        mapping = {
            "label": "label",
            "unit": "unit",
            "color_token": "color_token",
            "freshness_threshold_sec": "freshness_threshold_sec",
            "enabled": "enabled",
            "sort_order": "sort_order",
        }
        allowed = dict(mapping)
        if not row.is_system:
            allowed.update({"value_type": "value_type", "display_rule": "display_rule", "source_hint": "source_hint"})
        for source, target in allowed.items():
            if source in data:
                setattr(row, target, data[source])
        for band_key, column in (
            ("target_band", "target_band_json"),
            ("reference_band", "reference_band_json"),
            ("thresholds", "thresholds_json"),
        ):
            if band_key in data:
                setattr(row, column, self._json_field(data[band_key]))
        self.db.commit()
        self.db.refresh(row)
        REGISTRY.invalidate(self.owner_id)
        return _row_to_dto(row)

    def delete(self, key: str) -> bool:
        """删除定义；系统定义返回 3001。"""
        row = self.repo.find(key.upper())
        if row is None:
            raise NotFoundError("指标定义不存在")
        if row.is_system:
            raise ConflictError("系统定义不可删除")
        self.db.delete(row)
        self.db.commit()
        REGISTRY.invalidate(self.owner_id)
        return True

    def create_group(self, payload: Any) -> dict[str, Any]:
        """新增分组。"""
        data = payload if isinstance(payload, dict) else payload.model_dump(by_alias=False, exclude_unset=True)
        key = str(data.get("key", "")).strip().upper()
        if not key or self.group_repo.find(key):
            raise ConflictError("分组 key 已存在")
        row = self.group_repo.create(
            {
                "key": key,
                "label": str(data.get("label") or key),
                "sort_order": int(data.get("sort_order") or 0),
                "enabled": True,
                "is_system": False,
            }
        )
        REGISTRY.invalidate(self.owner_id)
        return {"key": row.key, "label": row.label, "sortOrder": row.sort_order, "enabled": bool(row.enabled), "isSystem": bool(row.is_system)}

    def delete_group(self, key: str) -> bool:
        """删除分组；系统分组或组内仍有指标返回 3001。"""
        row = self.group_repo.find(key.upper())
        if row is None:
            raise NotFoundError("分组不存在")
        if row.is_system or self.repo.in_group_count(row.key) > 0:
            raise ConflictError("系统分组或组内仍有指标，不可删除")
        self.db.delete(row)
        self.db.commit()
        REGISTRY.invalidate(self.owner_id)
        return True

    def seed(self) -> None:
        """幂等种子系统与定义/分组。"""
        groups = [
            {"key": item["key"], "label": item["label"], "sort_order": item["sort_order"], "is_system": True}
            for item in DEFAULT_GROUPS
        ]
        self.repo.seed_groups_if_missing(groups)
        definitions = [
            {
                "key": item.key,
                "label": item.label,
                "unit": item.unit,
                "group_key": item.group,
                "value_type": item.value_type,
                "display_rule": item.display_rule,
                "color_token": item.color_token,
                "target_band_json": self._json_field(item.target_band),
                "reference_band_json": self._json_field(item.reference_band),
                "thresholds_json": self._json_field(item.thresholds),
                "freshness_threshold_sec": item.freshness_threshold_sec,
                "source_hint": item.source_hint,
                "aliases_json": json.dumps(list(item.aliases), ensure_ascii=False),
                "deprecated": item.deprecated,
                "canonical_key": item.canonical_key,
                "is_system": True,
                "sort_order": index,
            }
            for index, item in enumerate(DEFAULT_METRICS)
        ]
        self.repo.seed_if_missing(definitions)
        REGISTRY.invalidate(self.owner_id)


__all__ = ["MetricDefinitionService", "MetricDefinitionService"]
