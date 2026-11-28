"""通用仓储基类：账户级 owner_id 过滤在此统一收口。

owner_id 为实例属性，由服务/API 注入当前登录账户 id；未显式注入时从
ContextVar 读取（默认 bootstrap=1），保证 seed 与内部任务仍可用。
"""

from __future__ import annotations

from typing import Any, Generic, TypeVar

from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from app.middleware.auth import current_owner_id
from app.utils.timeutil import iso_utc

T = TypeVar("T")


class BaseRepository(Generic[T]):
    """所有账户数据仓储的基类；禁止把 owner_id 写死为 1 参与业务查询。"""

    model: type[T] = None  # type: ignore[assignment]

    def __init__(self, db: Session, owner_id: int | None = None) -> None:
        self.db = db
        self.owner_id: int = int(owner_id) if owner_id is not None else int(current_owner_id.get())

    def get(self, item_id: int) -> T | None:
        """按主键查询，带 owner_id 过滤。"""
        return self.db.scalar(
            select(self.model).where(
                self.model.id == item_id,  # type: ignore[attr-defined]
                self.model.owner_id == self.owner_id,  # type: ignore[attr-defined]
            )
        )

    def list(self, *, limit: int | None = None, offset: int = 0, **filters: Any) -> list[T]:
        """按字段过滤查询；filter 值为 None 时忽略该条件。"""
        stmt = select(self.model).where(self.model.owner_id == self.owner_id)  # type: ignore[attr-defined]
        for key, value in filters.items():
            if value is None:
                continue
            column = getattr(self.model, key, None)
            if column is None:
                continue
            if isinstance(value, (list, tuple, set)):
                stmt = stmt.where(column.in_(list(value)))
            else:
                stmt = stmt.where(column == value)
        stmt = stmt.offset(offset)
        if limit is not None:
            stmt = stmt.limit(limit)
        return list(self.db.scalars(stmt).all())

    def create(self, data: dict[str, Any]) -> T:
        """新建实体并提交，强制 owner_id 为当前账户。"""
        payload = dict(data)
        payload["owner_id"] = self.owner_id
        if hasattr(self.model, "created_at"):
            payload.setdefault("created_at", iso_utc())
        if hasattr(self.model, "updated_at"):
            payload.setdefault("updated_at", iso_utc())
        entity = self.model(**payload)  # type: ignore[call-arg]
        self.db.add(entity)
        self.db.commit()
        self.db.refresh(entity)
        return entity

    def update(self, item_id: int, data: dict[str, Any]) -> T | None:
        """局部更新实体，不存在返回 None。"""
        entity = self.get(item_id)
        if entity is None:
            return None
        payload = dict(data)
        payload.pop("owner_id", None)
        payload.pop("id", None)
        for key, value in payload.items():
            if hasattr(entity, key):
                setattr(entity, key, value)
        if hasattr(entity, "updated_at"):
            entity.updated_at = iso_utc()  # type: ignore[attr-defined]
        self.db.commit()
        self.db.refresh(entity)
        return entity

    def delete(self, item_id: int) -> bool:
        """删除实体，返回是否命中。"""
        entity = self.get(item_id)
        if entity is None:
            return False
        self.db.delete(entity)
        self.db.commit()
        return True

    def delete_where(self, **filters: Any) -> int:
        """按条件批量删除，返回删除行数。"""
        stmt = delete(self.model).where(self.model.owner_id == self.owner_id)  # type: ignore[attr-defined]
        for key, value in filters.items():
            column = getattr(self.model, key, None)
            if column is not None:
                stmt = stmt.where(column == value)
        result = self.db.execute(stmt)
        self.db.commit()
        return int(result.rowcount or 0)

    def touch(self, item_id: int) -> None:
        """仅刷新 updated_at。"""
        self.db.execute(
            update(self.model)
            .where(
                self.model.id == item_id,  # type: ignore[attr-defined]
                self.model.owner_id == self.owner_id,  # type: ignore[attr-defined]
            )
            .values(updated_at=iso_utc())
        )
        self.db.commit()

    def count(self, **filters: Any) -> int:
        """统计满足条件的行数。"""
        stmt = select(self.model).where(self.model.owner_id == self.owner_id)  # type: ignore[attr-defined]
        for key, value in filters.items():
            if value is None:
                continue
            column = getattr(self.model, key, None)
            if column is not None:
                stmt = stmt.where(column == value)
        return len(self.db.scalars(stmt).all())
