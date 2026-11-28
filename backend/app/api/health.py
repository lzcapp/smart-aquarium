"""健康检查接口（特殊：裸返回，不包信封）。"""

from __future__ import annotations

from fastapi import APIRouter

router = APIRouter()


@router.get("/health", summary="健康检查", tags=["系统"])
def health() -> dict[str, bool]:
    """返回进程存活标记。"""
    return {"ok": True}
