"""FastAPI 依赖注入入口：数据库会话、当前账户、账户级数据源管理器。"""

from __future__ import annotations

from collections.abc import Iterator

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.datasources.manager import DataSourceManager, get_manager
from app.db.base import get_db as _get_db
from app.middleware.auth import current_owner_id
from app.middleware.errors import UnauthorizedError
from app.models.user import User
from app.repositories.user_repo import UserRepo


def get_db() -> Iterator[Session]:
    """数据库会话依赖。"""
    yield from _get_db()


def get_current_user_id(request: Request) -> int:
    """从认证中间件注入的 request.state 读取当前账户 id。"""
    user_id = getattr(request.state, "user_id", None)
    if user_id is None:
        # 非 HTTP 直接调用（如内部任务）回退到 ContextVar，默认 bootstrap=1。
        user_id = current_owner_id.get()
    return int(user_id)


def get_current_user(
    request: Request, db: Session = Depends(get_db)
) -> User:
    """当前登录账户对象；令牌由 AuthMiddleware 校验。"""
    user_id = get_current_user_id(request)
    user = UserRepo(db).get(user_id)
    if user is None or not bool(user.is_active):
        raise UnauthorizedError("未认证或账户已停用")
    return user


def get_owner_id(request: Request) -> int:
    """当前账户 id（供仓储/服务构造使用）。"""
    return get_current_user_id(request)


def get_manager_dep(request: Request) -> DataSourceManager:
    """账户级数据源管理器依赖，杜绝跨账户串号。"""
    return get_manager(get_current_user_id(request))


def get_settings_dep() -> Settings:
    """配置依赖。"""
    return get_settings()


__all__ = [
    "get_current_user",
    "get_current_user_id",
    "get_db",
    "get_manager_dep",
    "get_owner_id",
    "get_settings_dep",
]
