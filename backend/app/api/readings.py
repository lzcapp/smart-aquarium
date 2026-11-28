"""指标记录查询、手动补录与删除接口。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.middleware.errors import BadRequestError
from app.metrics.registry import REGISTRY
from app.schemas.common import ok
from app.schemas.reading import ReadingCreate
from app.services.reading_service import ReadingService

router = APIRouter()


@router.get("/readings", summary="趋势查询", tags=["水质记录"])
def list_readings(
    metric: str | None = None,
    days: int = Query(default=7, ge=1, le=365),
    from_: str | None = Query(default=None, alias="from"),
    to: str | None = None,
    source: str | None = None,
    db: Session = Depends(get_db),
) -> dict:
    """查询多来源合并后的趋势数据。"""
    if metric and not REGISTRY.validate(metric):
        raise BadRequestError("无效的指标类型，请从指标字典中选择")
    if source and source.upper() not in {"CLOUD", "LAN", "MANUAL", "SIMULATION"}:
        raise BadRequestError("无效的数据源类型")
    return ok(
        ReadingService(db).trend(
            metric=metric.upper() if metric else None,
            days=days,
            from_ts=from_,
            to_ts=to,
            source=source.upper() if source else None,
        )
    )


@router.get("/readings/latest", summary="最新指标", tags=["水质记录"])
def latest_readings(
    metrics: str = "WATER_TEMP,PH,TDS",
    db: Session = Depends(get_db),
) -> dict:
    """查询若干指标的最新值。"""
    names = [item.strip() for item in metrics.split(",") if item.strip()]
    return ok(ReadingService(db).latest(names))


@router.post(
    "/readings",
    summary="手动补录",
    tags=["水质记录"],
    status_code=status.HTTP_201_CREATED,
)
def create_reading(payload: ReadingCreate, db: Session = Depends(get_db)) -> dict:
    """新增一条 MANUAL 记录。"""
    return ok(ReadingService(db).create_manual(payload))


@router.delete("/readings/{item_id}", summary="删除手动记录", tags=["水质记录"])
def delete_reading(item_id: int, db: Session = Depends(get_db)) -> dict:
    """删除记录；非 MANUAL 记录由服务层抛出 409。"""
    ReadingService(db).delete(item_id)
    return ok({"deleted": True})
