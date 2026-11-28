"""生物档案 CRUD 接口。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.middleware.errors import BadRequestError, NotFoundError
from app.models.enums import CreatureCategory, CreatureStatus
from app.schemas.common import ok
from app.schemas.creature import CreatureCreate, CreatureUpdate
from app.services.creature_service import CreatureService

router = APIRouter()


def _validate_filters(category: str | None, status_value: str | None) -> None:
    """校验查询参数枚举值。"""
    if category:
        try:
            CreatureCategory(category.upper())
        except ValueError as exc:
            raise BadRequestError("无效的分类参数") from exc
    if status_value:
        try:
            CreatureStatus(status_value.upper())
        except ValueError as exc:
            raise BadRequestError("无效的状态参数") from exc


@router.get("/creatures", summary="生物列表", tags=["生物档案"])
def list_creatures(
    category: str | None = None,
    status: str | None = None,
    db: Session = Depends(get_db),
) -> dict:
    """查询生物档案与统计。"""
    _validate_filters(category, status)
    return ok(CreatureService(db).list(category.upper() if category else None, status.upper() if status else None))


@router.get("/creatures/{item_id}", summary="生物详情", tags=["生物档案"])
def get_creature(item_id: int, db: Session = Depends(get_db)) -> dict:
    """查询单条档案。"""
    item = CreatureService(db).get(item_id)
    if item is None:
        raise NotFoundError("生物档案不存在")
    return ok(item)


@router.post(
    "/creatures",
    summary="新增生物",
    tags=["生物档案"],
    status_code=status.HTTP_201_CREATED,
)
def create_creature(payload: CreatureCreate, db: Session = Depends(get_db)) -> dict:
    """新增生物档案。"""
    return ok(CreatureService(db).create(payload))


@router.put("/creatures/{item_id}", summary="编辑生物", tags=["生物档案"])
def update_creature(item_id: int, payload: CreatureUpdate, db: Session = Depends(get_db)) -> dict:
    """编辑生物档案。"""
    item = CreatureService(db).update(item_id, payload)
    if item is None:
        raise NotFoundError("生物档案不存在")
    return ok(item)


@router.delete("/creatures/{item_id}", summary="删除生物", tags=["生物档案"])
def delete_creature(item_id: int, db: Session = Depends(get_db)) -> dict:
    """删除生物档案。"""
    if not CreatureService(db).delete(item_id):
        raise NotFoundError("生物档案不存在")
    return ok({"deleted": True})
