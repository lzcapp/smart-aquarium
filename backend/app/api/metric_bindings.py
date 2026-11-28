"""指标绑定 CRUD 与默认恢复接口。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.schemas.common import ok
from app.schemas.metric import MetricBindingCreate, MetricBindingUpdate
from app.services.metric_binding_service import MetricBindingService

router = APIRouter()


@router.get("/metric-bindings", summary="绑定列表", tags=["指标绑定"])
def list_bindings(db: Session = Depends(get_db)) -> dict:
    """查询全部指标绑定。"""
    return ok(MetricBindingService(db).list())


@router.get("/metric-bindings/options", summary="绑定选项", tags=["指标绑定"])
def binding_options(db: Session = Depends(get_db)) -> dict:
    """查询来源 → 设备 → 属性级联选项（无凭证值）。"""
    return ok(MetricBindingService(db).options())


@router.post(
    "/metric-bindings",
    summary="新增绑定",
    tags=["指标绑定"],
    status_code=status.HTTP_201_CREATED,
)
def create_binding(payload: MetricBindingCreate, db: Session = Depends(get_db)) -> dict:
    """新增语义指标绑定。"""
    return ok(MetricBindingService(db).create(payload))


@router.put("/metric-bindings/{binding_id}", summary="编辑绑定", tags=["指标绑定"])
def update_binding(
    binding_id: int, payload: MetricBindingUpdate, db: Session = Depends(get_db)
) -> dict:
    """编辑已有绑定。"""
    return ok(MetricBindingService(db).update(binding_id, payload))


@router.delete("/metric-bindings/{binding_id}", summary="删除绑定", tags=["指标绑定"])
def delete_binding(binding_id: int, db: Session = Depends(get_db)) -> dict:
    """删除绑定。"""
    MetricBindingService(db).delete(binding_id)
    return ok({"deleted": True})


@router.post("/metric-bindings/{binding_id}/set-primary", summary="设为首选", tags=["指标绑定"])
def set_primary(binding_id: int, db: Session = Depends(get_db)) -> dict:
    """同语义指标内互斥设置首选。"""
    return ok(MetricBindingService(db).set_primary(binding_id))


@router.post("/metric-bindings/reset", summary="恢复默认绑定", tags=["指标绑定"])
def reset_bindings(db: Session = Depends(get_db)) -> dict:
    """恢复内置仿真默认绑定。"""
    return ok(MetricBindingService(db).reset())
