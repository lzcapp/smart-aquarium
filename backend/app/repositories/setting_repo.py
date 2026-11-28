"""键值配置仓储，提供默认值兜底。"""

from __future__ import annotations

import json
from typing import Any

from sqlalchemy import select

from app.models.setting import AppSetting
from app.repositories.base import BaseRepository
from app.utils.timeutil import iso_utc


DEFAULT_SETTINGS: dict[str, Any] = {
    "alert_rules": {
        "waterTempMin": 20.0,
        "waterTempMax": 30.0,
        "powerMinW": 5.0,
        "powerMinMinutes": 3,
    },
    "scene_ids": ["winter_keep_warm", "summer_cooling"],
    "target_temp_band": {"min": 23.0, "max": 24.0, "unit": "°C"},
    "health_score_weights": {
        "waterTemp": 30,
        "ph": 15,
        "nh3": 15,
        "no2": 15,
        "maintenance": 15,
        "freshness": 10,
    },
    "anomaly_rules": {
        "rules": [
            {
                "code": "TEMP_RISE_24H",
                "name": "24h 快速升温",
                "enabled": True,
                "metric": "WATER_TEMP",
                "window_h": 24,
                "method": "SLOPE",
                "params": {"threshold": 2.0, "unit": "°C"},
                "severity": "DANGER",
                "message": "水温 24 小时内上升 {delta}°C，请检查加热设备",
            },
            {
                "code": "PH_DROP_3D",
                "name": "pH 连续下降",
                "enabled": True,
                "metric": "PH",
                "window_days": 3,
                "method": "MONOTONIC_DROP",
                "params": {"total_drop": 0.05, "min_points": 3},
                "severity": "WARN",
                "message": "pH 连续 3 天单向下降 {delta}，注意水质酸化",
            },
            {
                "code": "TEMP_DEVIATION_7D",
                "name": "偏离 7 日均值",
                "enabled": True,
                "metric": "WATER_TEMP",
                "window_days": 7,
                "method": "MEAN_DEVIATION",
                "params": {"threshold": 1.5, "min_points": 4},
                "severity": "WARN",
                "message": "水温连续偏离近 7 日均值 {delta}°C，注意波动",
            },
            {
                "code": "TOXIN_SPIKE",
                "name": "氨氮/亚硝酸盐突增",
                "enabled": True,
                "metric": "NH3",
                "metric_alt": "NO2",
                "window_h": 24,
                "method": "SPIKE",
                "params": {"factor": 2.0, "min_abs": 0.02},
                "severity": "WARN",
                "message": "{metric} 较上次读数突增 {delta}，请换水或检测过滤",
            },
        ]
    },
}


class SettingRepo(BaseRepository[AppSetting]):
    """设置仓储。"""

    model = AppSetting

    def get(self, key: str, default: Any = None) -> Any:
        """读取 JSON 值；不存在时返回 default。"""
        row = self.db.scalar(
            select(AppSetting).where(AppSetting.owner_id == self.owner_id, AppSetting.key == key)
        )
        if row is None:
            return default
        try:
            return json.loads(row.value_json)
        except (ValueError, TypeError):
            return default

    def get_or_default(self, key: str) -> Any:
        """读取配置，缺失时回退内置默认。"""
        return self.get(key, DEFAULT_SETTINGS.get(key))

    def set(self, key: str, value: Any) -> AppSetting:
        """写入或更新配置。"""
        row = self.db.scalar(
            select(AppSetting).where(AppSetting.owner_id == self.owner_id, AppSetting.key == key)
        )
        payload = json.dumps(value, ensure_ascii=False)
        if row is None:
            row = AppSetting(
                owner_id=self.owner_id,
                key=key,
                value_json=payload,
                updated_at=iso_utc(),
            )
            self.db.add(row)
        else:
            row.value_json = payload
            row.updated_at = iso_utc()
        self.db.commit()
        self.db.refresh(row)
        return row

    def all_settings(self) -> dict[str, Any]:
        """返回完整设置快照（带默认值兜底）。"""
        result: dict[str, Any] = {}
        for key, default in DEFAULT_SETTINGS.items():
            result[key] = self.get(key, default)
        return result
