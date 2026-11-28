"""全局异常处理：统一错误信封、状态码映射与敏感信息过滤。"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.utils.redact import redact_detail, safe_message


class AppError(Exception):
    """业务异常基类。"""

    code: int = 5001
    http_status: int = 500

    def __init__(self, message: str = "操作失败") -> None:
        super().__init__(message)
        self.message = message

    def envelope(self) -> dict[str, Any]:
        """生成统一错误信封。"""
        return {
            "code": self.code,
            "data": None,
            "message": redact_detail(self.message) or "操作失败",
        }


class BadRequestError(AppError):
    """参数校验失败。"""

    code = 1001
    http_status = 400


class NotFoundError(AppError):
    """资源不存在。"""

    code = 2001
    http_status = 404


class ConflictError(AppError):
    """状态冲突。"""

    code = 3001
    http_status = 409


class ConfirmRequiredError(AppError):
    """需要二次确认（如换水量超缸容 2 倍，错误码 3002）。"""

    code = 3002
    http_status = 409


class DataSourceError(AppError):
    """数据源不可用（HTTP 503）。"""

    code = 4001
    http_status = 503


class UnauthorizedError(AppError):
    """未认证或登录过期（错误码 6001）。"""

    code = 6001
    http_status = 401


class CrossAccountError(AppError):
    """跨账户访问（404 语义，不泄露存在性；错误码 6002）。"""

    code = 6002
    http_status = 404


class MasterKeyError(AppError):
    """凭证主密钥缺失（错误码 6003）。"""

    code = 6003
    http_status = 500


class SensitiveDataFilter(logging.Filter):
    """日志过滤器：对日志文本中的凭证片段做脱敏。"""

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            record.msg = redact_detail(str(record.msg))
            if record.args:
                record.args = tuple(redact_detail(str(arg)) for arg in record.args)
        except Exception:  # noqa: BLE001 - 日志过滤失败不应影响业务
            record.msg = "[日志已脱敏]"
            record.args = ()
        return True


def install_log_filter() -> None:
    """把脱敏过滤器挂到根日志与 uvicorn 日志。"""
    root = logging.getLogger()
    for handler in root.handlers:
        if not any(isinstance(item, SensitiveDataFilter) for item in handler.filters):
            handler.addFilter(SensitiveDataFilter())
    for name in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        logger = logging.getLogger(name)
        for handler in logger.handlers:
            if not any(isinstance(item, SensitiveDataFilter) for item in handler.filters):
                handler.addFilter(SensitiveDataFilter())


def register_exception_handlers(app: FastAPI) -> None:
    """注册全部异常处理器。"""

    @app.exception_handler(AppError)
    async def _app_error_handler(request: Request, exc: AppError) -> JSONResponse:  # noqa: ARG001
        return JSONResponse(status_code=exc.http_status, content=exc.envelope())

    @app.exception_handler(RequestValidationError)
    async def _validation_handler(
        request: Request, exc: RequestValidationError  # noqa: ARG001
    ) -> JSONResponse:
        errors = exc.errors()
        first = errors[0] if errors else {}
        location = ".".join(str(item) for item in first.get("loc", [])[1:]) or "请求参数"
        return JSONResponse(
            status_code=400,
            content={
                "code": 1001,
                "data": None,
                "message": redact_detail(f"参数校验失败：{location}"),
            },
        )

    @app.exception_handler(StarletteHTTPException)
    async def _http_exception_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:  # noqa: ARG001
        if exc.status_code == 404:
            return JSONResponse(
                status_code=404,
                content={"code": 2001, "data": None, "message": "请求的资源不存在"},
            )
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "code": 1001 if exc.status_code < 500 else 5001,
                "data": None,
                "message": redact_detail(str(exc.detail)),
            },
        )

    @app.exception_handler(Exception)
    async def _unhandled_handler(request: Request, exc: Exception) -> JSONResponse:  # noqa: ARG001
        # 内部细节不对外暴露，仅返回脱敏后的简述
        return JSONResponse(
            status_code=500,
            content={
                "code": 5001,
                "data": None,
                "message": redact_detail(safe_message(exc)) or "服务器内部错误",
            },
        )


__all__ = [
    "AppError",
    "BadRequestError",
    "ConflictError",
    "ConfirmRequiredError",
    "CrossAccountError",
    "DataSourceError",
    "MasterKeyError",
    "NotFoundError",
    "UnauthorizedError",
    "SensitiveDataFilter",
    "install_log_filter",
    "register_exception_handlers",
]
