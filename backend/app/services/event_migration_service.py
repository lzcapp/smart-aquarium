"""旧数据迁移：把 maintenance_logs.metadata_json 的加鱼/换水事件搬迁到类型化事件表。

幂等：以 client_request_id=f"legacy-{log.id}" 为键；解析失败保留原日志并标记 legacy。
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.maintenance import MaintenanceLog
from app.repositories.livestock_event_repo import LivestockEventRepo
from app.repositories.setting_repo import SettingRepo
from app.repositories.tank_repo import TankRepo
from app.repositories.water_change_repo import WaterChangeRepo
from app.services.tank_service import TankService
from app.utils.timeutil import iso_utc, parse_date

MIGRATION_VERSION = "1"
_WATER_TYPE_ALIAS = {
    "自来水": "TAP",
    "tap": "TAP",
    "纯水": "RO",
    "ro": "RO",
    "矿泉水": "MINERAL",
    "mineral": "MINERAL",
    "困水": "AGED",
    "aged": "AGED",
    "去离子": "DEIONIZED",
    "deionized": "DEIONIZED",
}
_ADD_EVENTS = {"ADD_FISH", "ADD", "ADD_PLANT"}


def _first(mapping: dict[str, Any], *keys: str) -> Any:
    for key in keys:
        if key in mapping and mapping[key] not in (None, ""):
            return mapping[key]
    return None


def _to_float(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _to_int(value: Any) -> int | None:
    number = _to_float(value)
    return int(number) if number is not None else None


class EventMigrationService:
    """metadata_json → 类型化事件迁移。"""

    def __init__(self, db: Session, owner_id: int | None = None) -> None:
        self.db = db
        self.owner_id = int(owner_id) if owner_id is not None else None
        self.setting_repo = SettingRepo(db, owner_id=self.owner_id) if self.owner_id else None

    def _owners(self) -> list[int]:
        if self.owner_id is not None:
            return [self.owner_id]
        rows = self.db.execute(select(MaintenanceLog.owner_id).distinct()).all()
        return [int(row[0]) for row in rows if row[0] is not None]

    def run(self) -> dict[str, int]:
        """执行迁移；返回 {migrated, skipped, failed}。"""
        stats = {"migrated": 0, "skipped": 0, "failed": 0}
        for owner in self._owners():
            setting_repo = SettingRepo(self.db, owner_id=owner)
            if str(setting_repo.get("event_migration_version", "")) == MIGRATION_VERSION:
                continue
            result = self._migrate_owner(owner)
            stats["migrated"] += result["migrated"]
            stats["skipped"] += result["skipped"]
            stats["failed"] += result["failed"]
            setting_repo.set("event_migration_version", MIGRATION_VERSION)
            if result["failed"]:
                setting_repo.set("legacy_event_unmigrated_count", result["failed"])
        return stats

    def _migrate_owner(self, owner_id: int) -> dict[str, int]:
        tank_service = TankService(self.db, owner_id=owner_id)
        default_tank = tank_service.ensure_default()
        default_tank_id = int(default_tank.id)
        livestock_repo = LivestockEventRepo(self.db, owner_id=owner_id)
        water_repo = WaterChangeRepo(self.db, owner_id=owner_id)

        logs = list(
            self.db.scalars(
                select(MaintenanceLog).where(
                    MaintenanceLog.owner_id == owner_id,
                    MaintenanceLog.metadata_json.is_not(None),
                )
            ).all()
        )
        result = {"migrated": 0, "skipped": 0, "failed": 0}
        for log in logs:
            try:
                metadata = json.loads(log.metadata_json or "{}")
            except (ValueError, TypeError):
                metadata = {}
            if not isinstance(metadata, dict) or metadata.get("legacy"):
                result["skipped"] += 1
                continue
            client_id = f"legacy-{log.id}"
            if livestock_repo.find_by_client_id(client_id) is not None or water_repo.find_by_client_id(
                client_id
            ) is not None:
                result["skipped"] += 1
                continue

            event_type = (log.event_type or "").upper()
            if event_type in _ADD_EVENTS:
                payload = self._build_livestock(metadata, log, default_tank_id, event_type)
            elif event_type in ("WATER_CHANGE", "CHANGE_WATER"):
                payload = self._build_water(metadata, log, default_tank_id)
            else:
                result["skipped"] += 1
                continue

            if payload is None:
                # 解析失败：保留原日志，标记 legacy
                log.metadata_json = json.dumps(
                    {"legacy": True, "migrationError": "无法解析关键字段"}, ensure_ascii=False
                )
                result["failed"] += 1
                continue

            try:
                repo = livestock_repo if payload.pop("_kind") == "livestock" else water_repo
                repo.create(payload)
                result["migrated"] += 1
            except Exception as exc:  # noqa: BLE001
                log.metadata_json = json.dumps(
                    {"legacy": True, "migrationError": str(exc)[:120]}, ensure_ascii=False
                )
                result["failed"] += 1
        self.db.commit()
        return result

    @staticmethod
    def _event_date(log: MaintenanceLog) -> str:
        return log.done_on or datetime.now(timezone.utc).strftime("%Y-%m-%d")

    def _build_livestock(
        self, metadata: dict[str, Any], log: MaintenanceLog, tank_id: int, event_type: str
    ) -> dict[str, Any] | None:
        species = _first(metadata, "name", "species", "species_name", "fish")
        count = _to_int(_first(metadata, "count", "qty", "quantity", "num"))
        if not species or not count or count <= 0:
            return None
        category = "PLANT" if event_type == "ADD_PLANT" else "FISH"
        event_date = _first(metadata, "done_on", "date", "added_on") or self._event_date(log)
        try:
            parse_date(str(event_date))
        except ValueError:
            event_date = self._event_date(log)
        return {
            "_kind": "livestock",
            "tank_id": tank_id,
            "event_type": "ADD",
            "species_name": str(species)[:80],
            "category": category,
            "count": count,
            "size_cm": _to_float(_first(metadata, "size", "size_cm", "length")),
            "unit_price": _to_float(_first(metadata, "price", "unit_price")),
            "event_date": str(event_date)[:10],
            "event_at": log.done_at or iso_utc(),
            "reason": _first(metadata, "reason"),
            "note": _first(metadata, "note") or log.note,
            "client_request_id": f"legacy-{log.id}",
            "maintenance_log_id": log.id,
            "created_at": iso_utc(),
        }

    def _build_water(
        self, metadata: dict[str, Any], log: MaintenanceLog, tank_id: int
    ) -> dict[str, Any] | None:
        volume = _to_float(_first(metadata, "volume", "volume_l", "liters", "l", "volumeL"))
        if not volume or volume <= 0 or volume > 2000:
            return None
        raw_type = _first(metadata, "water_type", "type") or "TAP"
        water_type = _WATER_TYPE_ALIAS.get(str(raw_type).strip().lower(), str(raw_type).upper())
        if water_type not in ("TAP", "RO", "MINERAL", "AGED", "DEIONIZED", "OTHER"):
            water_type = "OTHER"
        return {
            "_kind": "water",
            "tank_id": tank_id,
            "event_type": "CHANGE",
            "volume_l": volume,
            "water_type": water_type,
            "water_temp_c": _to_float(_first(metadata, "temp", "water_temp", "water_temp_c")),
            "dechlorinated": bool(_first(metadata, "dechlorinated", "chlorine_removed")),
            "ph_before": _to_float(_first(metadata, "ph_before")),
            "ph_after": _to_float(_first(metadata, "ph_after")),
            "tds_before": _to_float(_first(metadata, "tds_before")),
            "tds_after": _to_float(_first(metadata, "tds_after")),
            "event_at": log.done_at or iso_utc(),
            "note": _first(metadata, "note") or log.note,
            "client_request_id": f"legacy-{log.id}",
            "maintenance_log_id": log.id,
            "created_at": iso_utc(),
        }


__all__ = ["EventMigrationService", "MIGRATION_VERSION"]
