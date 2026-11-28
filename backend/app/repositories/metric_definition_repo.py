"""指标定义与分组仓储：配置驱动的字典数据访问。"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.metric_definition import MetricDefinition
from app.models.metric_group import MetricGroup
from app.repositories.base import BaseRepository
from app.utils.timeutil import iso_utc


class MetricGroupRepo(BaseRepository[MetricGroup]):
    """指标分组仓储。"""

    model = MetricGroup

    def ordered(self, enabled_only: bool = False) -> list[MetricGroup]:
        """按 sort_order 查询分组。"""
        stmt = select(MetricGroup).where(MetricGroup.owner_id == self.owner_id)
        if enabled_only:
            stmt = stmt.where(MetricGroup.enabled.is_(True))
        stmt = stmt.order_by(MetricGroup.sort_order, MetricGroup.id)
        return list(self.db.scalars(stmt).all())

    def find(self, key: str) -> MetricGroup | None:
        """按 key 查询。"""
        return self.db.scalar(
            select(MetricGroup).where(
                MetricGroup.owner_id == self.owner_id, MetricGroup.key == key.upper()
            )
        )


class MetricDefinitionRepo(BaseRepository[MetricDefinition]):
    """指标定义仓储。"""

    model = MetricDefinition

    def ordered(self, group_key: str | None = None, enabled_only: bool = False) -> list[MetricDefinition]:
        """按分组与顺序查询定义。"""
        stmt = select(MetricDefinition).where(MetricDefinition.owner_id == self.owner_id)
        if group_key:
            stmt = stmt.where(MetricDefinition.group_key == group_key)
        if enabled_only:
            stmt = stmt.where(MetricDefinition.enabled.is_(True))
        stmt = stmt.order_by(MetricDefinition.sort_order, MetricDefinition.id)
        return list(self.db.scalars(stmt).all())

    def find(self, key: str) -> MetricDefinition | None:
        """按 key 查询。"""
        return self.db.scalar(
            select(MetricDefinition).where(
                MetricDefinition.owner_id == self.owner_id, MetricDefinition.key == key.upper()
            )
        )

    def in_group_count(self, group_key: str) -> int:
        """统计分组内指标数量。"""
        return len(self.ordered(group_key))

    def seed_if_missing(self, definitions: list[dict]) -> int:
        """仅插入缺失的系统定义，不覆盖用户改动。"""
        inserted = 0
        for item in definitions:
            key = item.get("key", "")
            if not key or self.find(key) is not None:
                continue
            payload = dict(item)
            payload.setdefault("owner_id", self.owner_id)
            payload.setdefault("is_system", True)
            payload.setdefault("created_at", iso_utc())
            payload.setdefault("updated_at", iso_utc())
            self.db.add(MetricDefinition(**payload))
            inserted += 1
        if inserted:
            self.db.commit()
        return inserted

    def seed_groups_if_missing(self, groups: list[dict]) -> int:
        """仅插入缺失的系统分组。"""
        inserted = 0
        for item in groups:
            key = item.get("key", "")
            if not key or MetricGroupRepo(self.db, self.owner_id).find(key) is not None:
                continue
            payload = dict(item)
            payload.setdefault("owner_id", self.owner_id)
            payload.setdefault("is_system", True)
            payload.setdefault("created_at", iso_utc())
            payload.setdefault("updated_at", iso_utc())
            self.db.add(MetricGroup(**payload))
            inserted += 1
        if inserted:
            self.db.commit()
        return inserted


def make_definition_repo(db: Session, owner_id: int | None = None) -> MetricDefinitionRepo:
    """工厂函数（便于在 registry 中使用）。"""
    return MetricDefinitionRepo(db, owner_id=owner_id)
