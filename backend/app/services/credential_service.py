"""账户凭证加密服务：Fernet 主密钥来自 .env，密文入库、明文不回显。"""

from __future__ import annotations

import json
from typing import Any

from cryptography.fernet import Fernet, InvalidToken

from app.config import get_settings
from app.repositories.user_credential_repo import UserCredentialRepo
from app.utils.redact import redact_detail


class MissingMasterKeyError(Exception):
    """主密钥缺失或非法（错误码 6003）。"""


def _fernet() -> Fernet:
    """用 .env 的 CREDENTIAL_MASTER_KEY 构造 Fernet。"""
    key = get_settings().credential_master_key.strip()
    if not key:
        raise MissingMasterKeyError("凭证主密钥未配置（CREDENTIAL_MASTER_KEY）")
    encoded = key.encode("utf-8")
    try:
        return Fernet(encoded)
    except (ValueError, TypeError) as exc:
        raise MissingMasterKeyError("凭证主密钥格式非法") from exc


def encrypt_payload(payload: dict[str, Any]) -> str:
    """把凭证字典加密为 Fernet 密文字符串。"""
    raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    return _fernet().encrypt(raw).decode("utf-8")


def decrypt_payload(ciphertext: str) -> dict[str, Any]:
    """解密凭证；失败返回空字典，绝不外抛异常细节。"""
    try:
        raw = _fernet().decrypt(ciphertext.encode("utf-8"))
        value = json.loads(raw.decode("utf-8"))
        return value if isinstance(value, dict) else {}
    except (InvalidToken, ValueError, TypeError):
        return {}


class CredentialService:
    """账户凭证读写门面。"""

    def __init__(self, repo: UserCredentialRepo) -> None:
        self.repo = repo

    def save(self, provider: str, fields: dict[str, Any]) -> list[str]:
        """加密保存凭证，返回已保存键名（非明文）。"""
        cleaned = {str(key): str(value).strip() for key, value in fields.items() if value is not None}
        saved_keys = sorted(key for key, value in cleaned.items() if value)
        # 空值键一并清除：存整体字典，读取时按非空过滤
        ciphertext = encrypt_payload(cleaned)
        self.repo.upsert(
            provider,
            ciphertext=ciphertext,
            configured_keys=saved_keys,
            key_version=1,
        )
        return saved_keys

    def load(self, provider: str) -> dict[str, str]:
        """解密载入该账户凭证；无记录返回空字典。"""
        entity = self.repo.get(provider)
        if entity is None:
            return {}
        payload = decrypt_payload(entity.ciphertext)
        return {str(key): str(value) for key, value in payload.items() if str(value).strip()}

    def configured_keys(self, provider: str) -> list[str]:
        """只返回键名，供「已配置」展示。"""
        entity = self.repo.get(provider)
        return entity.configured_key_list() if entity else []

    def any_configured(self) -> bool:
        """当前账户是否配置了任意真实来源凭证。"""
        return any(entity.configured_key_list() for entity in self.repo.all())

    def mark_test(self, provider: str, ok: bool, detail: str = "") -> None:
        """记录测试结果（脱敏）。"""
        self.repo.mark_test(provider, ok, redact_detail(detail))


def load_credentials_for_user(owner_id: int) -> dict[str, str]:
    """从加密表载入指定账户的全部凭证为扁平字典（供适配器覆盖）。

    任何异常（密钥缺失 / 表不存在 / 密文损坏）都返回空字典，绝不外抛到路由层。
    """
    from app.db.base import SessionLocal

    db = SessionLocal()
    try:
        service = CredentialService(UserCredentialRepo(db, owner_id))
        merged: dict[str, str] = {}
        for provider in ("CLOUD", "LAN"):
            merged.update(service.load(provider))
        return merged
    except Exception:  # noqa: BLE001 - 凭证读取失败按未配置处理
        return {}
    finally:
        db.close()


__all__ = [
    "CredentialService",
    "MissingMasterKeyError",
    "decrypt_payload",
    "encrypt_payload",
    "load_credentials_for_user",
]
