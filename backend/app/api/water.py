"""换水事件接口（79–82）。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_db, get_owner_id
from app.middleware.errors import NotFoundError
from app.schemas.common import ok
from app.schemas.water_change import WaterChangeCreate, WaterChangeUpdate
from app.services.water_service import WaterService

router = APIRouter()


@router.get("/water-changes", summary="换水事件列表", tags=["换水"])
def list_water_changes(
    type: str | None = None,
    from_: str | None = Query(default=None, alias="from"),
    to: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    cursor: str | None = None,
    db: Session = Depends(get_db),
    owner_id: int = Depends(get_owner_id),
) -> dict:
    """查询换水事件 + 统计（总量/次数）。"""
    return ok(WaterService(db, owner_id=owner_id).list(type, from_, to, limit, cursor))


@router.post(
    "/water-changes",
    summary="新增换水事件",
    tags=["换水"],
    status_code=status.HTTP_201_CREATED,
)
def create_water_change(
    payload: WaterChangeCreate,
    db: Session = Depends(get_db),
    owner_id: int = Depends(get_owner_id),
) -> dict:
    """新增换水事件（超缸容 2 倍需 confirmLargeVolume；幂等）。"""
    return ok(WaterService(db, owner_id=owner_id).create(payload))


@router.put("/water-changes/{item_id}", summary="编辑换水事件", tags=["换水"])
def update_water_change(
    item_id: int,
    payload: WaterChangeUpdate,
    db: Session = Depends(get_db),
    owner_id: int = Depends(get_owner_id),
) -> dict:
    """编辑换水事件。"""
    item = WaterService(db, owner_id=owner_id).update(item_id, payload)
    if item is None:
        raise NotFoundError("事件不存在")
    return ok(item)


@router.delete("/water-changes/{item_id}", summary="删除换水事件", tags=["换水"])
def delete_water_change(
    item_id: int, db: Session = Depends(get_db), owner_id: int = Depends(get_owner_id)
) -> dict:
    """删除换水事件。"""
    WaterService(db, owner_id=owner_id).delete(item_id)
    return ok({"deleted": True})


__all__ = ["router"]
