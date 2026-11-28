"""认证与账户隔离基础设施。

- bcrypt(rounds=12) 密码哈希、JWT HS256 双令牌。
- ContextVar ``current_owner_id`` 由认证中间件在每个请求开始时注入，
  仓储与 DataSourceManager 以此实现账户级隔离（实例属性、禁止默认写死 1 参与业务查询）。
- 未认证请求返回错误码 6001；跨账户按 id 访问由仓储过滤后返回 404（6002 语义）。
"""

from __future__ import annotations

from contextvars import ContextVar
from datetime import datetime, timedelta, timezone
from typing import Any

import bcrypt
import jwt
from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.types import ASGIApp

from app.config import Settings, get_settings
from app.db.base import SessionLocal

# 默认 1 仅供启动期 seed 与非请求上下文使用；业务请求一律由中间件覆盖为真实 user_id。
current_owner_id: ContextVar[int] = ContextVar("current_owner_id", default=1)

ACCESS_TOKEN_MINUTES = 15
REFRESH_TOKEN_DAYS = 30
REFRESH_COOKIE_PATH = "/api/auth/refresh"
CSRF_COOKIE_NAME = "aquarium_csrf"

# 免认证白名单：健康检查与认证接口。
PUBLIC_PATHS: frozenset[str] = frozenset(
    {
        "/api/health",
        "/api/auth/register",
        "/api/auth/login",
        "/api/auth/refresh",
        "/api/auth/csrf",
    }
)


def is_public_path(path: str) -> bool:
    """判断请求路径是否免认证。"""
    return path in PUBLIC_PATHS


def hash_password(password: str) -> str:
    """bcrypt(rounds=12) 生成密码哈希。"""
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds=12)).decode("utf-8")


def verify_password(password: str, hashed: str) -> bool:
    """校验密码是否匹配哈希；异常一律返回 False。"""
    try:
        return bcrypt.checkpw(password.encode("utf-8"), hashed.encode("utf-8"))
    except (ValueError, TypeError):
        return False


def _secret(settings: Settings | None = None) -> str:
    """获取 JWT 密钥；安全配置不可降级为空。"""
    value = (settings or get_settings()).jwt_secret
    if not value:
        raise RuntimeError("JWT_SECRET 未配置，服务拒绝以空密钥运行")
    return value


def create_access_token(user_id: int, token_version: int) -> str:
    """签发 access token（15 分钟），携带 token_version 便于改密失效。"""
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "typ": "access",
        "ver": token_version,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=ACCESS_TOKEN_MINUTES)).timestamp()),
    }
    return jwt.encode(payload, _secret(), algorithm="HS256")


def create_refresh_token(user_id: int, token_version: int) -> str:
    """签发 refresh token（30 天）。"""
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "typ": "refresh",
        "ver": token_version,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(days=REFRESH_TOKEN_DAYS)).timestamp()),
    }
    return jwt.encode(payload, _secret(), algorithm="HS256")


def decode_token(token: str, expected_type: str = "access") -> dict[str, Any]:
    """校验并解析令牌；类型不符或过期抛出 jwt.PyJWTError。"""
    payload = jwt.decode(token, _secret(), algorithms=["HS256"])
    if payload.get("typ") != expected_type:
        raise jwt.InvalidTokenError("令牌类型不匹配")
    return payload


def _bearer(request: Request) -> str | None:
    """从 Authorization 头提取 Bearer 令牌。"""
    header = request.headers.get("authorization", "")
    if header.lower().startswith("bearer "):
        return header[7:].strip()
    return None


def _unauthorized(message: str = "未认证或登录已过期") -> JSONResponse:
    """统一 401 信封，错误码 6001。"""
    return JSONResponse(
        status_code=401,
        content={"code": 6001, "data": None, "message": message},
    )


class AuthMiddleware(BaseHTTPMiddleware):
    """在每个 API 请求前注入当前账户，拒绝未认证访问。

    非 /api 路径（前端静态资源）直接放行；这样单进程托管与 SPA 回退不受影响。
    """

    def __init__(self, app: ASGIApp) -> None:
        super().__init__(app)

    async def dispatch(self, request: Request, call_next):  # type: ignore[no-untyped-def]
        path = request.url.path
        token = None
        if path.startswith("/api") and not is_public_path(path):
            token = _bearer(request)
            if not token:
                return _unauthorized()
            try:
                payload = decode_token(token, "access")
                user_id = int(payload["sub"])
                version = int(payload.get("ver", -1))
            except Exception:  # noqa: BLE001 - 任何令牌异常都视为未认证
                return _unauthorized()

            db = SessionLocal()
            try:
                from app.repositories.user_repo import UserRepo

                user = UserRepo(db).get(user_id)
                if user is None or not bool(user.is_active) or int(user.token_version) != version:
                    return _unauthorized()
            finally:
                db.close()

            request.state.user_id = user_id
            # 关键：在 call_next 之前设置，保证 ContextVar 传播到下游（含 threadpool 端点）。
            current_owner_id.set(user_id)
        return await call_next(request)


__all__ = [
    "ACCESS_TOKEN_MINUTES",
    "REFRESH_TOKEN_DAYS",
    "AuthMiddleware",
    "create_access_token",
    "create_refresh_token",
    "current_owner_id",
    "decode_token",
    "hash_password",
    "is_public_path",
    "verify_password",
]
