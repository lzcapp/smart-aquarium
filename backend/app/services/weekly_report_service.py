"""周报：按自然周（周一 00:00 – 周日 23:59，Asia/Shanghai）动态聚合，不落库。"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any

from sqlalchemy.orm import Session

from app.middleware.auth import current_owner_id
from app.repositories.creature_repo import CreatureRepo
from app.repositories.maintenance_repo import MaintenanceRepo
from app.repositories.reading_repo import ReadingRepo
from app.services.anomaly_detector import AnomalyDetector
from app.services.health_score_service import HealthScoreService
from app.utils.timeutil import CHINA_TZ, UTC, iso_utc, today_china

_WATER_METRICS = ("WATER_TEMP", "PH", "TDS", "NH3", "NO2")


def _week_bounds(offset: int) -> tuple[date, date]:
    """返回 offset 周的起止日期（0=本周）。offset=1 为上周。"""
    today = today_china()
    monday = today - timedelta(days=today.weekday())
    start = monday - timedelta(weeks=offset)
    end = start + timedelta(days=6)
    return start, end


def _to_utc(d: date, hour: int, minute: int, second: int) -> datetime:
    local = datetime(d.year, d.month, d.day, hour, minute, second, tzinfo=CHINA_TZ)
    return local.astimezone(UTC)


class WeeklyReportService:
    """周报聚合服务。"""

    def __init__(self, db: Session, owner_id: int | None = None) -> None:
        self.db = db
        self.owner_id = int(owner_id) if owner_id is not None else int(current_owner_id.get())
        self.reading_repo = ReadingRepo(db, owner_id=self.owner_id)
        self.maintenance_repo = MaintenanceRepo(db, owner_id=self.owner_id)
        self.creature_repo = CreatureRepo(db, owner_id=self.owner_id)

    def _metric_stats(
        self, metric: str, since: str, until: str, exclude_simulated: bool = True
    ) -> dict[str, Any]:
        """指标聚合统计（quality≠SIMULATED）。"""
        rows = self.reading_repo.query(metric=metric, since=since, until=until)
        if exclude_simulated:
            rows = [row for row in rows if row.quality != "SIMULATED"]
        if not rows:
            return {"min": None, "max": None, "avg": None, "count": 0}
        values = [float(row.value) for row in rows]
        return {
            "min": round(min(values), 2),
            "max": round(max(values), 2),
            "avg": round(sum(values) / len(values), 2),
            "count": len(values),
        }

    def _readings_added(self, since: str, until: str, exclude_simulated: bool) -> int:
        """本周新增读数（含手动录入）。"""
        count = 0
        for metric in _WATER_METRICS:
            rows = self.reading_repo.query(metric=metric, since=since, until=until)
            if exclude_simulated:
                rows = [row for row in rows if row.quality != "SIMULATED"]
            count += len(rows)
        return count

    def _health_trend(self, start: date, end: date) -> list[dict[str, Any]]:
        """近 7 日健康分快照（当前健康分作为当日快照，历史为 null）。"""
        days = [start + timedelta(days=index) for index in range(7)]
        today = today_china()
        trend: list[dict[str, Any]] = []
        for day in days:
            if day == today:
                score = HealthScoreService(self.db, owner_id=self.owner_id).evaluate()["score"]
            else:
                score = None
            trend.append({"date": day.isoformat(), "score": score})
        return trend

    def _creatures_stats(self, start: date, end: date) -> dict[str, Any]:
        """本周生物统计（活跃/总数/新增/移出）。"""
        creatures = self.creature_repo.list_creatures()
        active = sum(int(item.count or 0) for item in creatures if item.status == "ACTIVE")
        total = sum(int(item.count or 0) for item in creatures)
        added = sum(
            int(item.count or 0)
            for item in creatures
            if item.added_on and start.isoformat() <= item.added_on <= end.isoformat()
        )
        removed = sum(
            int(item.count or 0)
            for item in creatures
            if item.status in ("REMOVED", "DEAD")
            and item.updated_at
            and start.isoformat() <= item.updated_at[:10] <= end.isoformat()
        )
        return {"active": active, "total": total, "added": added, "removed": removed}

    def report(self, offset: int = 0, include_simulated: bool = False) -> dict[str, Any]:
        """生成周报 DTO 字典。"""
        start, end = _week_bounds(offset)
        since = _to_utc(start, 0, 0, 0).strftime("%Y-%m-%dT%H:%M:%SZ")
        until = _to_utc(end, 23, 59, 59).strftime("%Y-%m-%dT%H:%M:%SZ")
        week_label = f"{start.year}-W{start.isocalendar()[1]:02d}"

        water_temp = self._metric_stats("WATER_TEMP", since, until, not include_simulated)
        water_quality: dict[str, Any] = {}
        for metric in ("PH", "TDS", "NH3", "NO2"):
            water_quality[metric] = self._metric_stats(metric, since, until, not include_simulated)

        logs = self.maintenance_repo.list_logs_range(start.isoformat(), end.isoformat(), limit=100000)
        completed = len(logs)
        by_type = self.maintenance_repo.count_logs_by_type_between(start.isoformat(), end.isoformat())
        overdue_ended = sum(
            1 for log in logs if log.previous_due_on and log.previous_due_on < log.done_on
        )

        maintenance = {
            "total": completed + len(self.maintenance_repo.list_tasks("all")),
            "byType": by_type,
            "completed": completed,
            "overdueEnded": overdue_ended,
        }

        creatures = self._creatures_stats(start, end)
        readings_added = self._readings_added(since, until, not include_simulated)
        health_score_trend = self._health_trend(start, end)
        anomalies = AnomalyDetector(self.db, owner_id=self.owner_id).detect(hours=24 * 7)

        return {
            "period": {"from": start.isoformat(), "to": end.isoformat(), "weekLabel": week_label},
            "waterTemp": water_temp,
            "waterQuality": water_quality,
            "maintenance": maintenance,
            "creatures": creatures,
            "readingsAdded": readings_added,
            "healthScoreTrend": health_score_trend,
            "anomaliesCount": len(anomalies),
            "generatedAt": iso_utc(),
        }


__all__ = ["WeeklyReportService"]
