"""鱼缸应用服务：默认缸创建、CRUD、删缸保护。"""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.config import get_settings
from app.middleware.auth import current_owner_id
from app.middleware.errors import ConflictError, NotFoundError
from app.models.tank import Tank
from app.repositories.livestock_event_repo import LivestockEventRepo
from app.repositories.tank_repo import TankRepo
from app.repositories.water_change_repo import WaterChangeRepo
from app.schemas.common import storage_dict
from app.schemas.tank import TankCreate, TankUpdate
from app.utils.timeutil import iso_utc, today_str


def tank_to_dict(item: Tank) -> dict[str, Any]:
    """ORM 转 API 字典（camelCase）。"""
    return {
        "id": item.id,
        "name": item.name,
        "totalVolumeL": float(item.total_volume_l),
        "setupOn": item.setup_on,
        "targetTempMin": float(item.target_temp_min),
        "targetTempMax": float(item.target_temp_max),
        "targetPhMin": float(item.target_ph_min),
        "targetPhMax": float(item.target_ph_max),
        "targetTdsMin": float(item.target_tds_min),
        "targetTdsMax": float(item.target_tds_max),
        "isDefault": bool(item.is_default),
        "createdAt": item.created_at,
        "updatedAt": item.updated_at,
    }


class TankService:
    """鱼缸服务。"""

    def __init__(self, db: Session, owner_id: int | None = None) -> None:
        self.db = db
        self.owner_id = int(owner_id) if owner_id is not None else int(current_owner_id.get())
        self.repo = TankRepo(db, owner_id=self.owner_id)
        self.livestock_repo = LivestockEventRepo(db, owner_id=self.owner_id)
        self.water_repo = WaterChangeRepo(db, owner_id=self.owner_id)

    def ensure_default(self, setup_on: str | None = None) -> Tank:
        """幂等确保存在默认缸（新账户首启/注册时调用）。"""
        default = self.repo.get_default()
        if default is not None:
            return default
        settings = get_settings()
        tank = self.repo.create(
            {
                "name": "主缸",
                "total_volume_l": float(settings.default_tank_volume_l),
                "setup_on": setup_on or today_str(),
                "is_default": True,
            }
        )
        return tank

    def list(self) -> dict[str, Any]:
        """全部鱼缸（默认缸在前）。"""
        return {"items": [tank_to_dict(item) for item in self.repo.ordered()]}

    def get(self, tank_id: int) -> dict[str, Any] | None:
        """查询单条。"""
        item = self.repo.get(tank_id)
        return tank_to_dict(item) if item else None

    def _resolve_default_id(self) -> int:
        return int(self.ensure_default().id)

    def create(self, payload: TankCreate) -> dict[str, Any]:
        """新增鱼缸；首个或显式 isDefault 时设为默认。"""
        if self.repo.find_by_name(payload.name):
            raise ConflictError("缸名称已存在")
        data = storage_dict(payload)
        is_default = bool(data.get("is_default", False)) or self.repo.count() == 0
        data["is_default"] = is_default
        if is_default:
            self.repo.clear_default()
        row = self.repo.create(data)
        return tank_to_dict(row)

    def update(self, tank_id: int, payload: TankUpdate) -> dict[str, Any] | None:
        """编辑鱼缸。"""
        row = self.repo.get(tank_id)
        if row is None:
            return None
        data = storage_dict(payload)
        if "name" in data and self.repo.find_by_name(data["name"], exclude_id=tank_id):
            raise ConflictError("缸名称已存在")
        if data.get("is_default") is True:
            self.repo.clear_default(except_id=tank_id)
        updated = self.repo.update(tank_id, data)
        return tank_to_dict(updated) if updated else None

    def delete(self, tank_id: int) -> bool:
        """删除鱼缸；仍有事件/生物时返回冲突。"""
        row = self.repo.get(tank_id)
        if row is None:
            raise NotFoundError("鱼缸不存在")
        if self.livestock_repo.count_by_tank(tank_id) > 0:
            raise ConflictError("该缸仍有生物事件，无法删除")
        if self.water_repo.count_by_tank(tank_id) > 0:
            raise ConflictError("该缸仍有换水事件，无法删除")
        from app.models.creature import Creature
        from app.repositories.creature_repo import CreatureRepo

        if CreatureRepo(self.db, owner_id=self.owner_id).count(tank_id=tank_id) > 0:
            raise ConflictError("该缸仍有生物档案，无法删除")
        was_default = bool(row.is_default)
        deleted = self.repo.delete(tank_id)
        if deleted and was_default:
            remaining = self.repo.ordered()
            if remaining:
                remaining[0].is_default = True
                remaining[0].updated_at = iso_utc()
                self.db.commit()
        return deleted


__all__ = ["TankService", "tank_to_dict"]
