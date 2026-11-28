"""数据源状态、测试、模式切换、账户级凭证写入与手动刷新接口。"""

from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.api.deps import get_current_user_id, get_db, get_manager_dep
from app.datasources.manager import DataSourceManager, invalidate_manager
from app.middleware.errors import BadRequestError, MasterKeyError
from app.models.enums import SourceKind
from app.repositories.user_credential_repo import UserCredentialRepo
from app.schemas.common import ok
from app.schemas.datasource import CredentialPayload, ModePayload, TestPayload
from app.services.credential_service import (
    CredentialService,
    MissingMasterKeyError,
    load_credentials_for_user,
)

router = APIRouter()

# 凭证字段 → 规范键；仅允许白名单键写入加密表
_CLOUD_FIELD_MAP: dict[str, str] = {
    "userId": "MIJIA_USER_ID",
    "ssecurity": "MIJIA_SSECURITY",
    "deviceId": "MIJIA_DEVICE_ID",
    "serviceToken": "MIJIA_SERVICE_TOKEN",
    "user_id": "MIJIA_USER_ID",
    "device_id": "MIJIA_DEVICE_ID",
    "service_token": "MIJIA_SERVICE_TOKEN",
    "MIJIA_USER_ID": "MIJIA_USER_ID",
    "MIJIA_SSECURITY": "MIJIA_SSECURITY",
    "MIJIA_DEVICE_ID": "MIJIA_DEVICE_ID",
    "MIJIA_SERVICE_TOKEN": "MIJIA_SERVICE_TOKEN",
}
_LAN_FIELD_MAP: dict[str, str] = {
    "lanDevicesJson": "MIIO_DEVICES_JSON",
    "lan_devices_json": "MIIO_DEVICES_JSON",
    "MIIO_DEVICES_JSON": "MIIO_DEVICES_JSON",
}


def _normalize_fields(payload: CredentialPayload) -> tuple[str, dict[str, str]]:
    """按来源筛出允许写入的凭证字段，返回 (provider, 规范键字典)。"""
    if payload.kind not in (SourceKind.CLOUD, SourceKind.LAN):
        raise BadRequestError("仅云端或局域网数据源支持凭证配置")
    provider = payload.kind.value
    mapping = _CLOUD_FIELD_MAP if payload.kind == SourceKind.CLOUD else _LAN_FIELD_MAP
    result: dict[str, str] = {}
    for key, value in payload.fields.items():
        canonical = mapping.get(key)
        if canonical is None or value is None:
            continue
        result[canonical] = str(value).strip()
    if not result:
        raise BadRequestError("未提供有效的凭证字段")
    return provider, result


@router.get("/status", summary="数据源状态", tags=["数据源"])
def get_status(manager: DataSourceManager = Depends(get_manager_dep)) -> dict:
    """返回当前账户生效数据源状态（前端徽标轮询接口）。"""
    return ok(manager.status())


@router.get("/datasource/sources", summary="数据源列表", tags=["数据源"])
def list_sources(manager: DataSourceManager = Depends(get_manager_dep)) -> dict:
    """返回四种数据源的描述（无凭证值）。"""
    return ok({"sources": manager.status()["sources"]})


@router.post("/datasource/test", summary="测试连接", tags=["数据源"])
def test_connection(
    payload: TestPayload,
    request: Request,
    manager: DataSourceManager = Depends(get_manager_dep),
    db: Session = Depends(get_db),
) -> dict:
    """测试指定数据源连接，结果脱敏。"""
    result = manager.test_connection(payload.kind)
    credential_service = CredentialService(
        UserCredentialRepo(db, get_current_user_id(request))
    )
    credential_service.mark_test(payload.kind.value, bool(result.get("ok")), str(result.get("detail", "")))
    return ok(result)


@router.put("/datasource/mode", summary="切换模式", tags=["数据源"])
def set_mode(payload: ModePayload, manager: DataSourceManager = Depends(get_manager_dep)) -> dict:
    """热切换数据源模式。"""
    return ok(manager.set_mode(payload.mode))


@router.put("/datasource/credentials", summary="保存凭证", tags=["数据源"])
def save_credentials(
    payload: CredentialPayload,
    request: Request,
    db: Session = Depends(get_db),
) -> dict:
    """把凭证加密写入当前账户的 user_credentials；响应只含键名，绝不回显明文。"""
    provider, fields = _normalize_fields(payload)
    if "MIIO_DEVICES_JSON" in fields:
        raw = fields["MIIO_DEVICES_JSON"]
        if raw:
            try:
                parsed = json.loads(raw)
            except (ValueError, TypeError) as exc:
                raise BadRequestError("设备配置不是合法的 JSON 数组") from exc
            if not isinstance(parsed, list):
                raise BadRequestError("设备配置必须是 JSON 数组")
            fields["MIIO_DEVICES_JSON"] = json.dumps(parsed, ensure_ascii=False)
    owner_id = get_current_user_id(request)
    credential_service = CredentialService(UserCredentialRepo(db, owner_id))
    try:
        saved = credential_service.save(provider, fields)
    except MissingMasterKeyError as exc:
        raise MasterKeyError(str(exc)) from exc

    # 使该账户管理器失效，下次访问自动以新凭证重建
    invalidate_manager(owner_id)
    merged = load_credentials_for_user(owner_id)
    manager = DataSourceManager(owner_id=owner_id, credentials=merged)
    from app.datasources.manager import set_manager

    set_manager(manager, owner_id)
    status_data = manager.status()
    return ok(
        {
            "savedKeys": saved,
            "message": f"已加密保存 {len(saved)} 个配置项（仅当前账户可见），当前生效源：{status_data['activeSource']}",
        }
    )


@router.post("/datasource/refresh", summary="刷新状态", tags=["数据源"])
def refresh(manager: DataSourceManager = Depends(get_manager_dep)) -> dict:
    """强制重探并重载账户级凭证。"""
    merged = load_credentials_for_user(manager.owner_id)
    manager.set_credentials(merged)
    return ok(manager.reload_credentials())
