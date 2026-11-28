"""分类目录常量：10 个系统分类 + 图标清单，仅作首次种子；运行时以表为准。"""

from __future__ import annotations

from typing import Any

DEFAULT_CATEGORIES: tuple[dict[str, Any], ...] = (
    {"key": "SOCKET", "label": "鱼缸插座", "icon_keys": ["power", "electrical_services"], "default_control_kind": "SWITCH", "sort_order": 0},
    {"key": "TANK_SWITCH", "label": "鱼缸开关", "icon_keys": ["toggle_on", "power"], "default_control_kind": "SWITCH", "sort_order": 1},
    {"key": "LIGHT", "label": "鱼缸灯", "icon_keys": ["lightbulb", "wb_incandescent"], "default_control_kind": "SWITCH", "sort_order": 2},
    {"key": "HEATER", "label": "加热棒", "icon_keys": ["whatshot", "ac_unit"], "default_control_kind": "SWITCH", "sort_order": 3},
    {"key": "AERATOR", "label": "氧气泵", "icon_keys": ["air", "bubble_chart"], "default_control_kind": "SWITCH", "sort_order": 4},
    {"key": "FAN", "label": "风扇", "icon_keys": ["toys", "air"], "default_control_kind": "SWITCH", "sort_order": 5},
    {"key": "PUMP", "label": "水泵 / 过滤泵", "icon_keys": ["water", "opacity"], "default_control_kind": "LEVEL", "sort_order": 6},
    {"key": "FILTER", "label": "过滤器", "icon_keys": ["filter_alt"], "default_control_kind": "SWITCH", "sort_order": 7},
    {"key": "FILTER_LIFE", "label": "滤芯寿命", "icon_keys": ["filter_alt", "hourglass_empty"], "default_control_kind": "GAUGE", "sort_order": 8},
    {"key": "OTHER", "label": "其他", "icon_keys": ["power", "electrical_services"], "default_control_kind": "SWITCH", "sort_order": 9},
)

ICON_CATALOG: tuple[dict[str, str], ...] = (
    {"key": "power", "label": "电源"},
    {"key": "electrical_services", "label": "插座"},
    {"key": "toggle_on", "label": "开关"},
    {"key": "lightbulb", "label": "灯"},
    {"key": "whatshot", "label": "加热"},
    {"key": "air", "label": "增氧"},
    {"key": "toys", "label": "风扇"},
    {"key": "water", "label": "水泵"},
    {"key": "filter_alt", "label": "过滤"},
    {"key": "hourglass_empty", "label": "寿命"},
)


def command_map_defaults() -> dict[str, str]:
    """默认命令映射。"""
    return {"ON": "on", "OFF": "off", "SET_LEVEL": "set_level"}


__all__ = ["DEFAULT_CATEGORIES", "ICON_CATALOG", "command_map_defaults"]
