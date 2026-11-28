"""设备元数据仓储。"""

from __future__ import annotations

from typing import Any

from app.models.device import Device
from app.repositories.base import BaseRepository
from app.utils.timeutil import iso_utc


class DeviceRepo(BaseRepository[Device]):
    """设备元数据仓储。"""

    model = Device

    def upsert(self, items: list[dict[str, Any]]) -> int:
        """按 (source_kind, external_id) 新增或更新设备，返回处理条数。"""
        for item in items:
            existing = self.db.scalar(
                select_device(self.owner_id, str(item.get("source_kind", "")), str(item.get("external_id", "")))
            )
            if existing is None:
                self.create(item)
            else:
                self.update(existing.id, item)
        return len(items)

    def touch_seen(self, external_id: str, source_kind: str) -> None:
        """刷新设备 last_seen_at。"""
        devices = self.list(external_id=external_id, source_kind=source_kind)
        if devices:
            self.update(devices[0].id, {"last_seen_at": iso_utc()})


def select_device(owner_id: int, source_kind: str, external_id: str):  # type: ignore[no-untyped-def]
    """构造单设备查询（模块级辅助，便于测试复用）。"""
    from sqlalchemy import select

    return select(Device).where(
        Device.owner_id == owner_id,
        Device.source_kind == source_kind,
        Device.external_id == external_id,
    )
