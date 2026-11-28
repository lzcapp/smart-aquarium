"""维护任务 CRUD、打卡、时间线与一次性记录接口。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.middleware.errors import BadRequestError, NotFoundError
from app.schemas.common import ok
from app.schemas.maintenance import (
    CheckInPayload,
    MaintenanceCreate,
    MaintenanceRecordCreate,
    MaintenanceUpdate,
)
from app.services.maintenance_service import MaintenanceService

router = APIRouter()


# 静态路径必须声明在动态 /{item_id} 之前，否则会被当作 item_id 解析导致 422。
@router.get("/maintenance", summary="维护任务列表", tags=["维护中心"])
def list_maintenance(view: str = "pending", db: Session = Depends(get_db)) -> dict:
    """按视图查询维护任务。"""
    if view not in ("pending", "all"):
        raise BadRequestError("view 参数仅支持 pending 或 all")
    return ok(MaintenanceService(db).list(view))


@router.get("/maintenance/timeline", summary="维护时间线", tags=["维护中心"])
def maintenance_timeline(
    from_: str | None = Query(default=None, alias="from"),
    to: str | None = None,
    type: str | None = None,
    limit: int = Query(default=50, ge=1, le=500),
    db: Session = Depends(get_db),
) -> dict:
    """倒序维护时间线（可筛选日期范围/类型）。"""
    return ok(MaintenanceService(db).timeline(from_, to, type, limit))


@router.post(
    "/maintenance/records",
    summary="一次性维护记录",
    tags=["维护中心"],
    status_code=status.HTTP_201_CREATED,
)
def create_maintenance_record(
    payload: MaintenanceRecordCreate, db: Session = Depends(get_db)
) -> dict:
    """新增一次性维护记录（换水/换棉/加鱼/加水草/修剪/用药等）。"""
    return ok(MaintenanceService(db).create_record(payload))


@router.post(
    "/maintenance",
    summary="新增维护任务",
    tags=["维护中心"],
    status_code=status.HTTP_201_CREATED,
)
def create_maintenance(payload: MaintenanceCreate, db: Session = Depends(get_db)) -> dict:
    """新增周期性维护任务。"""
    return ok(MaintenanceService(db).create(payload))


@router.get("/maintenance/{item_id}", summary="维护任务详情", tags=["维护中心"])
def get_maintenance(item_id: int, db: Session = Depends(get_db)) -> dict:
    """查询单条任务。"""
    item = MaintenanceService(db).get(item_id)
    if item is None:
        raise NotFoundError("维护任务不存在")
    return ok(item)


@router.put("/maintenance/{item_id}", summary="编辑维护任务", tags=["维护中心"])
def update_maintenance(
    item_id: int, payload: MaintenanceUpdate, db: Session = Depends(get_db)
) -> dict:
    """编辑维护任务。"""
    item = MaintenanceService(db).update(item_id, payload)
    if item is None:
        raise NotFoundError("维护任务不存在")
    return ok(item)


@router.delete("/maintenance/{item_id}", summary="删除维护任务", tags=["维护中心"])
def delete_maintenance(item_id: int, db: Session = Depends(get_db)) -> dict:
    """删除维护任务。"""
    if not MaintenanceService(db).delete(item_id):
        raise NotFoundError("维护任务不存在")
    return ok({"deleted": True})


@router.post("/maintenance/{item_id}/check-in", summary="一键打卡", tags=["维护中心"])
def check_in(item_id: int, payload: CheckInPayload, db: Session = Depends(get_db)) -> dict:
    """打卡并顺延下次到期日；加鱼/加水草时联动生物档案。"""
    return ok(MaintenanceService(db).check_in(item_id, payload))
