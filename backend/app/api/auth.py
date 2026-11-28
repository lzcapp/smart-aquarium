"""认证接口：注册、登录、刷新、登出、账户信息、改密与 CSRF。"""

from __future__ import annotations

import secrets
from typing import Any

from fastapi import APIRouter, Depends, Request, Response, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.config import get_settings
from app.middleware.auth import (
    ACCESS_TOKEN_MINUTES,
    CSRF_COOKIE_NAME,
    REFRESH_COOKIE_PATH,
    REFRESH_TOKEN_DAYS,
    create_access_token,
    decode_token,
)
from app.middleware.errors import ConflictError, UnauthorizedError
from app.models.user import User
from app.schemas.auth import (
    AccessTokenDTO,
    AuthResultDTO,
    ChangePasswordPayload,
    LoginPayload,
    RegisterPayload,
    UserDTO,
)
from app.schemas.common import ok
from app.services.auth_service import AuthService, user_to_dto

router = APIRouter()


def _set_refresh_cookie(response: Response, token: str, secure: bool) -> None:
    """写入 refresh token httpOnly Cookie。"""
    response.set_cookie(
        key="refresh_token",
        value=token,
        httponly=True,
        secure=secure,
        samesite="lax",
        path=REFRESH_COOKIE_PATH,
        max_age=REFRESH_TOKEN_DAYS * 24 * 3600,
    )


def _clear_refresh_cookie(response: Response) -> None:
    """清除 refresh token Cookie。"""
    response.delete_cookie(key="refresh_token", path=REFRESH_COOKIE_PATH)


def _is_production() -> bool:
    """公网部署（非本机 host）时启用 Secure Cookie。"""
    return get_settings().api_host not in ("127.0.0.1", "localhost", "0.0.0.0")


@router.post("/auth/register", summary="注册", tags=["认证"], status_code=status.HTTP_201_CREATED)
def register(payload: RegisterPayload, response: Response, db: Session = Depends(get_db)) -> dict:
    """注册账户；首个注册者自动成为 bootstrap。"""
    settings = get_settings()
    if not settings.allow_registration:
        raise ConflictError("当前未开放注册")
    service = AuthService(db)
    user, access_token = service.register(payload.email, payload.password, payload.display_name)
    _set_refresh_cookie(response, service.make_refresh_token(user), _is_production())
    # 新账户 seeding 在首次进入业务页时按 owner 懒执行；此处仅返回账户信息
    return ok(
        AuthResultDTO(
            user=UserDTO(**user_to_dto(user)),
            access_token=access_token,
            must_change_password=bool(user.must_change_password),
        ).model_dump(by_alias=True)
    )


@router.post("/auth/login", summary="登录", tags=["认证"])
def login(payload: LoginPayload, response: Response, db: Session = Depends(get_db)) -> dict:
    """登录并下发双令牌。"""
    service = AuthService(db)
    user, access_token = service.login(payload.email, payload.password)
    _set_refresh_cookie(response, service.make_refresh_token(user), _is_production())
    return ok(
        AuthResultDTO(
            user=UserDTO(**user_to_dto(user)),
            access_token=access_token,
            must_change_password=bool(user.must_change_password),
        ).model_dump(by_alias=True)
    )


@router.post("/auth/refresh", summary="刷新令牌", tags=["认证"])
def refresh(request: Request, response: Response, db: Session = Depends(get_db)) -> dict:
    """用 httpOnly Cookie 中的 refresh token 静默换发 access token。"""
    token = request.cookies.get("refresh_token", "")
    if not token:
        raise UnauthorizedError("未提供刷新令牌")
    try:
        payload = decode_token(token, "refresh")
        user_id = int(payload["sub"])
        version = int(payload.get("ver", -1))
    except Exception as exc:  # noqa: BLE001
        raise UnauthorizedError("刷新令牌无效或已过期") from exc
    service = AuthService(db)
    access_token = service.refresh(user_id, version)
    user = service.get(user_id)
    _set_refresh_cookie(response, service.make_refresh_token(user), _is_production())
    return ok(AccessTokenDTO(access_token=access_token).model_dump(by_alias=True))


@router.post("/auth/logout", summary="登出", tags=["认证"])
def logout(response: Response) -> dict:
    """清除 refresh Cookie（access token 由前端内存清除）。"""
    _clear_refresh_cookie(response)
    return ok({"ok": True})


@router.get("/auth/me", summary="当前账户", tags=["认证"])
def me(user: User = Depends(get_current_user)) -> dict:
    """返回当前登录账户信息。"""
    return ok(UserDTO(**user_to_dto(user)).model_dump(by_alias=True))


@router.post("/auth/change-password", summary="修改密码", tags=["认证"])
def change_password(
    payload: ChangePasswordPayload,
    response: Response,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """改密后递增 token_version，使旧令牌失效并重新下发令牌。"""
    service = AuthService(db)
    service.change_password(user.id, payload.old_password, payload.new_password)
    updated = service.get(user.id)
    access_token = create_access_token(updated.id, int(updated.token_version))
    _set_refresh_cookie(response, service.make_refresh_token(updated), _is_production())
    return ok({"ok": True, "accessToken": access_token})


@router.get("/auth/csrf", summary="获取 CSRF 令牌", tags=["认证"])
def csrf(response: Response) -> dict:
    """下发 CSRF 令牌（非 httpOnly Cookie + 响应体，前端回传 X-CSRF-Token）。"""
    token = secrets.token_urlsafe(24)
    response.set_cookie(
        key=CSRF_COOKIE_NAME,
        value=token,
        httponly=False,
        secure=_is_production(),
        samesite="lax",
        path="/",
    )
    return ok({"csrfToken": token})


__all__ = ["router"]
