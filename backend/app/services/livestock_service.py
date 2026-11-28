"""生物事件应用服务：加鱼联动档案、减鱼校验、幂等与统计。"""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.livestock.events import count_delta
from app.middleware.auth import current_owner_id
from app.middleware.errors import BadRequestError, ConflictError, NotFoundError
from app.models.creature import Creature
from app.models.enums import CreatureStatus, LivestockEventType
from app.repositories.livestock_event_repo import LivestockEventRepo
from app.repositories.tank_repo import TankRepo
from app.schemas.common import storage_dict
from app.schemas.livestock_event import LivestockEventCreate, LivestockEventUpdate
from app.services.tank_service import TankService
from app.utils.timeutil import iso_utc, today_str


def event_to_dict(item: Any) -> dict[str, Any]:
    """ORM 转 API 字典（camelCase）。"""
    return {
        "id": item.id,
        "tankId": item.tank_id,
        "creatureId": item.creature_id,
        "eventType": item.event_type,
        "speciesName": item.species_name,
        "category": item.category,
        "count": item.count,
        "sizeCm": float(item.size_cm) if item.size_cm is not None else None,
        "unitPrice": float(item.unit_price) if item.unit_price is not None else None,
        "eventDate": item.event_date,
        "eventAt": item.event_at,
        "reason": item.reason,
        "note": item.note,
        "clientRequestId": item.client_request_id,
        "maintenanceLogId": item.maintenance_log_id,
        "createdAt": item.created_at,
    }


class LivestockService:
    """生物事件服务。"""

    def __init__(self, db: Session, owner_id: int | None = None) -> None:
        self.db = db
        self.owner_id = int(owner_id) if owner_id is not None else int(current_owner_id.get())
        self.repo = LivestockEventRepo(db, owner_id=self.owner_id)
        self.tank_repo = TankRepo(db, owner_id=self.owner_id)
        self.tank_service = TankService(db, owner_id=self.owner_id)

    def _find_active_creature(self, name: str, category: str) -> Creature | None:
        """查找同名同分类的活跃档案。"""
        return self.db.scalar(
            select(Creature).where(
                Creature.owner_id == self.owner_id,
                Creature.name == name.strip(),
                Creature.category == category,
                Creature.status == CreatureStatus.ACTIVE.value,
            )
        )

    def _upsert_add(self, event: LivestockEventCreate, tank_id: int) -> int:
        """ADD 事件：同事务 upsert 档案（存在则累加，否则新建），返回 creature_id。"""
        existing = self._find_active_creature(event.species_name, event.category.value)
        if existing is not None:
            existing.count = int(existing.count or 0) + int(event.count)
            existing.updated_at = iso_utc()
            self.db.commit()
            return int(existing.id)
        row = Creature(
            owner_id=self.owner_id,
            tank_id=tank_id,
            name=event.species_name.strip(),
            category=event.category.value,
            count=int(event.count),
            added_on=event.event_date or today_str(),
            status=CreatureStatus.ACTIVE.value,
            unit_price=event.unit_price,
            note="来自生物事件记录",
            created_at=iso_utc(),
            updated_at=iso_utc(),
        )
        self.db.add(row)
        self.db.commit()
        self.db.refresh(row)
        return int(row.id)

    def _apply_reduction(self, event: LivestockEventCreate) -> int:
        """REMOVE/DEATH/TRANSFER：按动物档案减数量，不得为负或超现有。"""
        creature = None
        if event.category.value in ("FISH", "PLANT", "SHRIMP", "SNAIL", "OTHER"):
            creature = self._find_active_creature(event.species_name, event.category.value)
        if creature is None:
            raise NotFoundError("未找到对应生物档案，无法减少数量")
        if event.count > int(creature.count or 0):
            raise ConflictError("减少数量超过当前档案数量")
        new_count = int(creature.count or 0) - int(event.count)
        creature.count = max(0, new_count)
        if event.event_type in (LivestockEventType.DEATH,):
            creature.status = CreatureStatus.DEAD.value if new_count == 0 else creature.status
        elif event.event_type in (LivestockEventType.REMOVE, LivestockEventType.TRANSFER):
            creature.status = CreatureStatus.REMOVED.value if new_count == 0 else creature.status
        creature.updated_at = iso_utc()
        self.db.commit()
        return int(creature.id)

    def _apply_status(self, event: LivestockEventCreate) -> int:
        """SICK/RECOVER：只改档案状态，不改数量。"""
        creature = self._find_active_creature(event.species_name, event.category.value)
        if creature is None:
            raise NotFoundError("未找到对应生物档案")
        if event.event_type == LivestockEventType.SICK:
            creature.status = CreatureStatus.SICK.value
        else:
            creature.status = CreatureStatus.ACTIVE.value
        creature.updated_at = iso_utc()
        self.db.commit()
        return int(creature.id)

    def create(self, payload: LivestockEventCreate) -> dict[str, Any]:
        """新增生物事件（幂等 + 联动档案）。"""
        existing = self.repo.find_by_client_id(payload.client_request_id)
        if existing is not None:
            return event_to_dict(existing)

        tank_id = payload.tank_id or int(self.tank_service.ensure_default().id)
        if self.tank_repo.get(tank_id) is None:
            raise NotFoundError("鱼缸不存在")
        event_date = payload.event_date or today_str()
        event_type = payload.event_type.value

        creature_id: int | None = None
        if payload.event_type == LivestockEventType.ADD:
            creature_id = self._upsert_add(payload, tank_id)
        elif payload.event_type in (
            LivestockEventType.REMOVE,
            LivestockEventType.DEATH,
            LivestockEventType.TRANSFER,
        ):
            creature_id = self._apply_reduction(payload)
        elif payload.event_type in (LivestockEventType.SICK, LivestockEventType.RECOVER):
            creature_id = self._apply_status(payload)

        data = storage_dict(payload)
        data.update(
            {
                "tank_id": tank_id,
                "event_type": event_type,
                "event_date": event_date,
                "event_at": iso_utc(),
                "creature_id": creature_id,
                "client_request_id": payload.client_request_id,
                "created_at": iso_utc(),
            }
        )
        data.pop("confirm_large_volume", None)
        row = self.repo.create(data)
        return event_to_dict(row)

    def list(
        self,
        event_type: str | None = None,
        species: str | None = None,
        from_date: str | None = None,
        to_date: str | None = None,
        limit: int = 50,
        cursor: str | None = None,
    ) -> dict[str, Any]:
        """事件列表 + 统计 + 下一页游标。"""
        if event_type:
            try:
                LivestockEventType(event_type.upper())
            except ValueError as exc:
                raise BadRequestError("无效的事件类型") from exc
        rows = self.repo.query(event_type, species, from_date, to_date, limit, cursor)
        next_cursor = rows[-1].event_date if len(rows) >= limit else None
        stats = self.repo.stats(from_date, to_date)
        return {
            "items": [event_to_dict(row) for row in rows],
            "nextCursor": next_cursor,
            "stats": stats,
        }

    def update(self, event_id: int, payload: LivestockEventUpdate) -> dict[str, Any] | None:
        """编辑事件（不回滚已变更的档案）。"""
        if self.repo.get(event_id) is None:
            raise NotFoundError("事件不存在")
        data = storage_dict(payload)
        row = self.repo.update(event_id, data)
        return event_to_dict(row) if row else None

    def delete(self, event_id: int) -> bool:
        """删除事件（不回滚档案，需显式修正）。"""
        if not self.repo.delete(event_id):
            raise NotFoundError("事件不存在")
        return True

    def stats_by_species(self, from_date: str | None = None, to_date: str | None = None) -> dict[str, Any]:
        """按物种聚合加鱼数/平均体长，及累计移除。"""
        rows = self.repo.query(None, None, from_date, to_date, limit=100000)
        by_species: dict[str, dict[str, Any]] = {}
        total_added = 0
        total_removed = 0
        for row in rows:
            if row.event_type == "ADD":
                bucket = by_species.setdefault(row.species_name, {"count": 0, "sizes": []})
                bucket["count"] += int(row.count or 0)
                total_added += int(row.count or 0)
                if row.size_cm is not None:
                    bucket["sizes"].append(float(row.size_cm))
            elif row.event_type in ("REMOVE", "DEATH", "TRANSFER"):
                total_removed += int(row.count or 0)
        by_species_list = [
            {
                "species": species,
                "count": data["count"],
                "avgSizeCm": round(sum(data["sizes"]) / len(data["sizes"]), 2) if data["sizes"] else None,
            }
            for species, data in by_species.items()
        ]
        return {"bySpecies": by_species_list, "totalAdded": total_added, "totalRemoved": total_removed}


__all__ = ["LivestockService", "event_to_dict"]
