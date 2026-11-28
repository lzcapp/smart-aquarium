"""数据备份导出接口。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.middleware.errors import BadRequestError
from app.services.export_service import ExportService

router = APIRouter()


@router.get("/export", summary="导出数据", tags=["系统"])
def export_data(
    format: str = Query(default="json", pattern="^(json|csv)$"),
    db: Session = Depends(get_db),
) -> Response:
    """导出全量业务数据，不含任何凭证。"""
    service = ExportService(db)
    if format == "json":
        return Response(
            content=service.export_json(),
            media_type="application/json; charset=utf-8",
            headers={"Content-Disposition": 'attachment; filename="smart-aquarium-backup.json"'},
        )
    if format == "csv":
        return Response(
            content=service.export_csv(),
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": 'attachment; filename="smart-aquarium-backup.csv"'},
        )
    raise BadRequestError("format 仅支持 json 或 csv")
