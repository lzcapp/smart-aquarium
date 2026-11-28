"""养缸健康分：只读计算，不落库；SIMULATED 一律不参与扣分。"""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.middleware.auth import current_owner_id
from app.metrics.registry import REGISTRY
from app.repositories.maintenance_repo import MaintenanceRepo
from app.repositories.setting_repo import SettingRepo
from app.services.reading_service import ReadingService
from app.utils.timeutil import iso_utc, today_str

_CORE_METRICS = ("WATER_TEMP", "PH", "NH3", "NO2")

_DEFAULT_WEIGHTS: dict[str, int] = {
    "waterTemp": 30,
    "ph": 15,
    "nh3": 15,
    "no2": 15,
    "maintenance": 15,
    "freshness": 10,
}


def _clamp(value: float, low: float = 0.0, high: float = 100.0) -> float:
    """截断到 [low, high]。"""
    return max(low, min(high, value))


class HealthScoreService:
    """健康分计算服务。"""

    def __init__(self, db: Session, owner_id: int | None = None) -> None:
        self.db = db
        self.owner_id = int(owner_id) if owner_id is not None else int(current_owner_id.get())
        self.reading_service = ReadingService(db, owner_id=self.owner_id)
        self.maintenance_repo = MaintenanceRepo(db, owner_id=self.owner_id)
        self.setting_repo = SettingRepo(db, owner_id=self.owner_id)

    def _weights(self) -> dict[str, int]:
        """权重（配置优先，默认兜底）。"""
        configured = self.setting_repo.get("health_score_weights", None)
        if isinstance(configured, dict) and configured:
            merged = dict(_DEFAULT_WEIGHTS)
            for key in merged:
                value = configured.get(key)
                if isinstance(value, int):
                    merged[key] = value
            return merged
        return dict(_DEFAULT_WEIGHTS)

    def _latest_real(self) -> dict[str, dict[str, Any] | None]:
        """取核心指标最新值（排除 SIMULATED）。"""
        metrics = self.reading_service.latest(list(_CORE_METRICS)).get("metrics", {})
        result: dict[str, dict[str, Any] | None] = {}
        for key in _CORE_METRICS:
            item = metrics.get(key)
            if item and item.get("quality") == "SIMULATED":
                item = None
            result[key] = item
        return result

    def _water_temp_score(self, item: dict[str, Any] | None) -> tuple[float, str]:
        """水温：偏离目标带 23–24°C，每 0.5°C 扣 5，|Δ|≥3°C 扣满。"""
        max_score = self._weights()["waterTemp"]
        if not item or item.get("value") is None:
            return 0.0, "暂无真实水温数据"
        value = float(item["value"])
        target = REGISTRY.get("WATER_TEMP", self.owner_id)
        band = (target.target_band if target and target.target_band else None) or {"min": 23.0, "max": 24.0}
        low, high = float(band.get("min", 23.0)), float(band.get("max", 24.0))
        if low <= value <= high:
            return float(max_score), f"{value:.1f}°C 在目标带内"
        delta = min(3.0, abs(value - low) if value < low else abs(value - high))
        deduct = min(float(max_score), (delta / 0.5) * 5.0)
        score = max(0.0, max_score - deduct)
        return score, f"{value:.1f}°C 偏离目标带 {delta:.1f}°C"

    def _band_score(
        self, key: str, item: dict[str, Any] | None, weight_key: str
    ) -> tuple[float, str]:
        """参考区间计分：区间内满分；每超出 0.2 扣 5；>8.0/<5.5（pH）扣满。"""
        max_score = self._weights()[weight_key]
        definition = REGISTRY.get(key, self.owner_id)
        ref = (definition.reference_band if definition else None) or {}
        low, high = float(ref.get("min", 0.0)), float(ref.get("max", 0.0))
        if not item or item.get("value") is None:
            return 0.0, f"暂无真实{definition.label if definition else key}数据"
        value = float(item["value"])
        if low <= value <= high:
            return float(max_score), f"{value} 在参考区间 {low}–{high} 内"
        if key == "PH" and (value > 8.0 or value < 5.5):
            return 0.0, f"{value} 严重超出安全范围"
        exceed = abs(value - low) if value < low else abs(value - high)
        deduct = min(float(max_score), (exceed / 0.2) * 5.0)
        return max(0.0, max_score - deduct), f"{value} 超出参考区间 {exceed:.2f}"

    def _toxin_score(
        self, key: str, item: dict[str, Any] | None, warn: float, floor: float, weight_key: str
    ) -> tuple[float, str]:
        """毒素指标：≤warn 满分；warn–floor 线性扣至 5；>floor 扣满；无数据中性 8。"""
        max_score = self._weights()[weight_key]
        definition = REGISTRY.get(key, self.owner_id)
        label = definition.label if definition else key
        if not item or item.get("value") is None:
            return 8.0, f"暂无{label}数据（中性 8 分）"
        value = float(item["value"])
        if value <= warn:
            return float(max_score), f"{value} ≤ {warn}，达标"
        if value >= floor:
            return 0.0, f"{value} ≥ {floor}，超标"
        ratio = (value - warn) / (floor - warn)
        score = max_score - (max_score - 5.0) * ratio
        return _clamp(score, 0, max_score), f"{value} 介于 {warn}–{floor} 之间"

    def _maintenance_score(self) -> tuple[float, str]:
        """维护：0 逾期满分；每 1 逾期扣 5；≥3 逾期扣满。"""
        max_score = self._weights()["maintenance"]
        overdue = self.maintenance_repo.count_overdue(today_str())
        score = max(0.0, max_score - 5.0 * overdue)
        return score, f"当前 {overdue} 项逾期" if overdue else "无逾期维护项"

    def _freshness_score(self, latest: dict[str, dict[str, Any] | None]) -> tuple[float, str]:
        """新鲜度：核心指标每 stale 1 个扣 3，≥3 个扣满。"""
        max_score = self._weights()["freshness"]
        stale_keys = [key for key, item in latest.items() if item and item.get("stale")]
        score = max(0.0, max_score - 3.0 * len(stale_keys))
        return score, "全部指标新鲜" if not stale_keys else f"{len(stale_keys)} 个指标数据偏旧"

    def evaluate(self) -> dict[str, Any]:
        """计算健康分并返回完整 DTO 字典。"""
        weights = self._weights()
        latest = self._latest_real()

        water_temp = self._water_temp_score(latest.get("WATER_TEMP"))
        ph = self._band_score("PH", latest.get("PH"), "ph")
        nh3 = self._toxin_score("NH3", latest.get("NH3"), 0.02, 0.1, "nh3")
        no2 = self._toxin_score("NO2", latest.get("NO2"), 0.1, 0.3, "no2")
        maintenance = self._maintenance_score()
        freshness = self._freshness_score(latest)

        components_raw = [
            ("waterTemp", "水温", water_temp[0], "waterTemp", "WATER_TEMP", water_temp[1]),
            ("ph", "酸碱度", ph[0], "ph", "PH", ph[1]),
            ("nh3", "氨氮", nh3[0], "nh3", "NH3", nh3[1]),
            ("no2", "亚硝酸盐", no2[0], "no2", "NO2", no2[1]),
            ("maintenance", "维护", maintenance[0], "maintenance", None, maintenance[1]),
            ("freshness", "数据新鲜度", freshness[0], "freshness", None, freshness[1]),
        ]

        components = [
            {
                "code": code,
                "label": label,
                "score": round(score, 1),
                "weight": weights[weight_key],
                "maxScore": weights[weight_key],
                "reason": reason,
                "metricKey": metric_key,
            }
            for code, label, score, weight_key, metric_key, reason in components_raw
        ]

        total = round(sum(float(item["score"]) for item in components), 1)
        grade = "优" if total >= 85 else "良" if total >= 70 else "注意" if total >= 50 else "告急"

        present = sum(1 for item in latest.values() if item is not None)
        if present == 0:
            source = "NO_DATA"
        elif present == len(_CORE_METRICS):
            source = "REAL"
        else:
            source = "PARTIAL"

        return {
            "score": total,
            "grade": grade,
            "components": components,
            "evaluatedAt": iso_utc(),
            "source": source,
        }


__all__ = ["HealthScoreService"]
