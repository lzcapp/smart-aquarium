"""设备分类目录 API。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import get_db, get_owner_id
from app.middleware.errors import ConflictError, NotFoundError
from app.repositories.custom_switch_repo import SwitchCategoryRepo
from app.schemas.common import ok
from app.schemas.custom_switch import SwitchCategoryCreate
from app.schemas.custom_switch import SwitchCategoryDTO
from app.switches.catalog import ICON_CATALOG

router = APIRouter()


def _repo(db: Session = Depends(get_db), owner_id: int = Depends(get_owner_id)) -> SwitchCategoryRepo:
    return SwitchCategoryRepo(db, owner_id=owner_id)


def _dto(row) -> dict:
    import json

    return {
        "key": row.key,
        "label": row.label,
        "iconKeys": json.loads(row.icon_keys_json) if row.icon_keys_json else [],
        "defaultControlKind": row.default_control_kind,
        "sortOrder": row.sort_order,
        "enabled": bool(row.enabled),
        "isSystem": bool(row.is_system),
    }


@router.get("/switch-categories", summary="分类列表", tags=["设备分类"])
def list_categories(repo: SwitchCategoryRepo = Depends(_repo)) -> dict:
    """列出当前账户全部分类。"""
    return ok({"items": [_dto(row) for row in repo.ordered()], "icons": [dict(i) for i in ICON_CATALOG]})


@router.post(
    "/switch-categories",
    summary="新增分类",
    tags=["设备分类"],
    status_code=status.HTTP_201_CREATED,
)
def create_category(payload: SwitchCategoryCreate, repo: SwitchCategoryRepo = Depends(_repo)) -> dict:
    """新增 CUSTOM_* 分类。"""
    import json

    if repo.find(payload.key):
        raise ConflictError("分类 key 已存在")
    row = repo.create(
        {
            "key": payload.key,
            "label": payload.label,
            "icon_keys_json": json.dumps(payload.icon_keys, ensure_ascii=False),
            "default_control_kind": payload.default_control_kind,
            "sort_order": repo.count(),
            "enabled": True,
            "is_system": False,
        }
    )
    return ok(_dto(row))


@router.delete("/switch-categories/{key}", summary="删除分类", tags=["设备分类"])
def delete_category(key: str, repo: SwitchCategoryRepo = Depends(_repo), db: Session = Depends(get_db)) -> dict:
    """删除分类；系统分类或仍被使用返回 409。"""
    from app.repositories.custom_switch_repo import CustomSwitchRepo

    row = repo.find(key.upper())
    if row is None:
        raise NotFoundError("分类不存在")
    if row.is_system:
        raise ConflictError("系统分类不可删除")
    used = CustomSwitchRepo(db, owner_id=row.owner_id).count(category=row.key)
    if used:
        raise ConflictError("仍有开关使用该分类")
    db.delete(row)
    db.commit()
    return ok({"deleted": True})


__all__ = ["router"]
