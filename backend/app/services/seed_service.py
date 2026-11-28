"""幂等预置数据：用户画像、维护任务、30 天仿真记录与演示设备。"""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.datasources.simulation import simulation_baseline_series
from app.models.enums import CreatureCategory, CreatureStatus, MaintenanceStatus, MaintenanceType, SourceKind
from app.repositories.creature_repo import CreatureRepo
from app.repositories.device_repo import DeviceRepo
from app.repositories.maintenance_repo import MaintenanceRepo
from app.repositories.reading_repo import ReadingRepo
from app.repositories.setting_repo import SettingRepo
from app.utils.timeutil import add_days, today_str

SEED_VERSION = "1"

_CREATURES = [
    ("宝莲灯", CreatureCategory.FISH, 6, 96, 18.0, "红蓝相间，状态活跃"),
    ("白云金丝", CreatureCategory.FISH, 2, 88, 12.0, "耐低温的小型鱼"),
    ("观背青鳉", CreatureCategory.FISH, 2, 75, 15.0, "水面活动频繁"),
    ("莫斯", CreatureCategory.PLANT, 3, 92, 25.0, "沉木附着，生长良好"),
    ("水榕", CreatureCategory.PLANT, 2, 70, 35.0, "弱光耐受"),
    ("蜈蚣草", CreatureCategory.PLANT, 4, 60, 8.0, "吸收硝酸盐"),
]

_MAINTENANCE = [
    ("清洗前置桶白棉", MaintenanceType.FILTER_COTTON, 14, -6, "水流变小时提前清洗"),
    ("更换主桶滤材", MaintenanceType.MAIN_MEDIA, 150, 42, "分批更换，避免硝化系统崩溃"),
    ("每周换水 1/3", MaintenanceType.WATER_CHANGE, 7, 0, "温差控制在 1°C 内"),
    ("添加液肥", MaintenanceType.FERTILIZE, 30, 12, "水草生长期每两周一次"),
]

_DEMO_DEVICES = [
    {
        "external_id": "sim-heater",
        "name": "加热棒插座",
        "type": "SMART_PLUG",
        "source_kind": SourceKind.SIMULATION.value,
        "config_ref": None,
        "enabled": True,
        "capabilities_json": '["ON","OFF"]',
    },
    {
        "external_id": "sim-filter",
        "name": "过滤泵插座",
        "type": "FILTER",
        "source_kind": SourceKind.SIMULATION.value,
        "config_ref": None,
        "enabled": True,
        "capabilities_json": '["ON","OFF"]',
    },
    {
        "external_id": "sim-light",
        "name": "缸灯",
        "type": "LIGHT",
        "source_kind": SourceKind.SIMULATION.value,
        "config_ref": None,
        "enabled": True,
        "capabilities_json": '["ON","OFF"]',
    },
]


def seed_database(db: Session, owner_id: int = 1) -> bool:
    """执行幂等初始化；返回 True 表示本次确实写入了预置数据。

    注意：SettingRepo 必须显式传入 owner_id。注册流程处于免认证路径，
    current_owner_id ContextVar 保持默认 1，若不显式传 owner_id 会读到
    bootstrap 账户的 seed_version 而误判「已种子」，导致新账户拿不到预置数据。
    """
    setting_repo = SettingRepo(db, owner_id=owner_id)
    if str(setting_repo.get("seed_version", "")) == SEED_VERSION:
        return False

    today = today_str()
    creature_repo = CreatureRepo(db, owner_id=owner_id)
    if creature_repo.count() == 0:
        for name, category, count, days_ago, price, note in _CREATURES:
            creature_repo.create(
                {
                    "name": name,
                    "category": category.value,
                    "count": count,
                    "added_on": add_days(today, -days_ago),
                    "status": CreatureStatus.ACTIVE.value,
                    "note": note,
                    "unit_price": price,
                }
            )

    maintenance_repo = MaintenanceRepo(db, owner_id=owner_id)
    if maintenance_repo.count() == 0:
        for title, task_type, interval_days, due_offset, note in _MAINTENANCE:
            next_due = add_days(today, due_offset)
            maintenance_repo.create(
                {
                    "title": title,
                    "type": task_type.value,
                    "interval_days": interval_days,
                    "last_done_on": add_days(next_due, -interval_days),
                    "next_due_on": next_due,
                    "status": MaintenanceStatus.OVERDUE.value if due_offset < 0 else MaintenanceStatus.PENDING.value,
                    "note": note,
                }
            )

    reading_repo = ReadingRepo(db, owner_id=owner_id)
    if reading_repo.count() == 0:
        reading_repo.bulk_upsert(simulation_baseline_series(days=30))

    device_repo = DeviceRepo(db, owner_id=owner_id)
    if device_repo.count() == 0:
        device_repo.upsert(_DEMO_DEVICES)

    setting_repo.set("seed_version", SEED_VERSION)
    return True
