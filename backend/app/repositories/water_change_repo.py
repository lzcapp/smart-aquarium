"""换水/加水事件仓储。"""

from __future__ import annotations

from typing import Any

from sqlalchemy import func, select

from app.models.water import WaterChangeEvent
from app.repositories.base import BaseRepository


class WaterChangeRepo(BaseRepository[WaterChangeEvent]):
    """换水事件仓储。"""

    model = WaterChangeEvent

    def query(
        self,
        event_type: str | None = None,
        from_at: str | None = None,
        to_at: str | None = None,
        limit: int = 50,
        cursor: str | None = None,
    ) -> list[WaterChangeEvent]:
        """按类型/时间过滤，按 event_at 倒序。"""
        stmt = select(WaterChangeEvent).where(WaterChangeEvent.owner_id == self.owner_id)
        if event_type:
            stmt = stmt.where(WaterChangeEvent.event_type == event_type.upper())
        if from_at:
            stmt = stmt.where(WaterChangeEvent.event_at >= from_at)
        if to_at:
            stmt = stmt.where(WaterChangeEvent.event_at <= to_at)
        if cursor:
            stmt = stmt.where(WaterChangeEvent.event_at < cursor)
        stmt = stmt.order_by(WaterChangeEvent.event_at.desc(), WaterChangeEvent.id.desc()).limit(max(1, limit))
        return list(self.db.scalars(stmt).all())

    def find_by_client_id(self, client_request_id: str) -> WaterChangeEvent | None:
        """按幂等键查询。"""
        return self.db.scalar(
            select(WaterChangeEvent).where(
                WaterChangeEvent.owner_id == self.owner_id,
                WaterChangeEvent.client_request_id == client_request_id,
            )
        )

    def stats(self, from_at: str | None = None, to_at: str | None = None) -> dict[str, Any]:
        """统计总换水量与次数。"""
        stmt = select(WaterChangeEvent).where(WaterChangeEvent.owner_id == self.owner_id)
        if from_at:
            stmt = stmt.where(WaterChangeEvent.event_at >= from_at)
        if to_at:
            stmt = stmt.where(WaterChangeEvent.event_at <= to_at)
        rows = list(self.db.scalars(stmt).all())
        total_volume = round(sum(float(row.volume_l or 0) for row in rows), 2)
        return {"totalVolumeL": total_volume, "changeCount": len(rows)}

    def count_by_tank(self, tank_id: int) -> int:
        """统计某缸的换水事件数（删缸前校验）。"""
        return int(
            self.db.scalar(
                select(func.count())
                .select_from(WaterChangeEvent)
                .where(WaterChangeEvent.owner_id == self.owner_id, WaterChangeEvent.tank_id == tank_id)
            )
            or 0
        )


__all__ = ["WaterChangeRepo"]
