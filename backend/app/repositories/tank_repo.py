"""鱼缸仓储。"""

from __future__ import annotations

from sqlalchemy import select

from app.models.tank import Tank
from app.repositories.base import BaseRepository


class TankRepo(BaseRepository[Tank]):
    """鱼缸仓储。"""

    model = Tank

    def ordered(self) -> list[Tank]:
        """默认缸优先，其余按建缸日/ id 排序。"""
        stmt = (
            select(Tank)
            .where(Tank.owner_id == self.owner_id)
            .order_by(Tank.is_default.desc(), Tank.id.asc())
        )
        return list(self.db.scalars(stmt).all())

    def get_default(self) -> Tank | None:
        """取默认缸（每 owner 唯一）。"""
        return self.db.scalar(
            select(Tank)
            .where(Tank.owner_id == self.owner_id, Tank.is_default.is_(True))
            .order_by(Tank.id.asc())
        )

    def find_by_name(self, name: str, exclude_id: int | None = None) -> Tank | None:
        """按名称查重（账户内唯一）。"""
        rows = self.db.scalars(
            select(Tank).where(Tank.owner_id == self.owner_id, Tank.name == name.strip())
        ).all()
        for row in rows:
            if row.id != exclude_id:
                return row
        return None

    def clear_default(self, except_id: int | None = None) -> None:
        """把该账户其他缸的 is_default 置 False。"""
        for row in self.db.scalars(select(Tank).where(Tank.owner_id == self.owner_id)).all():
            if row.id != except_id and row.is_default:
                row.is_default = False
        self.db.commit()


__all__ = ["TankRepo"]
