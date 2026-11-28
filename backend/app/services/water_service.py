"""换水事件应用服务：容量校验、换水比例、除氯提示、幂等与统计。"""

from __future__ import annotations

import json
from typing import Any

from sqlalchemy.orm import Session

from app.domain.water.events import change_ratio, exceeds_large_threshold
from app.middleware.auth import current_owner_id
from app.middleware.errors import BadRequestError, ConfirmRequiredError, NotFoundError
from app.models.enums import WaterEventType, WaterType
from app.repositories.tank_repo import TankRepo
from app.repositories.water_change_repo import WaterChangeRepo
from app.schemas.common import storage_dict
from app.schemas.water_change import WaterChangeCreate, WaterChangeUpdate
from app.services.tank_service import TankService
from app.utils.timeutil import iso_utc


def _parse_additives(value: str | None) -> list[dict[str, Any]]:
    """解析 additives_json。"""
    if not value:
        return []
    try:
        data = json.loads(value)
        return [item for item in data if isinstance(item, dict)] if isinstance(data, list) else []
    except (ValueError, TypeError):
        return []


def water_to_dict(item: Any, tank_volume_l: float) -> dict[str, Any]:
    """ORM 转 API 字典（含换水比例/警示，计算不落库）。"""
    ratio = change_ratio(float(item.volume_l), tank_volume_l)
    warning = None
    if item.water_type == WaterType.TAP.value and not bool(item.dechlorinated):
        warning = "自来水未除氯，建议曝气或添加除氯剂后再入缸"
    return {
        "id": item.id,
        "tankId": item.tank_id,
        "eventType": item.event_type,
        "volumeL": float(item.volume_l),
        "waterType": item.water_type,
        "waterTempC": float(item.water_temp_c) if item.water_temp_c is not None else None,
        "dechlorinated": bool(item.dechlorinated),
        "dechlorinatorProduct": item.dechlorinator_product,
        "additives": _parse_additives(item.additives_json),
        "phBefore": float(item.ph_before) if item.ph_before is not None else None,
        "phAfter": float(item.ph_after) if item.ph_after is not None else None,
        "tdsBefore": float(item.tds_before) if item.tds_before is not None else None,
        "tdsAfter": float(item.tds_after) if item.tds_after is not None else None,
        "eventAt": item.event_at,
        "note": item.note,
        "clientRequestId": item.client_request_id,
        "maintenanceLogId": item.maintenance_log_id,
        "createdAt": item.created_at,
        "changeRatio": ratio,
        "warning": warning,
    }


class WaterService:
    """换水事件服务。"""

    def __init__(self, db: Session, owner_id: int | None = None) -> None:
        self.db = db
        self.owner_id = int(owner_id) if owner_id is not None else int(current_owner_id.get())
        self.repo = WaterChangeRepo(db, owner_id=self.owner_id)
        self.tank_repo = TankRepo(db, owner_id=self.owner_id)
        self.tank_service = TankService(db, owner_id=self.owner_id)

    def _tank_volume(self, tank_id: int) -> float:
        tank = self.tank_repo.get(tank_id)
        return float(tank.total_volume_l) if tank else 0.0

    def create(self, payload: WaterChangeCreate) -> dict[str, Any]:
        """新增换水事件（幂等 + 容量校验 + 换水比例）。"""
        existing = self.repo.find_by_client_id(payload.client_request_id)
        if existing is not None:
            return water_to_dict(existing, self._tank_volume(existing.tank_id))

        tank_id = payload.tank_id or int(self.tank_service.ensure_default().id)
        if self.tank_repo.get(tank_id) is None:
            raise NotFoundError("鱼缸不存在")

        tank_volume = self._tank_volume(tank_id)
        if exceeds_large_threshold(payload.volume_l, tank_volume) and not payload.confirm_large_volume:
            raise ConfirmRequiredError(
                f"换水量 {payload.volume_l:g}L 超过缸容 {tank_volume:g}L 的 2 倍，请确认"
            )

        data = storage_dict(payload)
        data.update(
            {
                "tank_id": tank_id,
                "event_type": payload.event_type.value,
                "water_type": payload.water_type.value,
                "event_at": payload.event_at or iso_utc(),
                "additives_json": json.dumps(
                    [item.model_dump() for item in payload.additives], ensure_ascii=False
                )
                if payload.additives
                else None,
                "client_request_id": payload.client_request_id,
                "created_at": iso_utc(),
            }
        )
        for drop in ("confirm_large_volume", "write_readings", "additives"):
            data.pop(drop, None)
        row = self.repo.create(data)

        # 可选：将换水前后水质写为 MANUAL 读数
        if payload.write_readings:
            self._write_readings(payload)
        return water_to_dict(row, tank_volume)

    def _write_readings(self, payload: WaterChangeCreate) -> None:
        """可选把 ph_after/tds_after 写入 MANUAL 读数（默认关闭）。

        source_device_id 归一为空串 ''（与 create_manual 一致），避免产生 NULL 使唯一约束失效。
        同 (metric, ts) 已存在则跳过，保证幂等。
        """
        from app.models.enums import DataQuality, SourceKind
        from app.repositories.reading_repo import ReadingRepo

        repo = ReadingRepo(self.db, owner_id=self.owner_id)
        event_at = payload.event_at or iso_utc()
        pairs = [
            ("PH", payload.ph_after),
            ("TDS", payload.tds_after),
        ]
        for metric, value in pairs:
            if value is None:
                continue
            if repo.find_manual_at(metric, event_at) is not None:
                continue
            repo.create(
                {
                    "metric": metric,
                    "value": float(value),
                    "unit": "" if metric == "PH" else "ppm",
                    "source": SourceKind.MANUAL.value,
                    "source_device_id": "",
                    "quality": DataQuality.MANUAL.value,
                    "ts": event_at,
                    "property_key": "MANUAL_VALUE",
                }
            )

    def list(
        self,
        event_type: str | None = None,
        from_at: str | None = None,
        to_at: str | None = None,
        limit: int = 50,
        cursor: str | None = None,
    ) -> dict[str, Any]:
        """换水事件列表 + 统计 + 游标。"""
        if event_type:
            try:
                WaterEventType(event_type.upper())
            except ValueError as exc:
                raise BadRequestError("无效的事件类型") from exc
        rows = self.repo.query(event_type, from_at, to_at, limit, cursor)
        next_cursor = rows[-1].event_at if len(rows) >= limit else None
        default_tank = self.tank_repo.get_default()
        default_volume = float(default_tank.total_volume_l) if default_tank else 0.0
        items = []
        for row in rows:
            volume = self._tank_volume(row.tank_id) or default_volume
            items.append(water_to_dict(row, volume))
        return {
            "items": items,
            "nextCursor": next_cursor,
            "stats": self.repo.stats(from_at, to_at),
        }

    def update(self, event_id: int, payload: WaterChangeUpdate) -> dict[str, Any] | None:
        """编辑换水事件。"""
        row = self.repo.get(event_id)
        if row is None:
            raise NotFoundError("事件不存在")
        data = storage_dict(payload)
        if "additives" in data and data["additives"] is not None:
            data["additives_json"] = json.dumps(data.pop("additives"), ensure_ascii=False)
        updated = self.repo.update(event_id, data)
        if updated is None:
            return None
        return water_to_dict(updated, self._tank_volume(updated.tank_id))

    def delete(self, event_id: int) -> bool:
        """删除换水事件。"""
        if not self.repo.delete(event_id):
            raise NotFoundError("事件不存在")
        return True


__all__ = ["WaterService", "water_to_dict"]
