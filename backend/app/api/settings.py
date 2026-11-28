"""设置读写接口。"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.middleware.errors import BadRequestError
from app.repositories.setting_repo import SettingRepo
from app.schemas.common import ok, storage_dict
from app.schemas.setting import SettingsUpdate

router = APIRouter()


def _response(repo: SettingRepo) -> dict[str, Any]:
    """把存储快照转成 API camelCase 结构。"""
    data = repo.all_settings()
    return {
        "alertRules": data.get("alert_rules", {}),
        "sceneIds": data.get("scene_ids", []),
        "targetBand": data.get("target_temp_band", {}),
    }


@router.get("/settings", summary="读取设置", tags=["设置"])
def get_settings_api(db: Session = Depends(get_db)) -> dict:
    """读取全部设置。"""
    return ok(_response(SettingRepo(db)))


@router.put("/settings", summary="更新设置", tags=["设置"])
def update_settings(payload: SettingsUpdate, db: Session = Depends(get_db)) -> dict:
    """更新设置（部分字段）。"""
    repo = SettingRepo(db)
    data = storage_dict(payload)
    band = data.get("target_band")
    if isinstance(band, dict) and float(band.get("min", 23)) >= float(band.get("max", 24)):
        raise BadRequestError("目标水温下限必须小于上限")
    for key, value in data.items():
        repo.set(key, value)
    return ok(_response(repo))
