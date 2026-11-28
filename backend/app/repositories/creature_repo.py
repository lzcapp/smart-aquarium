"""生物档案查询与统计。"""

from __future__ import annotations

from typing import Any

from app.models.creature import Creature
from app.repositories.base import BaseRepository


class CreatureRepo(BaseRepository[Creature]):
    """生物档案仓储。"""

    model = Creature

    def list_creatures(
        self, category: str | None = None, status: str | None = None
    ) -> list[Creature]:
        """按分类与状态过滤，按入缸日期倒序返回。"""
        stmt = self._filtered(category, status).order_by(Creature.added_on.desc(), Creature.id.desc())
        return list(self.db.scalars(stmt).all())

    def stats(self, category: str | None = None, status: str | None = None) -> dict[str, int]:
        """统计品种数、总尾数与活跃数。"""
        items = list(self.db.scalars(self._filtered(category, status)).all())
        return {
            "speciesCount": len(items),
            "totalCount": sum(int(item.count or 0) for item in items),
            "activeCount": sum(int(item.count or 0) for item in items if item.status == "ACTIVE"),
        }

    def _filtered(self, category: str | None, status: str | None):  # type: ignore[no-untyped-def]
        from sqlalchemy import select

        stmt = select(Creature).where(Creature.owner_id == self.owner_id)
        if category:
            stmt = stmt.where(Creature.category == category)
        if status:
            stmt = stmt.where(Creature.status == status)
        return stmt

    def seed_if_empty(self, items: list[dict[str, Any]]) -> bool:
        """仅在表为空时写入预置数据，返回是否执行了写入。"""
        if self.count() > 0:
            return False
        for item in items:
            self.create(item)
        return True
