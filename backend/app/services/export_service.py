"""数据导出服务（JSON / CSV，含版本号与导出时间）。"""

from __future__ import annotations

import csv
import io
import json
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.creature import Creature
from app.models.device import Device
from app.models.maintenance import MaintenanceLog, MaintenanceTask
from app.models.reading import Reading
from app.repositories.setting_repo import SettingRepo
from app.utils.timeutil import iso_utc

EXPORT_VERSION = "1.0"


class ExportService:
    """全量业务数据备份导出。"""

    def __init__(self, db: Session) -> None:
        self.db = db

    def snapshot(self) -> dict[str, Any]:
        """构造完整快照。"""
        return {
            "version": EXPORT_VERSION,
            "exportedAt": iso_utc(),
            "creatures": [_row_dict(row) for row in self._all(Creature)],
            "maintenanceTasks": [_row_dict(row) for row in self._all(MaintenanceTask)],
            "maintenanceLogs": [_row_dict(row) for row in self._all(MaintenanceLog)],
            "readings": [_row_dict(row) for row in self._all(Reading)],
            "devices": [_row_dict(row) for row in self._all(Device)],
            "settings": SettingRepo(self.db).all_settings(),
        }

    def export_json(self) -> bytes:
        """导出 JSON 文件字节。"""
        data = self.snapshot()
        return json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")

    def export_csv(self) -> bytes:
        """导出 CSV（每个实体一段，段间空行）。"""
        snapshot = self.snapshot()
        buffer = io.StringIO(newline="")
        writer = csv.writer(buffer)
        for section in ("creatures", "maintenanceTasks", "maintenanceLogs", "readings", "devices"):
            rows = snapshot[section]
            writer.writerow([f"# {section}"])
            if not rows:
                writer.writerow([])
                continue
            headers = list(rows[0].keys())
            writer.writerow(headers)
            for row in rows:
                writer.writerow([_csv_cell(row.get(key)) for key in headers])
            writer.writerow([])
        writer.writerow(["# metadata"])
        writer.writerow(["version", snapshot["version"]])
        writer.writerow(["exportedAt", snapshot["exportedAt"]])
        return buffer.getvalue().encode("utf-8-sig")

    def _all(self, model: type) -> list[Any]:
        """查询某张表全部行（单用户边界）。"""
        return list(self.db.scalars(select(model).where(model.owner_id == 1)).all())


def _row_dict(row: Any) -> dict[str, Any]:
    """ORM 行转字典，排除 owner_id。"""
    result: dict[str, Any] = {}
    for column in row.__table__.columns:  # type: ignore[attr-defined]
        if column.name == "owner_id":
            continue
        value = getattr(row, column.name)
        if isinstance(value, Decimal):
            value = float(value)
        elif hasattr(value, "isoformat"):
            value = value.isoformat()
        result[column.name] = value
    return result


def _csv_cell(value: Any) -> str:
    """CSV 单元格序列化。"""
    if value is None:
        return ""
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False)
    return str(value)


__all__ = ["ExportService"]
