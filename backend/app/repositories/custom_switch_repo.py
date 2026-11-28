"""自定义开关仓储：排序、重名查询与批量重排。"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.custom_switch import CustomSwitch
from app.repositories.base import BaseRepository
from app.utils.timeutil import iso_utc


class CustomSwitchRepo(BaseRepository[CustomSwitch]):
    """自定义开关仓储。"""

    model = CustomSwitch

    def ordered(self, enabled_only: bool = False) -> list[CustomSwitch]:
        """按 sort_order 升序查询；默认过滤仿真占位开关（无凭证不展示）。"""
        stmt = select(CustomSwitch).where(CustomSwitch.owner_id == self.owner_id)
        if enabled_only:
            stmt = stmt.where(CustomSwitch.enabled.is_(True))
        # v1.2：SIMULATION 占位开关不展示（历史数据保留但不列出）
        stmt = stmt.where(CustomSwitch.source_kind != "SIMULATION")
        stmt = stmt.order_by(CustomSwitch.sort_order, CustomSwitch.id)
        return list(self.db.scalars(stmt).all())

    def find_by_name(self, name: str, exclude_id: int | None = None) -> CustomSwitch | None:
        """重名查询（账户内唯一）。"""
        rows = self.db.scalars(
            select(CustomSwitch).where(
                CustomSwitch.owner_id == self.owner_id, CustomSwitch.name == name.strip()
            )
        ).all()
        for row in rows:
            if row.id != exclude_id:
                return row
        return None

    def reorder(self, ids: list[int]) -> int:
        """单事务内按给定顺序重写 sort_order。"""
        rows = self.db.scalars(
            select(CustomSwitch).where(CustomSwitch.owner_id == self.owner_id)
        ).all()
        by_id = {int(row.id): row for row in rows}
        for order, item_id in enumerate(ids):
            row = by_id.get(int(item_id))
            if row is not None:
                row.sort_order = order
                row.updated_at = iso_utc()
        self.db.commit()
        return len(ids)


class SwitchCategoryRepo(BaseRepository):
    """设备分类目录仓储。"""

    model = None

    def __init__(self, db: Session, owner_id: int | None = None) -> None:
        from app.models.switch_category import SwitchCategory

        super().__init__(db, owner_id=owner_id)
        self.model = SwitchCategory

    def ordered(self, enabled_only: bool = False) -> list:
        """按 sort_order 查询分类。"""
        stmt = select(self.model).where(self.model.owner_id == self.owner_id)
        if enabled_only:
            stmt = stmt.where(self.model.enabled.is_(True))
        stmt = stmt.order_by(self.model.sort_order, self.model.id)
        return list(self.db.scalars(stmt).all())

    def find(self, key: str):
        """按 key 查询。"""
        return self.db.scalar(
            select(self.model).where(
                self.model.owner_id == self.owner_id, self.model.key == key.upper()
            )
        )

    def seed_if_missing(self, categories: list[dict]) -> int:
        """仅插入缺失的系统分类。"""
        inserted = 0
        for item in categories:
            key = item.get("key", "")
            if not key or self.find(key) is not None:
                continue
            payload = dict(item)
            payload.setdefault("owner_id", self.owner_id)
            payload.setdefault("is_system", True)
            payload.setdefault("created_at", iso_utc())
            payload.setdefault("updated_at", iso_utc())
            self.db.add(self.model(**payload))
            inserted += 1
        if inserted:
            self.db.commit()
        return inserted
