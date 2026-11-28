"""仪表盘聚合：单接口返回全部首页数据（含语义指标分组）。"""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.datasources.manager import DataSourceManager, get_manager
from app.metrics.registry import REGISTRY
from app.repositories.setting_repo import SettingRepo
from app.services.alert_service import AlertService
from app.services.anomaly_detector import AnomalyDetector
from app.services.creature_service import CreatureService
from app.services.device_service import DeviceService
from app.services.maintenance_service import MaintenanceService
from app.services.reading_service import ReadingService
from app.middleware.auth import current_owner_id
from app.utils.timeutil import iso_utc


class DashboardService:
    """首页聚合服务。"""

    def __init__(
        self, db: Session, manager: DataSourceManager | None = None, owner_id: int | None = None
    ) -> None:
        from app.middleware.auth import current_owner_id

        self.owner_id = int(owner_id) if owner_id is not None else int(current_owner_id.get())
        self.manager = manager or get_manager(self.owner_id)
        self.reading_service = ReadingService(db, self.manager, owner_id=self.owner_id)
        self.creature_service = CreatureService(db, owner_id=self.owner_id)
        self.maintenance_service = MaintenanceService(db, owner_id=self.owner_id)
        self.device_service = DeviceService(self.manager)
        self.setting_repo = SettingRepo(db, owner_id=self.owner_id)

    def summary(self) -> dict[str, Any]:
        """聚合指标、趋势、待办、设备、告警与数据源状态。"""
        status = self.manager.status()
        latest = self.reading_service.latest().get("metrics", {})
        trend = self.reading_service.trend(days=7)
        creature_data = self.creature_service.list()
        fish_data = self.creature_service.list(category="FISH")
        tasks = self.maintenance_service.today_tasks()
        device_data = self.device_service.list_devices()
        settings = self.setting_repo.all_settings()

        def value_of(key: str) -> float | None:
            item = latest.get(key)
            return float(item["value"]) if item and item.get("value") is not None else None

        metrics = {
            "waterTemp": value_of("WATER_TEMP"),
            "ph": value_of("PH"),
            "tds": value_of("TDS"),
            "fishCount": fish_data.get("stats", {}).get("totalCount", 0),
            "deviceOnlineCount": sum(1 for device in device_data["items"] if device.get("online")),
            "waterTempQuality": (latest.get("WATER_TEMP") or {}).get("quality"),
        }

        # 按语义分组输出指标快照，供前端字典驱动渲染
        group_map: dict[str, list[dict[str, Any]]] = {}
        for definition in REGISTRY.dictionary(self.owner_id)["groups"]:
            items: list[dict[str, Any]] = []
            for metric_def in definition["metrics"]:
                if metric_def.get("deprecated"):
                    continue
                reading = latest.get(metric_def["key"])
                items.append(
                    {
                        "key": metric_def["key"],
                        "label": metric_def["label"],
                        "unit": metric_def["unit"],
                        "group": metric_def["group"],
                        "colorToken": metric_def["color_token"],
                        "reading": reading,
                        "quality": (reading or {}).get("quality") if reading else None,
                    }
                )
            group_map[definition["key"]] = items

        metric_groups = [
            {"key": group["key"], "label": group["label"], "items": group_map.get(group["key"], [])}
            for group in REGISTRY.dictionary(self.owner_id)["groups"]
        ]
        target_bands = {
            definition.key: definition.target_band
            for definition in REGISTRY.definitions(self.owner_id).values()
            if definition.target_band
        }
        metric_qualities = {
            key: (latest.get(key) or {}).get("quality")
            for key in REGISTRY.active_keys(self.owner_id)
        }

        alerts = AlertService.evaluate(
            {**metrics, "metricQualities": metric_qualities},
            device_data["items"],
            settings,
            is_simulation=bool(status.get("isSimulation")),
        )
        # 异常检测与阈值告警共存整合；仿真已由 AlertService 跳过，异常检测内部再过滤 SIMULATED。
        try:
            anomaly_alerts = AnomalyDetector(self.db, owner_id=self.owner_id).detect(hours=168)
        except Exception:  # noqa: BLE001 - 异常检测失败不应阻塞仪表盘
            anomaly_alerts = []
        alerts = [*alerts, *anomaly_alerts]

        return {
            "metrics": metrics,
            "trend": trend["items"],
            "todayTasks": tasks,
            "devices": device_data["items"],
            "alerts": alerts,
            "source": status,
            "generatedAt": iso_utc(),
            "metricGroups": metric_groups,
            "targetBands": target_bands,
        }


__all__ = ["DashboardService"]
