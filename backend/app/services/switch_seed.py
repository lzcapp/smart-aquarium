"""种子：仅写入 10 个系统分类，绝不写任何仿真开关行（v1.2 硬性）。"""

from __future__ import annotations

import json

from sqlalchemy.orm import Session

from app.repositories.custom_switch_repo import SwitchCategoryRepo
from app.switches.catalog import DEFAULT_CATEGORIES


def seed_switch_categories(db: Session, owner_id: int = 1) -> int:
    """幂等种子系统分类；不覆盖用户改动。"""
    repo = SwitchCategoryRepo(db, owner_id=owner_id)
    items = [
        {
            "key": item["key"],
            "label": item["label"],
            "icon_keys_json": json.dumps(item["icon_keys"], ensure_ascii=False),
            "default_control_kind": item["default_control_kind"],
            "sort_order": item["sort_order"],
            "is_system": True,
        }
        for item in DEFAULT_CATEGORIES
    ]
    return repo.seed_if_missing(items)


__all__ = ["seed_switch_categories"]
