"""默认指标绑定种子（幂等，独立于原 seed_version）。"""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.repositories.metric_binding_repo import MetricBindingRepo
from app.repositories.setting_repo import SettingRepo

BINDING_SEED_VERSION = "1"

DEFAULT_BINDINGS: tuple[dict[str, Any], ...] = (
    {"semantic_key": "WATER_TEMP", "source_kind": "SIMULATION", "source_device_id": None, "property_key": "WATER_TEMP", "is_primary": True, "priority": 100},
    {"semantic_key": "PH", "source_kind": "SIMULATION", "source_device_id": None, "property_key": "PH", "is_primary": True, "priority": 100},
    {"semantic_key": "TDS", "source_kind": "SIMULATION", "source_device_id": None, "property_key": "TDS", "is_primary": True, "priority": 100},
    {"semantic_key": "INDOOR_TEMP", "source_kind": "SIMULATION", "source_device_id": None, "property_key": "AIR_TEMP", "is_primary": True, "priority": 100},
    {"semantic_key": "INDOOR_HUMIDITY", "source_kind": "SIMULATION", "source_device_id": None, "property_key": "HUMIDITY", "is_primary": True, "priority": 100},
    {"semantic_key": "OUTDOOR_TEMP", "source_kind": "SIMULATION", "source_device_id": None, "property_key": "OUTDOOR_TEMP", "is_primary": True, "priority": 100},
    {"semantic_key": "OUTDOOR_HUMIDITY", "source_kind": "SIMULATION", "source_device_id": None, "property_key": "OUTDOOR_HUMIDITY", "is_primary": True, "priority": 100},
    {"semantic_key": "FILTER_LIFE_PERCENT", "source_kind": "SIMULATION", "source_device_id": None, "property_key": "FILTER_LIFE_PERCENT", "is_primary": True, "priority": 100},
    {"semantic_key": "FILTER_REMAINING_HOURS", "source_kind": "SIMULATION", "source_device_id": None, "property_key": "FILTER_REMAINING_HOURS", "is_primary": True, "priority": 100},
)


def seed_default_bindings(db: Session, owner_id: int = 1) -> bool:
    """表为空且版本未标记时写入默认绑定；返回是否写入（按账户隔离）。"""
    setting_repo = SettingRepo(db, owner_id=owner_id)
    if str(setting_repo.get("metric_binding_seed_version", "")) == BINDING_SEED_VERSION:
        return False
    repo = MetricBindingRepo(db, owner_id=owner_id)
    if repo.count() > 0:
        setting_repo.set("metric_binding_seed_version", BINDING_SEED_VERSION)
        return False
    repo.reset_defaults([dict(item) for item in DEFAULT_BINDINGS])
    setting_repo.set("metric_binding_seed_version", BINDING_SEED_VERSION)
    return True


__all__ = ["BINDING_SEED_VERSION", "DEFAULT_BINDINGS", "seed_default_bindings"]
