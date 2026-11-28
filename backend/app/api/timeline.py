"""统一时间线接口（83）。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_db, get_owner_id
from app.schemas.common import ok
from app.services.timeline_service import TimelineService

router = APIRouter()


@router.get("/timeline", summary="统一时间线", tags=["时间线"])
def get_timeline(
    from_: str | None = Query(default=None, alias="from"),
    to: str | None = None,
    types: str | None = Query(default=None, description="逗号分隔：livestock,water,maintenance,reading"),
    cursor: str | None = None,
    limit: int = Query(default=30, ge=1, le=100),
    db: Session = Depends(get_db),
    owner_id: int = Depends(get_owner_id),
) -> dict:
    """归并生物/换水/维护/读数事件，倒序游标分页。"""
    type_list = [item.strip() for item in types.split(",")] if types else None
    return ok(
        TimelineService(db, owner_id=owner_id).query(
            types=type_list, from_at=from_, to_at=to, cursor=cursor, limit=limit
        )
    )


__all__ = ["router"]
