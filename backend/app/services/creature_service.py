"""生物档案业务逻辑。"""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.middleware.auth import current_owner_id

from app.models.creature import Creature
from app.repositories.creature_repo import CreatureRepo
from app.schemas.common import storage_dict
from app.schemas.creature import CreatureCreate, CreatureUpdate


def creature_to_dict(item: Creature) -> dict[str, Any]:
    """ORM 转 API 字典（camelCase）。"""
    return {
        "id": item.id,
        "name": item.name,
        "category": item.category,
        "count": item.count,
        "addedOn": item.added_on,
        "status": item.status,
        "note": item.note,
        "unitPrice": float(item.unit_price) if item.unit_price is not None else None,
        "createdAt": item.created_at,
        "updatedAt": item.updated_at,
    }


class CreatureService:
    """生物档案服务。"""

    def __init__(self, db: Session, owner_id: int | None = None) -> None:
        self.owner_id = int(owner_id) if owner_id is not None else int(current_owner_id.get())
        self.repo = CreatureRepo(db, owner_id=self.owner_id)

    def list(self, category: str | None = None, status: str | None = None) -> dict[str, Any]:
        """查询列表与统计。"""
        items = self.repo.list_creatures(category, status)
        return {
            "items": [creature_to_dict(item) for item in items],
            "stats": self.repo.stats(category, status),
        }

    def get(self, item_id: int) -> dict[str, Any] | None:
        """查询单条。"""
        item = self.repo.get(item_id)
        return creature_to_dict(item) if item else None

    def create(self, payload: CreatureCreate) -> dict[str, Any]:
        """新增档案。"""
        item = self.repo.create(storage_dict(payload))
        return creature_to_dict(item)

    def update(self, item_id: int, payload: CreatureUpdate) -> dict[str, Any] | None:
        """编辑档案。"""
        data = storage_dict(payload)
        if "unit_price" in data and data["unit_price"] is None:
            data.pop("unit_price")
        item = self.repo.update(item_id, data)
        return creature_to_dict(item) if item else None

    def delete(self, item_id: int) -> bool:
        """删除档案。"""
        return self.repo.delete(item_id)
