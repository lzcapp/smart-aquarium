"""用户账户模型：id 即新的 owner_id，承载账户级数据隔离。"""

from __future__ import annotations

from sqlalchemy import Boolean, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.utils.timeutil import iso_utc


class User(Base):
    """登录账户；隔离边界 owner_id 等于本表主键。"""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    email: Mapped[str] = mapped_column(String(120), nullable=False, unique=True, index=True)
    display_name: Mapped[str] = mapped_column(String(80), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(120), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    is_bootstrap: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    must_change_password: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    token_version: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[str] = mapped_column(String(32), nullable=False, default=iso_utc)
    last_login_at: Mapped[str | None] = mapped_column(String(32), nullable=True)

    def to_dto(self) -> dict[str, object]:
        """转换为 UserDTO（绝不含 password_hash）。"""
        return {
            "id": self.id,
            "email": self.email,
            "display_name": self.display_name,
            "is_bootstrap": bool(self.is_bootstrap),
            "must_change_password": bool(self.must_change_password),
            "created_at": self.created_at,
        }
