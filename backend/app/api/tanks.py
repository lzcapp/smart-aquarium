"""鱼缸接口（71–74）。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import get_db, get_owner_id
from app.middleware.errors import NotFoundError
from app.schemas.common import ok
from app.schemas.tank import TankCreate, TankUpdate
from app.services.tank_service import TankService

router = APIRouter()


@router.get("/tanks", summary="鱼缸列表", tags=["鱼缸"])
def list_tanks(db: Session = Depends(get_db), owner_id: int = Depends(get_owner_id)) -> dict:
    """列出全部鱼缸（默认缸在前）。"""
    return ok(TankService(db, owner_id=owner_id).list())


@router.post("/tanks", summary="新增鱼缸", tags=["鱼缸"], status_code=status.HTTP_201_CREATED)
def create_tank(
    payload: TankCreate, db: Session = Depends(get_db), owner_id: int = Depends(get_owner_id)
) -> dict:
    """新增鱼缸。"""
    return ok(TankService(db, owner_id=owner_id).create(payload))


@router.put("/tanks/{tank_id}", summary="编辑鱼缸", tags=["鱼缸"])
def update_tank(
    tank_id: int, payload: TankUpdate, db: Session = Depends(get_db), owner_id: int = Depends(get_owner_id)
) -> dict:
    """编辑鱼缸。"""
    item = TankService(db, owner_id=owner_id).update(tank_id, payload)
    if item is None:
        raise NotFoundError("鱼缸不存在")
    return ok(item)


@router.delete("/tanks/{tank_id}", summary="删除鱼缸", tags=["鱼缸"])
def delete_tank(tank_id: int, db: Session = Depends(get_db), owner_id: int = Depends(get_owner_id)) -> dict:
    """删除鱼缸（有事件时 409）。"""
    TankService(db, owner_id=owner_id).delete(tank_id)
    return ok({"deleted": True})


__all__ = ["router"]
