"""账户加密凭证仓储：按 (owner_id, provider) 唯一。"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.user_credential import UserCredential
from app.utils.timeutil import iso_utc


class UserCredentialRepo:
    """加密凭证数据访问。"""

    def __init__(self, db: Session, owner_id: int) -> None:
        self.db = db
        self.owner_id = owner_id

    def get(self, provider: str) -> UserCredential | None:
        """按来源查询当前账户凭证。"""
        return self.db.scalar(
            select(UserCredential).where(
                UserCredential.owner_id == self.owner_id,
                UserCredential.provider == provider,
            )
        )

    def all(self) -> list[UserCredential]:
        """当前账户全部来源凭证。"""
        return list(
            self.db.scalars(
                select(UserCredential).where(UserCredential.owner_id == self.owner_id)
            ).all()
        )

    def upsert(
        self,
        provider: str,
        *,
        ciphertext: str,
        configured_keys: list[str],
        key_version: int = 1,
    ) -> UserCredential:
        """新建或覆盖凭证行。"""
        import json

        entity = self.get(provider)
        if entity is None:
            entity = UserCredential(
                owner_id=self.owner_id,
                provider=provider,
                key_version=key_version,
                ciphertext=ciphertext,
                configured_keys=json.dumps(configured_keys, ensure_ascii=False),
                updated_at=iso_utc(),
            )
            self.db.add(entity)
        else:
            entity.ciphertext = ciphertext
            entity.configured_keys = json.dumps(configured_keys, ensure_ascii=False)
            entity.key_version = key_version
            entity.updated_at = iso_utc()
        self.db.commit()
        self.db.refresh(entity)
        return entity

    def mark_test(self, provider: str, ok: bool, error: str = "") -> None:
        """记录测试结果（错误需已脱敏）。"""
        entity = self.get(provider)
        if entity is None:
            return
        entity.last_tested_at = iso_utc()
        entity.last_error_redacted = "" if ok else error[:200]
        self.db.commit()

    def delete(self, provider: str) -> bool:
        """删除凭证。"""
        entity = self.get(provider)
        if entity is None:
            return False
        self.db.delete(entity)
        self.db.commit()
        return True

    def delete_all_for_owner(self, owner_id: int) -> int:
        """删除指定账户全部凭证（删除账户时级联清理）。"""
        rows = list(
            self.db.scalars(select(UserCredential).where(UserCredential.owner_id == owner_id)).all()
        )
        for row in rows:
            self.db.delete(row)
        self.db.commit()
        return len(rows)
