"""维护任务业务逻辑：到期计算、打卡顺延、一次性记录与留痕。"""

from __future__ import annotations

import json
from typing import Any

from sqlalchemy.orm import Session

from app.middleware.auth import current_owner_id

from app.middleware.errors import BadRequestError, ConflictError, NotFoundError
from app.models.enums import (
    MAINTENANCE_TYPE_LABEL,
    MaintenanceStatus,
    MaintenanceType,
    WaterEventType,
)
from app.models.maintenance import MaintenanceLog, MaintenanceTask
from app.repositories.maintenance_repo import MaintenanceRepo
from app.schemas.common import storage_dict
from app.schemas.livestock_event import LivestockEventCreate
from app.schemas.maintenance import (
    CheckInPayload,
    CreatureEventPayload,
    MaintenanceCreate,
    MaintenanceRecordCreate,
    MaintenanceUpdate,
)
from app.utils.timeutil import add_days, days_between, iso_utc, today_str


def task_to_dict(item: MaintenanceTask) -> dict[str, Any]:
    """任务 ORM 转 API 字典。"""
    return {
        "id": item.id,
        "title": item.title,
        "type": item.type,
        "lastDoneOn": item.last_done_on,
        "intervalDays": item.interval_days,
        "nextDueOn": item.next_due_on,
        "status": item.status,
        "note": item.note,
        "createdAt": item.created_at,
        "updatedAt": item.updated_at,
    }


def log_to_dict(item: MaintenanceLog) -> dict[str, Any]:
    """日志 ORM 转 API 字典。"""
    metadata = None
    if item.metadata_json:
        try:
            metadata = json.loads(item.metadata_json)
        except (ValueError, TypeError):
            metadata = None
    return {
        "id": item.id,
        "taskId": item.task_id,
        "doneOn": item.done_on,
        "doneAt": item.done_at,
        "previousDueOn": item.previous_due_on,
        "nextDueOn": item.next_due_on,
        "eventType": item.event_type,
        "metadata": metadata,
        "note": item.note,
    }


class MaintenanceService:
    """维护任务服务。"""

    def __init__(self, db: Session, owner_id: int | None = None) -> None:
        self.owner_id = int(owner_id) if owner_id is not None else int(current_owner_id.get())
        self.repo = MaintenanceRepo(db, owner_id=self.owner_id)

    def refresh_overdue(self) -> None:
        """同步逾期状态。"""
        self.repo.refresh_overdue(today_str())

    def list(self, view: str = "pending") -> dict[str, Any]:
        """查询任务列表与统计。"""
        self.refresh_overdue()
        today = today_str()
        week_start = add_days(today, -6)
        items = self.repo.list_tasks(view)
        return {
            "items": [task_to_dict(item) for item in items],
            "stats": self.repo.stats(today, week_start),
        }

    def get(self, item_id: int) -> dict[str, Any] | None:
        """查询单条任务。"""
        item = self.repo.get(item_id)
        return task_to_dict(item) if item else None

    def create(self, payload: MaintenanceCreate) -> dict[str, Any]:
        """新增任务。"""
        data = storage_dict(payload)
        data.setdefault("status", MaintenanceStatus.PENDING.value)
        return task_to_dict(self.repo.create(data))

    def update(self, item_id: int, payload: MaintenanceUpdate) -> dict[str, Any] | None:
        """编辑任务。"""
        item = self.repo.update(item_id, storage_dict(payload))
        return task_to_dict(item) if item else None

    def delete(self, item_id: int) -> bool:
        """删除任务（日志由外键级联删除）。"""
        return self.repo.delete(item_id)

    def _default_tank(self) -> Any:
        """确保并返回默认缸（维护事件归属）。"""
        from app.services.tank_service import TankService

        return TankService(self.repo.db, owner_id=self.owner_id).ensure_default()

    def _create_livestock_event(
        self, payload: CreatureEventPayload | None, done_on: str, log_id: int
    ) -> None:
        """加鱼/加水草：写入类型化 livestock_events（同事务 upsert 档案），不再写 metadata_json。"""
        if payload is None:
            return
        from app.services.livestock_service import LivestockService

        tank = self._default_tank()
        LivestockService(self.repo.db, owner_id=self.owner_id).create(
            LivestockEventCreate(
                client_request_id=f"maint-log-{log_id}",
                event_type="ADD",
                species_name=payload.name.strip(),
                category=payload.category.value,
                count=int(payload.count),
                size_cm=None,
                unit_price=payload.unit_price,
                event_date=payload.added_on or done_on,
                note="来自维护快捷记录",
                tank_id=int(tank.id),
                maintenance_log_id=log_id,
            )
        )

    def _create_water_event(self, item: Any, done_on: str, log_id: int, event_at: str) -> None:
        """换水/加水：写入类型化 water_change_events（缺省按缸容 1/3），不再写 metadata_json。

        event_at 使用维护日志的 done_at，保证与打卡时刻一致、时间线排序正确。
        """
        from app.repositories.water_change_repo import WaterChangeRepo

        tank = self._default_tank()
        tank_volume = float(tank.total_volume_l or 60.0)
        volume = None
        water_type = "RO"
        dechlorinated = True
        if item is not None and getattr(item, "volume_l", None):
            volume = float(item.volume_l)
        if item is not None and getattr(item, "water_type", None):
            water_type = str(item.water_type).upper()
        if item is not None and getattr(item, "dechlorinated", None) is not None:
            dechlorinated = bool(item.dechlorinated)
        if volume is None:
            volume = round(max(1.0, tank_volume / 3.0), 1)
        WaterChangeRepo(self.repo.db, owner_id=self.owner_id).create(
            {
                "tank_id": int(tank.id),
                "event_type": WaterEventType.CHANGE.value,
                "volume_l": volume,
                "water_type": water_type,
                "water_temp_c": getattr(item, "water_temp_c", None) if item is not None else None,
                "dechlorinated": dechlorinated,
                "event_at": event_at,
                "note": "来自维护打卡",
                "client_request_id": f"maint-log-{log_id}",
                "maintenance_log_id": log_id,
                "created_at": iso_utc(),
            }
        )

    def _creature_link(self, log_id: int) -> dict[str, Any] | None:
        """从关联的类型化生物事件推导 creatureLink 摘要（替代旧 metadata_json）。"""
        from sqlalchemy import select

        from app.models.creature import Creature
        from app.models.livestock import LivestockEvent

        row = self.repo.db.scalar(
            select(LivestockEvent).where(
                LivestockEvent.owner_id == self.owner_id,
                LivestockEvent.maintenance_log_id == log_id,
            )
        )
        if row is None:
            return None
        # finalCount 取档案当前累计数量（多次加鱼后正确反映总数），查不到时回退当次 count
        final_count = int(row.count)
        if row.creature_id is not None:
            creature = self.repo.db.scalar(
                select(Creature).where(
                    Creature.owner_id == self.owner_id,
                    Creature.id == int(row.creature_id),
                )
            )
            if creature is not None:
                final_count = int(creature.count or 0)
        return {
            "creatureId": int(row.creature_id) if row.creature_id else None,
            "creatureName": row.species_name,
            "category": row.category,
            "count": int(row.count),
            "finalCount": final_count,
            "addedOn": row.event_date,
        }

    def check_in(self, item_id: int, payload: CheckInPayload) -> dict[str, Any]:
        """一键打卡：顺延下次日期并写入留痕；加鱼/换水时同事务写类型化事件。"""
        task = self.repo.get(item_id)
        if task is None:
            raise NotFoundError("维护任务不存在")
        done_on = payload.done_on or today_str()
        if self.repo.has_log_on(item_id, done_on):
            raise ConflictError("该日期已经打过卡，请勿重复提交")

        next_due_on = add_days(done_on, int(task.interval_days))
        previous_due_on = task.next_due_on
        # metadata_json 冻结只读：新打卡不再写入
        log = self.repo.add_log(
            task_id=item_id,
            done_on=done_on,
            previous_due_on=previous_due_on,
            next_due_on=next_due_on,
            note=payload.note,
            event_type=task.type,
            metadata=None,
        )
        if task.type in (MaintenanceType.ADD_FISH.value, MaintenanceType.ADD_PLANT.value):
            self._create_livestock_event(payload.creature, done_on, int(log.id))
        elif task.type == MaintenanceType.WATER_CHANGE.value:
            self._create_water_event(payload.water, done_on, int(log.id), log.done_at)
        updated = self.repo.update(
            item_id,
            {
                "last_done_on": done_on,
                "next_due_on": next_due_on,
                "status": MaintenanceStatus.PENDING.value,
            },
        )
        if updated is None:  # pragma: no cover - 理论上不会发生
            raise ConflictError("任务更新失败")
        return {"task": task_to_dict(updated), "log": log_to_dict(log)}

    def create_record(self, payload: MaintenanceRecordCreate) -> dict[str, Any]:
        """一次性维护记录：自动创建 interval_days=0 的一次性父任务后挂 log，并写类型化事件。"""
        done_on = payload.done_on or today_str()
        event_type = payload.type.value
        title = f"{MAINTENANCE_TYPE_LABEL.get(event_type, event_type)} · {done_on}"
        # 一次性任务：interval_days=0 不参与到期计算，状态 DONE
        task = self.repo.create(
            {
                "title": title,
                "type": event_type,
                "interval_days": 0,
                "next_due_on": done_on,
                "last_done_on": done_on,
                "status": MaintenanceStatus.DONE.value,
                "note": payload.note,
            }
        )
        log = self.repo.add_log(
            task_id=int(task.id),
            done_on=done_on,
            previous_due_on=None,
            next_due_on=done_on,
            note=payload.note,
            event_type=event_type,
            metadata=None,
        )
        if event_type in (MaintenanceType.ADD_FISH.value, MaintenanceType.ADD_PLANT.value):
            self._create_livestock_event(payload.creature, done_on, int(log.id))
        elif event_type in (MaintenanceType.WATER_CHANGE.value,):
            self._create_water_event(payload.water, done_on, int(log.id), log.done_at)
        return self._record_to_dict(log)

    def timeline(
        self,
        from_on: str | None = None,
        to_on: str | None = None,
        event_type: str | None = None,
        limit: int = 50,
    ) -> dict[str, Any]:
        """维护时间线（倒序，含任务标题与生物联动摘要）。"""
        if event_type:
            try:
                event_type = MaintenanceType(event_type).value
            except ValueError as exc:
                raise BadRequestError("无效的维护类型") from exc
        logs = self.repo.list_logs_range(from_on, to_on, event_type, limit)
        return {"items": [self._record_to_dict(log) for log in logs]}

    def _record_to_dict(self, log: MaintenanceLog) -> dict[str, Any]:
        """日志转时间线记录（关联任务标题；生物联动从类型化事件派生）。"""
        task = self.repo.get(log.task_id) if log.task_id else None
        event_type = log.event_type or (task.type if task else "OTHER")
        return {
            "id": log.id,
            "type": event_type,
            "typeLabel": MAINTENANCE_TYPE_LABEL.get(event_type, event_type),
            "title": task.title if task else None,
            "doneOn": log.done_on,
            "doneAt": log.done_at,
            "note": log.note,
            "metadata": None,
            "creatureLink": self._creature_link(int(log.id)),
        }

    def today_tasks(self) -> list[dict[str, Any]]:
        """查询今日待办（含逾期）。"""
        self.refresh_overdue()
        today = today_str()
        tasks = self.repo.list_due(today)
        result: list[dict[str, Any]] = []
        for task in tasks:
            item = task_to_dict(task)
            item["daysOverdue"] = max(0, days_between(task.next_due_on, today))
            result.append(item)
        return result


__all__ = ["MaintenanceService", "task_to_dict", "log_to_dict", "iso_utc"]
