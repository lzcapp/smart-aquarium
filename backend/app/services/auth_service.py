"""认证业务逻辑：注册、登录、令牌刷新、改密与首个账户引导。"""

from __future__ import annotations

import secrets
from typing import Any

from sqlalchemy.orm import Session

from app.config import get_settings
from app.middleware.auth import (
    create_access_token,
    create_refresh_token,
    hash_password,
    verify_password,
)
from app.middleware.errors import BadRequestError, ConflictError, UnauthorizedError
from app.models.user import User
from app.repositories.user_repo import UserRepo


class AuthService:
    """账户认证服务。"""

    def __init__(self, db: Session) -> None:
        self.repo = UserRepo(db)

    def register(self, email: str, password: str, display_name: str) -> tuple[User, str]:
        """注册账户；首个注册者自动成为 bootstrap 承接历史数据。"""
        normalized = email.strip().lower()
        if self.repo.get_by_email(normalized) is not None:
            raise ConflictError("该邮箱已注册")
        is_first = self.repo.count() == 0
        user = self.repo.create(
            email=normalized,
            display_name=display_name,
            password_hash=hash_password(password),
            is_bootstrap=is_first,
            must_change_password=False,
        )
        # 新账户同样获得幂等预置数据（字典/分组/分类/默认绑定/演示生物），
        # 否则新账户的指标字典与开关目录为空，功能不可用。
        # 延迟导入避免 auth_service ↔ init_db 的模块循环依赖。
        from app.db.init_db import seed_for_owner

        seed_for_owner(self.repo.db, int(user.id))
        self.repo.db.commit()
        return user, create_access_token(user.id, int(user.token_version))

    def login(self, email: str, password: str) -> tuple[User, str]:
        """登录；失败统一返回「账号或密码错误」防枚举。"""
        user = self.repo.get_by_email(email.strip().lower())
        if user is None or not bool(user.is_active):
            raise UnauthorizedError("账号或密码错误")
        if not verify_password(password, user.password_hash):
            raise UnauthorizedError("账号或密码错误")
        self.repo.touch_login(user.id)
        return user, create_access_token(user.id, int(user.token_version))

    def refresh(self, user_id: int, version: int) -> str:
        """校验令牌版本后换发 access token。"""
        user = self.repo.get(user_id)
        if user is None or not bool(user.is_active) or int(user.token_version) != version:
            raise UnauthorizedError("刷新令牌已失效")
        return create_access_token(user.id, int(user.token_version))

    def change_password(self, user_id: int, old: str, new: str) -> None:
        """改密并递增 token_version，使旧令牌全部失效。"""
        user = self.repo.get(user_id)
        if user is None or not verify_password(old, user.password_hash):
            raise BadRequestError("原密码不正确")
        if verify_password(new, user.password_hash):
            raise BadRequestError("新密码不能与原密码相同")
        self.repo.change_password(user_id, hash_password(new))

    def get(self, user_id: int) -> User:
        """按 id 查询账户，不存在抛未认证。"""
        user = self.repo.get(user_id)
        if user is None:
            raise UnauthorizedError("账户不存在")
        return user

    def ensure_bootstrap(self) -> User:
        """启动时确保存在承接 owner_id=1 数据的 bootstrap 账户。"""
        existing = self.repo.list_all()
        if existing:
            for user in existing:
                if user.is_bootstrap:
                    return user
            return existing[0]

        settings = get_settings()
        email = settings.bootstrap_admin_email.strip().lower() or "admin@local"
        provided = settings.bootstrap_admin_password.strip()
        auto_password = provided or secrets.token_urlsafe(12)
        user = self.repo.create(
            email=email,
            display_name="本机管理员",
            password_hash=hash_password(auto_password),
            is_bootstrap=True,
            must_change_password=not bool(provided),
        )
        if not provided:
            print(
                f"[首次启动] 已创建默认账户 {email}，初始密码：{auto_password}（仅显示一次，请登录后立即修改）"
            )
        return user

    def make_refresh_token(self, user: User) -> str:
        """生成 refresh token。"""
        return create_refresh_token(user.id, int(user.token_version))


def user_to_dto(user: User) -> dict[str, Any]:
    """用户转 DTO 字典。"""
    return {
        "id": user.id,
        "email": user.email,
        "displayName": user.display_name,
        "isBootstrap": bool(user.is_bootstrap),
        "mustChangePassword": bool(user.must_change_password),
        "createdAt": user.created_at,
    }


__all__ = ["AuthService", "user_to_dto"]
