"""指标记录查询、批量写入与去重。"""

from __future__ import annotations

from typing import Any, Iterable

from sqlalchemy import select

from app.models.reading import Reading
from app.repositories.base import BaseRepository
from app.utils.timeutil import iso_utc


class ReadingRepo(BaseRepository[Reading]):
    """记录仓储。"""

    model = Reading

    def query(
        self,
        metric: str | None = None,
        since: str | None = None,
        until: str | None = None,
        sources: Iterable[str] | None = None,
        limit: int | None = None,
    ) -> list[Reading]:
        """按指标、时间范围与来源查询，按 ts 升序返回。"""
        stmt = select(Reading).where(Reading.owner_id == self.owner_id)
        if metric:
            stmt = stmt.where(Reading.metric == metric)
        if since:
            stmt = stmt.where(Reading.ts >= since)
        if until:
            stmt = stmt.where(Reading.ts <= until)
        if sources is not None:
            source_list = list(sources)
            if not source_list:
                return []
            stmt = stmt.where(Reading.source.in_(source_list))
        stmt = stmt.order_by(Reading.ts.asc(), Reading.id.asc())
        if limit is not None:
            stmt = stmt.limit(limit)
        return list(self.db.scalars(stmt).all())

    def bulk_upsert(self, items: list[dict[str, Any]]) -> int:
        """批量写入，按唯一键去重，返回实际新增条数。"""
        if not items:
            return 0

        existing: set[tuple[str, str, str, str]] = set()
        for row in self.db.scalars(select(Reading).where(Reading.owner_id == self.owner_id)).all():
            existing.add((row.metric, row.ts, row.source, row.source_device_id or ""))

        added = 0
        now = iso_utc()
        for item in items:
            key = (
                str(item.get("metric", "")),
                str(item.get("ts", "")),
                str(item.get("source", "")),
                str(item.get("source_device_id") or ""),
            )
            if key in existing:
                continue
            self.db.add(
                Reading(
                    owner_id=self.owner_id,
                    metric=key[0],
                    value=float(item.get("value", 0.0)),
                    unit=str(item.get("unit", "")),
                    source=key[2],
                    source_device_id=item.get("source_device_id") or "",
                    quality=str(item.get("quality", "MANUAL")),
                    ts=key[1],
                    note=item.get("note"),
                    created_at=now,
                )
            )
            existing.add(key)
            added += 1
        if added:
            self.db.commit()
        return added

    def latest(self, metrics: list[str]) -> dict[str, Reading | None]:
        """取每个指标的最新一条记录。"""
        result: dict[str, Reading | None] = {metric: None for metric in metrics}
        for metric in metrics:
            stmt = (
                select(Reading)
                .where(Reading.owner_id == self.owner_id, Reading.metric == metric)
                .order_by(Reading.ts.desc(), Reading.id.desc())
                .limit(1)
            )
            rows = list(self.db.scalars(stmt).all())
            result[metric] = rows[0] if rows else None
        return result

    def latest_by_source(self, metric: str, sources: Iterable[str]) -> Reading | None:
        """在指定来源集合中取某指标最新记录。"""
        rows = self.query(metric=metric, sources=sources)
        return rows[-1] if rows else None

    def latest_by_metric(self, metric: str) -> Reading | None:
        """取某指标任意来源的最新记录（寿命推导用）。"""
        rows = self.query(metric=metric)
        return rows[-1] if rows else None

    def find_manual_at(self, metric: str, ts: str) -> Reading | None:
        """按 (metric, ts, source=MANUAL) 查已存在的手动记录（去重，规避 NULL 唯一约束失效）。"""
        rows = self.db.scalars(
            select(Reading)
            .where(
                Reading.owner_id == self.owner_id,
                Reading.metric == metric,
                Reading.ts == ts,
                Reading.source == "MANUAL",
            )
            .order_by(Reading.id.asc())
        ).all()
        return rows[0] if rows else None
