"""仓储包：统一导出各实体仓储。"""

from app.repositories.base import BaseRepository
from app.repositories.creature_repo import CreatureRepo
from app.repositories.custom_switch_repo import CustomSwitchRepo, SwitchCategoryRepo
from app.repositories.device_repo import DeviceRepo
from app.repositories.livestock_event_repo import LivestockEventRepo
from app.repositories.maintenance_repo import MaintenanceRepo
from app.repositories.metric_binding_repo import MetricBindingRepo
from app.repositories.metric_definition_repo import MetricDefinitionRepo, MetricGroupRepo
from app.repositories.reading_repo import ReadingRepo
from app.repositories.setting_repo import SettingRepo
from app.repositories.tank_repo import TankRepo
from app.repositories.user_credential_repo import UserCredentialRepo
from app.repositories.user_repo import UserRepo
from app.repositories.water_change_repo import WaterChangeRepo

__all__ = [
    "BaseRepository",
    "CreatureRepo",
    "CustomSwitchRepo",
    "DeviceRepo",
    "LivestockEventRepo",
    "MaintenanceRepo",
    "MetricBindingRepo",
    "MetricDefinitionRepo",
    "MetricGroupRepo",
    "ReadingRepo",
    "SettingRepo",
    "SwitchCategoryRepo",
    "TankRepo",
    "UserCredentialRepo",
    "UserRepo",
    "WaterChangeRepo",
]
