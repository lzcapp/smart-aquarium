"""账户级加密凭证表：Fernet 密文入库，明文只在内存短暂持有。"""

from __future__ import annotations

from sqlalchemy import Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.utils.timeutil import iso_utc


class UserCredential(Base):
    """每账户每来源一条加密凭证；configured_keys 只存键名数组。"""

    __tablename__ = "user_credentials"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    owner_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    provider: Mapped[str] = mapped_column(String(16), nullable=False)  # CLOUD / LAN
    key_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    ciphertext: Mapped[str] = mapped_column(Text, nullable=False)
    configured_keys: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    last_tested_at: Mapped[str | None] = mapped_column(String(32), nullable=True)
    last_error_redacted: Mapped[str | None] = mapped_column(Text, nullable=True)
    updated_at: Mapped[str] = mapped_column(String(32), nullable=False, default=iso_utc)

    def configured_key_list(self) -> list[str]:
        """解析已配置键名数组。"""
        import json

        try:
            value = json.loads(self.configured_keys)
            return [str(item) for item in value] if isinstance(value, list) else []
        except (ValueError, TypeError):
            return []
