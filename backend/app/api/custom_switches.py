"""自定义开关 REST API（含兼容别名）。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_db, get_manager_dep, get_owner_id
from app.schemas.common import ok
from app.schemas.custom_switch import (
    BatchCommandPayload,
    CustomSwitchCreate,
    CustomSwitchUpdate,
    ImportPayload,
    ReorderPayload,
    SwitchCommandPayload,
)
from app.services.custom_switch_service import CustomSwitchService

router = APIRouter()


def _service(db: Session = Depends(get_db), owner_id: int = Depends(get_owner_id)) -> CustomSwitchService:
    """构造账户隔离的开关服务。"""
    from app.datasources.manager import get_manager

    return CustomSwitchService(db, manager=get_manager(owner_id), owner_id=owner_id)


@router.get("/custom-switches", summary="开关列表", tags=["自定义开关"])
def list_switches(svc: CustomSwitchService = Depends(_service)) -> dict:
    """查询当前账户开关；无凭证返回空。"""
    return ok(svc.list())


@router.get("/custom-switches/catalog", summary="分类目录", tags=["自定义开关"])
def catalog(svc: CustomSwitchService = Depends(_service)) -> dict:
    """下发分类/图标/命令映射目录。"""
    return ok(svc.catalog())


@router.get("/custom-switches/options", summary="绑定选项", tags=["自定义开关"])
def options(svc: CustomSwitchService = Depends(_service)) -> dict:
    """来源→设备选项；无凭证返回空 sources。"""
    return ok(svc.options())


@router.post(
    "/custom-switches",
    summary="新增开关",
    tags=["自定义开关"],
    status_code=status.HTTP_201_CREATED,
)
def create_switch(payload: CustomSwitchCreate, svc: CustomSwitchService = Depends(_service)) -> dict:
    """新增自定义开关。"""
    return ok(svc.create(payload))


@router.post("/custom-switches/reorder", summary="排序", tags=["自定义开关"])
def reorder(payload: ReorderPayload, svc: CustomSwitchService = Depends(_service)) -> dict:
    """更新开关显示顺序。"""
    return ok(svc.reorder(payload.ids))


@router.post("/custom-switches/batch", summary="批量控制", tags=["自定义开关"])
def batch(payload: BatchCommandPayload, svc: CustomSwitchService = Depends(_service)) -> dict:
    """全开/全关；跳过 GAUGE。"""
    return ok(svc.batch(payload))


@router.post("/custom-switches/import", summary="导入设备", tags=["自定义开关"])
def import_devices(payload: ImportPayload, svc: CustomSwitchService = Depends(_service)) -> dict:
    """配置凭证后从已发现真实设备导入。"""
    return ok(svc.import_devices(payload))


@router.get("/custom-switches/{switch_id}/energy", summary="开关耗电", tags=["自定义开关"])
def energy(switch_id: int, days: int = Query(default=7, ge=1, le=90), svc: CustomSwitchService = Depends(_service)) -> dict:
    """近 N 日耗电。"""
    return ok(svc.energy(switch_id, days))


@router.post("/custom-switches/{switch_id}/command", summary="控制开关", tags=["自定义开关"])
def command(switch_id: int, payload: SwitchCommandPayload, svc: CustomSwitchService = Depends(_service)) -> dict:
    """下发控制；GAUGE 返回 1001。"""
    return ok(svc.command(switch_id, payload))


@router.put("/custom-switches/{switch_id}", summary="编辑开关", tags=["自定义开关"])
def update_switch(switch_id: int, payload: CustomSwitchUpdate, svc: CustomSwitchService = Depends(_service)) -> dict:
    """编辑开关。"""
    return ok(svc.update(switch_id, payload))


@router.delete("/custom-switches/{switch_id}", summary="删除开关", tags=["自定义开关"])
def delete_switch(switch_id: int, svc: CustomSwitchService = Depends(_service)) -> dict:
    """删除开关。"""
    svc.delete(switch_id)
    return ok({"deleted": True})


# 兼容别名：旧 /api/switches/* 指向同一处理函数（前端统一使用 /custom-switches）
@router.get("/switches", include_in_schema=False, tags=["自定义开关"])
def list_switches_alias(svc: CustomSwitchService = Depends(_service)) -> dict:
    """兼容旧路径。"""
    return ok(svc.list())


__all__ = ["router"]
