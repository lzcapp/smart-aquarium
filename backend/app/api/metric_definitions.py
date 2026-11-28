"""配置驱动指标定义与分组 API（接口 49–54）。"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import get_db, get_owner_id
from app.schemas.common import ok
from app.services.metric_definition_service import MetricDefinitionService

router = APIRouter()


def _service(db: Session = Depends(get_db), owner_id: int = Depends(get_owner_id)) -> MetricDefinitionService:
    return MetricDefinitionService(db, owner_id=owner_id)


@router.get("/metric-definitions", summary="定义与分组", tags=["指标定义"])
def list_definitions(svc: MetricDefinitionService = Depends(_service)) -> dict:
    """列出账户的全部指标定义与分组。"""
    return ok(svc.list())


@router.post(
    "/metric-definitions",
    summary="新增指标定义",
    tags=["指标定义"],
    status_code=status.HTTP_201_CREATED,
)
def create_definition(payload: dict[str, Any], svc: MetricDefinitionService = Depends(_service)) -> dict:
    """新增自定义指标 key（CUSTOM_*）。"""
    return ok(svc.create(payload))


@router.put("/metric-definitions/{key}", summary="编辑指标定义", tags=["指标定义"])
def update_definition(key: str, payload: dict[str, Any], svc: MetricDefinitionService = Depends(_service)) -> dict:
    """编辑定义（系统定义保护）。"""
    return ok(svc.update(key, payload))


@router.delete("/metric-definitions/{key}", summary="删除指标定义", tags=["指标定义"])
def delete_definition(key: str, svc: MetricDefinitionService = Depends(_service)) -> dict:
    """删除自定义定义；系统定义返回 409。"""
    svc.delete(key)
    return ok({"deleted": True})


@router.post(
    "/metric-groups",
    summary="新增分组",
    tags=["指标定义"],
    status_code=status.HTTP_201_CREATED,
)
def create_group(payload: dict[str, Any], svc: MetricDefinitionService = Depends(_service)) -> dict:
    """新增自定义分组。"""
    return ok(svc.create_group(payload))


@router.delete("/metric-groups/{key}", summary="删除分组", tags=["指标定义"])
def delete_group(key: str, svc: MetricDefinitionService = Depends(_service)) -> dict:
    """删除空分组；系统分组返回 409。"""
    svc.delete_group(key)
    return ok({"deleted": True})


__all__ = ["router"]
