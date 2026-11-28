"""异常检测：基于历史基线/趋势，输出 kind=ANOMALY；SIMULATED 一律跳过。"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from sqlalchemy.orm import Session

from app.middleware.auth import current_owner_id
from app.metrics.registry import REGISTRY
from app.repositories.reading_repo import ReadingRepo
from app.repositories.setting_repo import SettingRepo
from app.utils.timeutil import UTC, iso_utc

_NON_SIMULATED = ("REAL", "MANUAL", "LAN", "CLOUD", "DERIVED")


def _metric_label(metric: str, owner_id: int) -> str:
    definition = REGISTRY.get(metric, owner_id)
    return definition.label if definition else metric


class AnomalyDetector:
    """异常规则检测器（读 readings，纯计算）。"""

    def __init__(self, db: Session, owner_id: int | None = None) -> None:
        self.db = db
        self.owner_id = int(owner_id) if owner_id is not None else int(current_owner_id.get())
        self.reading_repo = ReadingRepo(db, owner_id=self.owner_id)
        self.setting_repo = SettingRepo(db, owner_id=self.owner_id)

    def _rules(self) -> list[dict[str, Any]]:
        """读取启用的异常规则（缺失时回退 DEFAULT_SETTINGS）。"""
        config = self.setting_repo.get_or_default("anomaly_rules")
        if not isinstance(config, dict):
            return []
        rules = config.get("rules", [])
        return [rule for rule in rules if isinstance(rule, dict) and rule.get("enabled", True)]

    def _readings(self, metric: str, since: datetime, until: datetime) -> list[Any]:
        """读取某指标非仿真数据（按 ts 升序）。"""
        rows = self.reading_repo.query(
            metric=metric, since=iso_utc(since), until=iso_utc(until)
        )
        return [row for row in rows if row.quality in _NON_SIMULATED]

    def _value(self, row: Any) -> float:
        return float(row.value)

    def _detect_slope(
        self, rule: dict[str, Any], metric: str, now: datetime
    ) -> dict[str, Any] | None:
        hours = int(rule.get("window_h", 24))
        since = now - timedelta(hours=hours)
        rows = self._readings(metric, since, now)
        if len(rows) < 2:
            return None
        threshold = float(rule.get("params", {}).get("threshold", 2.0))
        first, last = self._value(rows[0]), self._value(rows[-1])
        delta = last - first
        if delta <= threshold:
            return None
        return self._build(rule, metric, last, round(delta, 2), now)

    def _detect_monotonic_drop(
        self, rule: dict[str, Any], metric: str, now: datetime
    ) -> dict[str, Any] | None:
        days = int(rule.get("window_days", 3))
        since = now - timedelta(days=days)
        rows = self._readings(metric, since, now)
        params = rule.get("params", {})
        min_points = int(params.get("min_points", 3))
        total_drop = float(params.get("total_drop", 0.05))
        if len(rows) < min_points:
            return None
        values = [self._value(row) for row in rows]
        # 连续单向下降：相邻差值均 <= 0
        if not all(b <= a for a, b in zip(values, values[1:])):
            return None
        delta = values[0] - values[-1]
        if delta <= total_drop:
            return None
        return self._build(rule, metric, values[-1], round(delta, 3), now)

    def _detect_mean_deviation(
        self, rule: dict[str, Any], metric: str, now: datetime
    ) -> dict[str, Any] | None:
        days = int(rule.get("window_days", 7))
        since = now - timedelta(days=days)
        rows = self._readings(metric, since, now)
        params = rule.get("params", {})
        min_points = int(params.get("min_points", 4))
        threshold = float(params.get("threshold", 1.5))
        if len(rows) < min_points:
            return None
        values = [self._value(row) for row in rows]
        mean = sum(values) / len(values)
        # 最新连续两点都偏离均值视为波动
        recent = values[-2:]
        if len(recent) < 2 or not all(abs(v - mean) > threshold for v in recent):
            return None
        delta = round(abs(values[-1] - mean), 2)
        return self._build(rule, metric, values[-1], delta, now)

    def _detect_spike(
        self, rule: dict[str, Any], metric: str, now: datetime
    ) -> dict[str, Any] | None:
        hours = int(rule.get("window_h", 24))
        since = now - timedelta(hours=hours)
        rows = self._readings(metric, since, now)
        if len(rows) < 2:
            return None
        params = rule.get("params", {})
        factor = float(params.get("factor", 2.0))
        min_abs = float(params.get("min_abs", 0.02))
        prev, last = self._value(rows[-2]), self._value(rows[-1])
        delta = last - prev
        if prev > 0 and last >= prev * factor:
            return self._build(rule, metric, last, round(delta, 3), now)
        if delta >= min_abs and last >= min_abs:
            return self._build(rule, metric, last, round(delta, 3), now)
        return None

    def _build(
        self, rule: dict[str, Any], metric: str, value: float, delta: float, now: datetime
    ) -> dict[str, Any]:
        message = rule.get("message", "{metric} 出现异常 {delta}")
        label = _metric_label(metric, self.owner_id)
        return {
            "code": rule.get("code", "ANOMALY"),
            "name": rule.get("name", "异常"),
            "kind": "ANOMALY",
            "level": rule.get("severity", "WARN"),
            "metric": metric,
            "value": value,
            "delta": delta,
            "detectedAt": iso_utc(now),
            "message": message.format(metric=label, delta=delta),
        }

    def detect(self, hours: int = 168) -> list[dict[str, Any]]:
        """执行全部规则，按 (code, metric) 窗口内去重。"""
        now = datetime.now(UTC)
        results: dict[tuple[str, str], dict[str, Any]] = {}
        for rule in self._rules():
            method = rule.get("method", "")
            metric = rule.get("metric", "")
            if not metric:
                continue
            triggered: dict[str, Any] | None = None
            if method == "SLOPE":
                triggered = self._detect_slope(rule, metric, now)
            elif method == "MONOTONIC_DROP":
                triggered = self._detect_monotonic_drop(rule, metric, now)
            elif method == "MEAN_DEVIATION":
                triggered = self._detect_mean_deviation(rule, metric, now)
            elif method == "SPIKE":
                triggered = self._detect_spike(rule, metric, now)
                if triggered is None:
                    alt = rule.get("metric_alt")
                    if alt:
                        triggered = self._detect_spike(rule, alt, now)
            if triggered:
                results[(triggered["code"], triggered["metric"])] = triggered
        items = list(results.values())
        # 窗口参数仅用于语义表达，detect 返回全部命中规则
        return items


__all__ = ["AnomalyDetector"]
