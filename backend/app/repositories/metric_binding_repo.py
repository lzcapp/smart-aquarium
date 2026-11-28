"""指标绑定仓储：候选排序、首选互斥与显式查重。"""

from __future__ import annotations

from typing import Any

from sqlalchemy import select

from app.models.metric_binding import MetricBinding
from app.repositories.base import BaseRepository
from app.utils.timeutil import iso_utc


class MetricBindingRepo(BaseRepository[MetricBinding]):
    """指标绑定仓储。"""

    model = MetricBinding

    def list_bindings(self, semantic_key: str | None = None) -> list[MetricBinding]:
        """按语义 key / 首选 / 优先级排序查询。"""
        stmt = select(MetricBinding).where(MetricBinding.owner_id == self.owner_id)
        if semantic_key:
            stmt = stmt.where(MetricBinding.semantic_key == semantic_key.upper())
        stmt = stmt.order_by(
            MetricBinding.semantic_key.asc(),
            MetricBinding.is_primary.desc(),
            MetricBinding.priority.asc(),
            MetricBinding.id.asc(),
        )
        return list(self.db.scalars(stmt).all())

    def candidates(self, semantic_key: str) -> list[MetricBinding]:
        """按优先级返回启用的候选绑定。"""
        stmt = (
            select(MetricBinding)
            .where(
                MetricBinding.owner_id == self.owner_id,
                MetricBinding.semantic_key == semantic_key,
                MetricBinding.enabled.is_(True),
            )
            .order_by(
                MetricBinding.is_primary.desc(),
                MetricBinding.priority.asc(),
                MetricBinding.id.asc(),
            )
        )
        return list(self.db.scalars(stmt).all())

    def find_duplicate(
        self,
        semantic_key: str,
        source_kind: str,
        source_device_id: str | None,
        property_key: str,
        exclude_id: int | None = None,
    ) -> MetricBinding | None:
        """显式查重（SQLite 唯一索引对 NULL 不生效）。"""
        rows = self.db.scalars(
            select(MetricBinding).where(
                MetricBinding.owner_id == self.owner_id,
                MetricBinding.semantic_key == semantic_key,
                MetricBinding.source_kind == source_kind,
                MetricBinding.property_key == property_key,
            )
        ).all()
        for row in rows:
            if (row.source_device_id or "") == (source_device_id or "") and row.id != exclude_id:
                return row
        return None

    def set_primary(self, binding_id: int) -> MetricBinding | None:
        """同语义指标内互斥设置首选（单事务）。"""
        target = self.get(binding_id)
        if target is None:
            return None
        for row in self.list_bindings(target.semantic_key):
            if row.id == binding_id:
                row.is_primary = True
            elif row.is_primary:
                row.is_primary = False
            row.updated_at = iso_utc()
        target.is_primary = True
        self.db.commit()
        self.db.refresh(target)
        return target

    def reset_defaults(self, defaults: list[dict[str, Any]]) -> int:
        """清空并重建默认绑定，返回条数。"""
        self.db.query(MetricBinding).filter(MetricBinding.owner_id == self.owner_id).delete()
        for item in defaults:
            payload = dict(item)
            payload.setdefault("owner_id", self.owner_id)
            payload.setdefault("created_at", iso_utc())
            payload.setdefault("updated_at", iso_utc())
            self.db.add(MetricBinding(**payload))
        self.db.commit()
        return len(defaults)

    def property_usage(self, property_key: str) -> list[str]:
        """查询某属性被绑定到哪些语义指标（UI 冲突提示）。"""
        rows = self.db.scalars(
            select(MetricBinding).where(
                MetricBinding.owner_id == self.owner_id,
                MetricBinding.property_key == property_key,
            )
        ).all()
        return sorted({row.semantic_key for row in rows})
