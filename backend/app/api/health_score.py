"""养缸健康分接口（编号 65）。"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_db, get_owner_id
from app.schemas.common import ok
from app.schemas.health_score import HealthScoreDTO
from app.services.health_score_service import HealthScoreService

router = APIRouter()


@router.get("/health-score", summary="养缸健康分", tags=["洞察"])
def get_health_score(
    db: Session = Depends(get_db), owner_id: int = Depends(get_owner_id)
) -> dict:
    """计算并返回健康分（0–100 + 评级 + 明细）；SIMULATED 不参与扣分。"""
    payload = HealthScoreService(db, owner_id=owner_id).evaluate()
    return ok(HealthScoreDTO.model_validate(payload).model_dump(by_alias=True))


__all__ = ["router"]
