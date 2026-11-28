"""维护任务与打卡日志查询。"""

from __future__ import annotations

from sqlalchemy import select

from app.models.maintenance import MaintenanceLog, MaintenanceTask
from app.repositories.base import BaseRepository
from app.utils.timeutil import iso_utc


class MaintenanceRepo(BaseRepository[MaintenanceTask]):
    """维护任务仓储。"""

    model = MaintenanceTask

    def list_tasks(self, view: str = "pending") -> list[MaintenanceTask]:
        """按视图查询任务：pending 仅未完成任务，all 返回全部。"""
        stmt = select(MaintenanceTask).where(MaintenanceTask.owner_id == self.owner_id)
        if view == "pending":
            stmt = stmt.where(MaintenanceTask.status != "DONE")
        return list(
            self.db.scalars(stmt.order_by(MaintenanceTask.next_due_on.asc(), MaintenanceTask.id.asc())).all()
        )

    def list_due(self, today: str) -> list[MaintenanceTask]:
        """查询今日及以前到期的未完成任务。"""
        stmt = (
            select(MaintenanceTask)
            .where(
                MaintenanceTask.owner_id == self.owner_id,
                MaintenanceTask.next_due_on <= today,
                MaintenanceTask.status != "DONE",
            )
            .order_by(MaintenanceTask.next_due_on.asc())
        )
        return list(self.db.scalars(stmt).all())

    def refresh_overdue(self, today: str) -> int:
        """把逾期未完成任务同步为 OVERDUE，返回更新条数。"""
        tasks = self.list_due(today)
        changed = 0
        for task in tasks:
            if task.next_due_on < today and task.status != "OVERDUE":
                task.status = "OVERDUE"
                task.updated_at = iso_utc()
                changed += 1
        if changed:
            self.db.commit()
        return changed

    def stats(self, today: str, week_start: str) -> dict[str, int]:
        """统计待办、逾期与本周已完成数。"""
        tasks = list(self.db.scalars(select(MaintenanceTask).where(MaintenanceTask.owner_id == self.owner_id)).all())
        pending = sum(1 for task in tasks if task.status != "DONE")
        overdue = sum(1 for task in tasks if task.status == "OVERDUE" or (
            task.status != "DONE" and task.next_due_on < today
        ))
        done_this_week = 0
        for log in self.list_logs():
            if log.done_on and week_start <= log.done_on <= today:
                done_this_week += 1
        return {"pending": pending, "overdue": overdue, "doneThisWeek": done_this_week}

    def list_logs(self, task_id: int | None = None) -> list[MaintenanceLog]:
        """查询打卡日志。"""
        stmt = select(MaintenanceLog).where(MaintenanceLog.owner_id == self.owner_id)
        if task_id is not None:
            stmt = stmt.where(MaintenanceLog.task_id == task_id)
        return list(self.db.scalars(stmt.order_by(MaintenanceLog.done_on.desc(), MaintenanceLog.id.desc())).all())

    def list_logs_range(
        self,
        from_on: str | None = None,
        to_on: str | None = None,
        event_type: str | None = None,
        limit: int = 50,
    ) -> list[MaintenanceLog]:
        """按日期范围/事件类型查询日志（倒序，供时间线）。"""
        stmt = select(MaintenanceLog).where(MaintenanceLog.owner_id == self.owner_id)
        if from_on:
            stmt = stmt.where(MaintenanceLog.done_on >= from_on)
        if to_on:
            stmt = stmt.where(MaintenanceLog.done_on <= to_on)
        if event_type:
            stmt = stmt.where(MaintenanceLog.event_type == event_type)
        stmt = stmt.order_by(MaintenanceLog.done_on.desc(), MaintenanceLog.id.desc()).limit(max(1, limit))
        return list(self.db.scalars(stmt).all())

    def count_logs_between(self, from_on: str, to_on: str, event_type: str | None = None) -> int:
        """统计日期区间内的日志数（周报用）。"""
        return len(self.list_logs_range(from_on, to_on, event_type, limit=100000))

    def count_logs_by_type_between(self, from_on: str, to_on: str) -> dict[str, int]:
        """按事件类型统计日期区间内的日志数。"""
        result: dict[str, int] = {}
        for log in self.list_logs_range(from_on, to_on, limit=100000):
            key = log.event_type or ""
            result[key] = result.get(key, 0) + 1
        return result

    def has_log_on(self, task_id: int, done_on: str) -> bool:
        """判断某任务在指定日期是否已打卡。"""
        return any(log.done_on == done_on for log in self.list_logs(task_id))

    def add_log(
        self,
        task_id: int,
        done_on: str,
        previous_due_on: str | None,
        next_due_on: str,
        note: str | None = None,
        event_type: str | None = None,
        metadata: dict | None = None,
    ) -> MaintenanceLog:
        """写入一条打卡留痕（含可选事件类型与扩展载荷）。"""
        import json

        log = MaintenanceLog(
            owner_id=self.owner_id,
            task_id=task_id,
            done_on=done_on,
            done_at=iso_utc(),
            previous_due_on=previous_due_on,
            next_due_on=next_due_on,
            event_type=event_type,
            metadata_json=json.dumps(metadata, ensure_ascii=False) if metadata else None,
            note=note,
            created_at=iso_utc(),
        )
        self.db.add(log)
        self.db.commit()
        self.db.refresh(log)
        return log

    def count_overdue(self, today: str) -> int:
        """统计逾期任务数（健康分用）。"""
        tasks = list(self.db.scalars(select(MaintenanceTask).where(MaintenanceTask.owner_id == self.owner_id)).all())
        return sum(
            1
            for task in tasks
            if task.status == "OVERDUE" or (task.status != "DONE" and task.next_due_on < today)
        )


class MaintenanceLogRepo(BaseRepository[MaintenanceLog]):
    """打卡日志仓储（供通用 CRUD 使用）。"""

    model = MaintenanceLog
