"""全局业务枚举。

所有枚举继承 str + Enum，便于直接写入 SQLite 与 JSON 序列化。
"""

from __future__ import annotations

from enum import Enum


class SourceMode(str, Enum):
    """数据源运行模式。"""

    AUTO = "AUTO"
    CLOUD = "CLOUD"
    LAN = "LAN"
    MANUAL = "MANUAL"
    SIMULATION = "SIMULATION"


class SourceKind(str, Enum):
    """数据源类型。"""

    CLOUD = "CLOUD"
    LAN = "LAN"
    MANUAL = "MANUAL"
    SIMULATION = "SIMULATION"


class SourceHealth(str, Enum):
    """数据源健康状态。"""

    OK = "OK"
    DEGRADED = "DEGRADED"
    UNAVAILABLE = "UNAVAILABLE"


class MetricType(str, Enum):
    """指标类型。"""

    WATER_TEMP = "WATER_TEMP"
    AIR_TEMP = "AIR_TEMP"
    HUMIDITY = "HUMIDITY"
    PH = "PH"
    TDS = "TDS"
    POWER_W = "POWER_W"
    ENERGY_KWH = "ENERGY_KWH"
    INDOOR_TEMP = "INDOOR_TEMP"
    INDOOR_HUMIDITY = "INDOOR_HUMIDITY"
    OUTDOOR_TEMP = "OUTDOOR_TEMP"
    OUTDOOR_HUMIDITY = "OUTDOOR_HUMIDITY"
    FILTER_LIFE_PERCENT = "FILTER_LIFE_PERCENT"
    FILTER_REMAINING_HOURS = "FILTER_REMAINING_HOURS"
    NH3 = "NH3"
    NO2 = "NO2"


class DataQuality(str, Enum):
    """数据质量标识；DERIVED 表示由维护周期推算。"""

    REAL = "REAL"
    SIMULATED = "SIMULATED"
    MANUAL = "MANUAL"
    DERIVED = "DERIVED"


class CreatureCategory(str, Enum):
    """生物分类。"""

    FISH = "FISH"
    PLANT = "PLANT"
    SHRIMP = "SHRIMP"
    SNAIL = "SNAIL"
    OTHER = "OTHER"


class CreatureStatus(str, Enum):
    """生物状态。"""

    ACTIVE = "ACTIVE"
    SICK = "SICK"
    REMOVED = "REMOVED"
    DEAD = "DEAD"


class MaintenanceType(str, Enum):
    """维护任务类型（含一次性生物/设备事件）。"""

    FILTER_COTTON = "FILTER_COTTON"
    PRE_FILTER = "PRE_FILTER"
    MAIN_MEDIA = "MAIN_MEDIA"
    WATER_CHANGE = "WATER_CHANGE"
    FERTILIZE = "FERTILIZE"
    ADD_FISH = "ADD_FISH"
    ADD_PLANT = "ADD_PLANT"
    TRIM = "TRIM"
    EQUIPMENT = "EQUIPMENT"
    MEDICATION = "MEDICATION"
    REMOVE_FISH = "REMOVE_FISH"
    OTHER = "OTHER"


class MaintenanceStatus(str, Enum):
    """维护任务状态。"""

    PENDING = "PENDING"
    DONE = "DONE"
    OVERDUE = "OVERDUE"


class DeviceType(str, Enum):
    """设备类型。"""

    SMART_PLUG = "SMART_PLUG"
    THERMOMETER = "THERMOMETER"
    FAN = "FAN"
    LIGHT = "LIGHT"
    FILTER = "FILTER"


class DeviceCommand(str, Enum):
    """设备控制命令；SET_LEVEL 带 value，READ_GAUGE 只读。"""

    ON = "ON"
    OFF = "OFF"
    SET_LEVEL = "SET_LEVEL"
    READ_GAUGE = "READ_GAUGE"


METRIC_UNITS: dict[str, str] = {
    MetricType.WATER_TEMP.value: "°C",
    MetricType.AIR_TEMP.value: "°C",
    MetricType.HUMIDITY.value: "%",
    MetricType.PH.value: "",
    MetricType.TDS.value: "ppm",
    MetricType.POWER_W.value: "W",
    MetricType.ENERGY_KWH.value: "kWh",
    MetricType.INDOOR_TEMP.value: "°C",
    MetricType.INDOOR_HUMIDITY.value: "%",
    MetricType.OUTDOOR_TEMP.value: "°C",
    MetricType.OUTDOOR_HUMIDITY.value: "%",
    MetricType.FILTER_LIFE_PERCENT.value: "%",
    MetricType.FILTER_REMAINING_HOURS.value: "h",
    MetricType.NH3.value: "mg/L",
    MetricType.NO2.value: "mg/L",
}


MAINTENANCE_TYPE_LABEL: dict[str, str] = {
    MaintenanceType.FILTER_COTTON.value: "过滤棉",
    MaintenanceType.PRE_FILTER.value: "前置过滤",
    MaintenanceType.MAIN_MEDIA.value: "主桶滤材",
    MaintenanceType.WATER_CHANGE.value: "换水",
    MaintenanceType.FERTILIZE.value: "施肥",
    MaintenanceType.ADD_FISH.value: "加鱼",
    MaintenanceType.ADD_PLANT.value: "加水草",
    MaintenanceType.TRIM.value: "修剪水草",
    MaintenanceType.EQUIPMENT.value: "设备维护",
    MaintenanceType.MEDICATION.value: "用药治疗",
    MaintenanceType.REMOVE_FISH.value: "移出鱼只",
    MaintenanceType.OTHER.value: "其他",
}


class LivestockEventType(str, Enum):
    """生物生命周期事件类型。"""

    ADD = "ADD"
    REMOVE = "REMOVE"
    DEATH = "DEATH"
    TRANSFER = "TRANSFER"
    SICK = "SICK"
    RECOVER = "RECOVER"


class WaterEventType(str, Enum):
    """换水事件类型。"""

    CHANGE = "CHANGE"
    TOP_UP = "TOP_UP"


class WaterType(str, Enum):
    """换水水源类型。"""

    TAP = "TAP"
    RO = "RO"
    MINERAL = "MINERAL"
    AGED = "AGED"
    DEIONIZED = "DEIONIZED"
    OTHER = "OTHER"


LIVESTOCK_EVENT_LABEL: dict[str, str] = {
    LivestockEventType.ADD.value: "加鱼/加草",
    LivestockEventType.REMOVE.value: "移出",
    LivestockEventType.DEATH.value: "死亡",
    LivestockEventType.TRANSFER.value: "转移",
    LivestockEventType.SICK.value: "生病",
    LivestockEventType.RECOVER.value: "康复",
}

WATER_EVENT_LABEL: dict[str, str] = {
    WaterEventType.CHANGE.value: "换水",
    WaterEventType.TOP_UP.value: "加水",
}

WATER_TYPE_LABEL: dict[str, str] = {
    WaterType.TAP.value: "自来水",
    WaterType.RO.value: "纯水/RO",
    WaterType.MINERAL.value: "矿泉水",
    WaterType.AGED.value: "困水",
    WaterType.DEIONIZED.value: "去离子水",
    WaterType.OTHER.value: "其他",
}
