"""仪表盘聚合接口。"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.schemas.common import ok
from app.services.dashboard_service import DashboardService

router = APIRouter()


@router.get("/dashboard/summary", summary="仪表盘聚合", tags=["仪表盘"])
def dashboard_summary(db: Session = Depends(get_db)) -> dict:
    """返回首页所需全部数据。"""
    return ok(DashboardService(db).summary())
