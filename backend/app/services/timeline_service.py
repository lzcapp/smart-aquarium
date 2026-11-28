"""统一时间线服务：应用层归并 livestock/water/maintenance/reading，只读不写库。"""

from __future__ import annotations

import base64
import json
from typing import Any

from sqlalchemy.orm import Session

from app.middleware.auth import current_owner_id
from app.models.enums import LIVESTOCK_EVENT_LABEL, METRIC_UNITS, WATER_EVENT_LABEL
from app.repositories.livestock_event_repo import LivestockEventRepo
from app.repositories.maintenance_repo import MaintenanceRepo
from app.repositories.reading_repo import ReadingRepo
from app.repositories.tank_repo import TankRepo
from app.repositories.water_change_repo import WaterChangeRepo
from app.utils.redact import redact_detail
from app.utils.timeutil import iso_utc

_TYPE_LABEL: dict[str, str] = {
    "livestock": "生物事件",
    "water": "换水",
    "maintenance": "维护打卡",
    "reading": "水质记录",
}


def _encode_cursor(occurred_at: str, type_: str, item_id: int) -> str:
    raw = f"{occurred_at}|{type_}|{item_id}"
    return base64.urlsafe_b64encode(raw.encode("utf-8")).decode("ascii")


def _decode_cursor(cursor: str | None) -> tuple[str, str, int] | None:
    if not cursor:
        return None
    try:
        raw = base64.urlsafe_b64decode(cursor.encode("ascii")).decode("utf-8")
        occurred_at, type_, item_id = raw.split("|")
        return occurred_at, type_, int(item_id)
    except (ValueError, TypeError):
        return None


class TimelineService:
    """统一时间线归并服务。"""

    def __init__(self, db: Session, owner_id: int | None = None) -> None:
        self.db = db
        self.owner_id = int(owner_id) if owner_id is not None else int(current_owner_id.get())
        self.livestock_repo = LivestockEventRepo(db, owner_id=self.owner_id)
        self.water_repo = WaterChangeRepo(db, owner_id=self.owner_id)
        self.maintenance_repo = MaintenanceRepo(db, owner_id=self.owner_id)
        self.reading_repo = ReadingRepo(db, owner_id=self.owner_id)
        self.tank_repo = TankRepo(db, owner_id=self.owner_id)

    def _collect_livestock(self, limit: int, cutoff: str | None) -> list[dict[str, Any]]:
        rows = self.livestock_repo.query(None, None, None, None, limit, None)
        items: list[dict[str, Any]] = []
        for row in rows:
            occurred = f"{row.event_date}T00:00:00Z"
            if cutoff and occurred >= cutoff:
                continue
            label = LIVESTOCK_EVENT_LABEL.get(row.event_type, row.event_type)
            size = f" · {float(row.size_cm):g}cm" if row.size_cm is not None else ""
            price = f" · {float(row.unit_price):g} 元/尾" if row.unit_price is not None else ""
            items.append(
                {
                    "id": f"livestock:{row.id}",
                    "type": "LIVESTOCK",
                    "typeLabel": _TYPE_LABEL["livestock"],
                    "occurredAt": occurred,
                    "title": f"{label} {row.count} 条{row.species_name}",
                    "summary": f"{size}{price}".strip(" ·"),
                    "details": {
                        "eventType": row.event_type,
                        "speciesName": row.species_name,
                        "count": row.count,
                        "sizeCm": float(row.size_cm) if row.size_cm is not None else None,
                        "unitPrice": float(row.unit_price) if row.unit_price is not None else None,
                        "reason": row.reason,
                    },
                    "sourceQuality": None,
                    "legacy": False,
                    "_sort": (occurred, row.id),
                }
            )
        return items

    def _collect_water(self, limit: int, cutoff: str | None) -> list[dict[str, Any]]:
        rows = self.water_repo.query(None, None, None, limit, None)
        items: list[dict[str, Any]] = []
        for row in rows:
            occurred = row.event_at
            if cutoff and occurred >= cutoff:
                continue
            label = WATER_EVENT_LABEL.get(row.event_type, row.event_type)
            items.append(
                {
                    "id": f"water:{row.id}",
                    "type": "WATER_CHANGE",
                    "typeLabel": _TYPE_LABEL["water"],
                    "occurredAt": occurred,
                    "title": f"{label} {float(row.volume_l):g}L",
                    "summary": row.water_type,
                    "details": {
                        "eventType": row.event_type,
                        "volumeL": float(row.volume_l),
                        "waterType": row.water_type,
                        "dechlorinated": bool(row.dechlorinated),
                    },
                    "sourceQuality": None,
                    "legacy": False,
                    "_sort": (occurred, row.id),
                }
            )
        return items

    def _collect_maintenance(self, limit: int, cutoff: str | None) -> list[dict[str, Any]]:
        rows = self.maintenance_repo.list_logs_range(None, None, None, limit)
        items: list[dict[str, Any]] = []
        for row in rows:
            occurred = row.done_at
            if cutoff and occurred >= cutoff:
                continue
            legacy = False
            metadata = None
            if row.metadata_json:
                try:
                    metadata = json.loads(row.metadata_json)
                    legacy = bool((metadata or {}).get("legacy"))
                except (ValueError, TypeError):
                    metadata = None
            task = self.maintenance_repo.get(row.task_id) if row.task_id else None
            items.append(
                {
                    "id": f"maintenance:{row.id}",
                    "type": "MAINTENANCE",
                    "typeLabel": _TYPE_LABEL["maintenance"],
                    "occurredAt": occurred,
                    "title": (task.title if task else "维护打卡"),
                    "summary": "历史记录（未结构化）" if legacy else (row.note or ""),
                    "details": {"eventType": row.event_type, "metadata": metadata},
                    "sourceQuality": None,
                    "legacy": legacy,
                    "_sort": (occurred, row.id),
                }
            )
        return items

    def _collect_reading(self, limit: int, cutoff: str | None) -> list[dict[str, Any]]:
        rows = self.reading_repo.query(limit=limit)
        rows = sorted(rows, key=lambda r: (r.ts, r.id), reverse=True)[:limit]
        items: list[dict[str, Any]] = []
        for row in rows:
            occurred = row.ts
            if cutoff and occurred >= cutoff:
                continue
            unit = METRIC_UNITS.get(row.metric, "")
            items.append(
                {
                    "id": f"reading:{row.id}",
                    "type": "READING",
                    "typeLabel": _TYPE_LABEL["reading"],
                    "occurredAt": occurred,
                    "title": f"{row.metric} {float(row.value):g}{unit}",
                    "summary": row.quality,
                    "details": {"metric": row.metric, "value": float(row.value), "quality": row.quality},
                    "sourceQuality": row.quality,
                    "legacy": False,
                    "_sort": (occurred, row.id),
                }
            )
        return items

    def query(
        self,
        types: list[str] | None = None,
        from_at: str | None = None,
        to_at: str | None = None,
        cursor: str | None = None,
        limit: int = 30,
        redact: bool = True,
    ) -> dict[str, Any]:
        """归并多域时间线，返回 items + nextCursor。"""
        enabled = set(types) if types else {"livestock", "water", "maintenance", "reading"}
        decoded = _decode_cursor(cursor)
        cutoff = decoded[0] if decoded else None
        fetch = max(1, limit) + 5

        pooled: list[dict[str, Any]] = []
        if "livestock" in enabled:
            pooled.extend(self._collect_livestock(fetch, cutoff))
        if "water" in enabled:
            pooled.extend(self._collect_water(fetch, cutoff))
        if "maintenance" in enabled:
            pooled.extend(self._collect_maintenance(fetch, cutoff))
        if "reading" in enabled:
            pooled.extend(self._collect_reading(fetch, cutoff))

        def in_range(item: dict[str, Any]) -> bool:
            occurred = item["occurredAt"]
            if from_at and occurred < from_at:
                return False
            if to_at and occurred > to_at:
                return False
            return True

        pooled = [item for item in pooled if in_range(item)]
        pooled.sort(key=lambda item: (item["occurredAt"], item["id"]), reverse=True)
        page = pooled[:limit]
        has_more = len(pooled) > limit
        next_cursor = None
        if has_more and page:
            last = page[-1]
            parts = last["id"].split(":", 1)
            next_cursor = _encode_cursor(last["occurredAt"], parts[0], int(parts[1]))
        for item in page:
            item.pop("_sort", None)
            if redact and isinstance(item.get("summary"), str):
                item["summary"] = redact_detail(item["summary"])
        return {"items": page, "nextCursor": next_cursor}


__all__ = ["TimelineService"]
