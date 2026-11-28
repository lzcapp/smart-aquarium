"""生物生命周期事件仓储。"""

from __future__ import annotations

from typing import Any

from sqlalchemy import func, select

from app.models.livestock import LivestockEvent
from app.repositories.base import BaseRepository


class LivestockEventRepo(BaseRepository[LivestockEvent]):
    """生物事件仓储。"""

    model = LivestockEvent

    def query(
        self,
        event_type: str | None = None,
        species: str | None = None,
        from_date: str | None = None,
        to_date: str | None = None,
        limit: int = 50,
        cursor: str | None = None,
    ) -> list[LivestockEvent]:
        """按类型/品种/日期过滤，按 event_date 倒序。"""
        stmt = select(LivestockEvent).where(LivestockEvent.owner_id == self.owner_id)
        if event_type:
            stmt = stmt.where(LivestockEvent.event_type == event_type.upper())
        if species:
            stmt = stmt.where(LivestockEvent.species_name == species.strip())
        if from_date:
            stmt = stmt.where(LivestockEvent.event_date >= from_date)
        if to_date:
            stmt = stmt.where(LivestockEvent.event_date <= to_date)
        if cursor:
            # 游标为 event_date 字符串，取严格更早的记录
            stmt = stmt.where(LivestockEvent.event_date < cursor)
        stmt = stmt.order_by(LivestockEvent.event_date.desc(), LivestockEvent.id.desc()).limit(max(1, limit))
        return list(self.db.scalars(stmt).all())

    def find_by_client_id(self, client_request_id: str) -> LivestockEvent | None:
        """按幂等键查询。"""
        return self.db.scalar(
            select(LivestockEvent).where(
                LivestockEvent.owner_id == self.owner_id,
                LivestockEvent.client_request_id == client_request_id,
            )
        )

    def stats(self, from_date: str | None = None, to_date: str | None = None) -> dict[str, Any]:
        """统计累计新增数量与平均体长（仅 ADD）。"""
        stmt = select(LivestockEvent).where(
            LivestockEvent.owner_id == self.owner_id,
            LivestockEvent.event_type == "ADD",
        )
        if from_date:
            stmt = stmt.where(LivestockEvent.event_date >= from_date)
        if to_date:
            stmt = stmt.where(LivestockEvent.event_date <= to_date)
        rows = list(self.db.scalars(stmt).all())
        total_added = sum(int(row.count or 0) for row in rows)
        sizes = [float(row.size_cm) for row in rows if row.size_cm is not None]
        avg_size = round(sum(sizes) / len(sizes), 2) if sizes else None
        return {"totalAdded": total_added, "avgSizeCm": avg_size}

    def count_by_tank(self, tank_id: int) -> int:
        """统计某缸的事件数（删缸前校验）。"""
        return int(
            self.db.scalar(
                select(func.count())
                .select_from(LivestockEvent)
                .where(LivestockEvent.owner_id == self.owner_id, LivestockEvent.tank_id == tank_id)
            )
            or 0
        )


__all__ = ["LivestockEventRepo"]
