"""用户账户仓储：邮箱归一、无 owner 过滤（账户表本身）。"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.user import User
from app.utils.timeutil import iso_utc


class UserRepo:
    """用户账户数据访问。"""

    def __init__(self, db: Session) -> None:
        self.db = db

    def get(self, user_id: int) -> User | None:
        """按主键查询。"""
        return self.db.scalar(select(User).where(User.id == user_id))

    def get_by_email(self, email: str) -> User | None:
        """按小写归一邮箱查询。"""
        return self.db.scalar(select(User).where(User.email == email.strip().lower()))

    def list_all(self) -> list[User]:
        """全部账户（迁移与统计用途）。"""
        return list(self.db.scalars(select(User).order_by(User.id)).all())

    def count(self) -> int:
        """账户数量。"""
        return len(self.list_all())

    def create(
        self,
        *,
        email: str,
        display_name: str,
        password_hash: str,
        is_bootstrap: bool = False,
        must_change_password: bool = False,
    ) -> User:
        """创建账户。"""
        entity = User(
            email=email.strip().lower(),
            display_name=display_name.strip(),
            password_hash=password_hash,
            is_active=True,
            is_bootstrap=is_bootstrap,
            must_change_password=must_change_password,
            token_version=0,
            created_at=iso_utc(),
        )
        self.db.add(entity)
        self.db.commit()
        self.db.refresh(entity)
        return entity

    def touch_login(self, user_id: int) -> None:
        """记录最后登录时间。"""
        user = self.get(user_id)
        if user is not None:
            user.last_login_at = iso_utc()
            self.db.commit()

    def change_password(self, user_id: int, password_hash: str) -> None:
        """更新密码哈希并递增 token_version（使旧令牌失效）。"""
        user = self.get(user_id)
        if user is None:
            return
        user.password_hash = password_hash
        user.token_version = int(user.token_version) + 1
        user.must_change_password = False
        self.db.commit()
        self.db.refresh(user)

    def clear_must_change(self, user_id: int) -> None:
        """清除强制改密标记。"""
        user = self.get(user_id)
        if user is not None and user.must_change_password:
            user.must_change_password = False
            self.db.commit()

    def delete(self, user_id: int) -> bool:
        """删除账户。"""
        user = self.get(user_id)
        if user is None:
            return False
        self.db.delete(user)
        self.db.commit()
        return True
