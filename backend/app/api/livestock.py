"""生物事件接口（75–78, 86）。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_db, get_owner_id
from app.middleware.errors import NotFoundError
from app.schemas.common import ok
from app.schemas.livestock_event import LivestockEventCreate, LivestockEventUpdate
from app.services.livestock_service import LivestockService

router = APIRouter()


@router.get("/livestock-events", summary="生物事件列表", tags=["生物事件"])
def list_events(
    type: str | None = None,
    species: str | None = None,
    from_: str | None = Query(default=None, alias="from"),
    to: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    cursor: str | None = None,
    db: Session = Depends(get_db),
    owner_id: int = Depends(get_owner_id),
) -> dict:
    """查询生物事件（type/species/from/to/cursor）+ 统计。"""
    return ok(
        LivestockService(db, owner_id=owner_id).list(type, species, from_, to, limit, cursor)
    )


@router.get("/livestock-events/stats", summary="按物种统计", tags=["生物事件"])
def event_stats(
    from_: str | None = Query(default=None, alias="from"),
    to: str | None = None,
    db: Session = Depends(get_db),
    owner_id: int = Depends(get_owner_id),
) -> dict:
    """按物种聚合加鱼数/平均体长。"""
    return ok(LivestockService(db, owner_id=owner_id).stats_by_species(from_, to))


@router.post(
    "/livestock-events",
    summary="新增生物事件",
    tags=["生物事件"],
    status_code=status.HTTP_201_CREATED,
)
def create_event(
    payload: LivestockEventCreate,
    db: Session = Depends(get_db),
    owner_id: int = Depends(get_owner_id),
) -> dict:
    """新增生物事件（ADD 自动联动档案；幂等）。"""
    return ok(LivestockService(db, owner_id=owner_id).create(payload))


@router.put("/livestock-events/{item_id}", summary="编辑生物事件", tags=["生物事件"])
def update_event(
    item_id: int,
    payload: LivestockEventUpdate,
    db: Session = Depends(get_db),
    owner_id: int = Depends(get_owner_id),
) -> dict:
    """编辑生物事件（不回滚档案）。"""
    item = LivestockService(db, owner_id=owner_id).update(item_id, payload)
    if item is None:
        raise NotFoundError("事件不存在")
    return ok(item)


@router.delete("/livestock-events/{item_id}", summary="删除生物事件", tags=["生物事件"])
def delete_event(
    item_id: int, db: Session = Depends(get_db), owner_id: int = Depends(get_owner_id)
) -> dict:
    """删除生物事件。"""
    LivestockService(db, owner_id=owner_id).delete(item_id)
    return ok({"deleted": True})


__all__ = ["router"]
