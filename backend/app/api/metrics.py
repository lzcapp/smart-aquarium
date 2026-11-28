"""指标字典接口。"""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.deps import get_owner_id
from app.metrics.registry import dictionary
from app.schemas.common import ok
from app.schemas.metric import MetricDictionaryDTO

router = APIRouter()


@router.get("/metrics/dictionary", summary="指标字典", tags=["指标"])
def get_dictionary(owner_id: int = Depends(get_owner_id)) -> dict:
    """下发语义指标定义、分组与旧别名映射（camelCase，按账户）。"""
    payload = MetricDictionaryDTO.model_validate(dictionary(owner_id)).model_dump(by_alias=True)
    return ok(payload)
