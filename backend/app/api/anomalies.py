"""异常检测接口（编号 67–68）。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_db, get_owner_id
from app.schemas.anomaly import AnomalyDTO, AnomalyListDTO, AnomalyRecomputeDTO
from app.schemas.common import ok
from app.services.anomaly_detector import AnomalyDetector
from app.utils.timeutil import iso_utc

router = APIRouter()


@router.get("/anomalies", summary="异常列表", tags=["洞察"])
def list_anomalies(
    hours: int = Query(default=168, ge=1, le=24 * 30),
    db: Session = Depends(get_db),
    owner_id: int = Depends(get_owner_id),
) -> dict:
    """基于历史基线检测异常；SIMULATED 一律跳过。"""
    items = AnomalyDetector(db, owner_id=owner_id).detect(hours)
    return ok(AnomalyListDTO(items=[AnomalyDTO.model_validate(item) for item in items]).model_dump(by_alias=True))


@router.post("/anomalies/recompute", summary="强制重算异常", tags=["洞察"])
def recompute_anomalies(
    db: Session = Depends(get_db), owner_id: int = Depends(get_owner_id)
) -> dict:
    """强制重算异常（供设置变更后刷新）。"""
    items = AnomalyDetector(db, owner_id=owner_id).detect(168)
    payload = AnomalyRecomputeDTO(
        items=[AnomalyDTO.model_validate(item) for item in items],
        evaluated_at=iso_utc(),
    )
    return ok(payload.model_dump(by_alias=True))


__all__ = ["router"]
