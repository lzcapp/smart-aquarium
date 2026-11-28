"""周报接口（编号 66）。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_db, get_owner_id
from app.schemas.common import ok
from app.schemas.report import WeeklyReportDTO
from app.services.weekly_report_service import WeeklyReportService

router = APIRouter()


@router.get("/reports/weekly", summary="每周报告", tags=["洞察"])
def get_weekly_report(
    offset: int = Query(default=0, ge=0, le=52, description="0=本周，1=上周…"),
    include_simulated: bool = Query(default=False, alias="includeSimulated"),
    db: Session = Depends(get_db),
    owner_id: int = Depends(get_owner_id),
) -> dict:
    """按自然周（周一 00:00 – 周日 23:59，Asia/Shanghai）动态聚合，不落库。"""
    payload = WeeklyReportService(db, owner_id=owner_id).report(
        offset=offset, include_simulated=include_simulated
    )
    return ok(WeeklyReportDTO.model_validate(payload).model_dump(by_alias=True))


__all__ = ["router"]
