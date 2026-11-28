"""FastAPI 应用入口：生命周期、异常、静态资源与单进程启动。"""

from __future__ import annotations

from contextlib import asynccontextmanager
from collections.abc import AsyncIterator

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app import __version__
from app.api.router import api_router
from app.config import PROJECT_ROOT, ensure_security_keys, get_settings
from app.datasources.manager import get_manager
from app.db.init_db import init_db
from app.middleware.auth import AuthMiddleware
from app.middleware.errors import install_log_filter, register_exception_handlers

DIST_DIR = PROJECT_ROOT / "frontend" / "dist"


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """启动时建表 + seed + 后台探活；退出时清理任务。"""
    del app
    ensure_security_keys()
    init_db()
    manager = get_manager()
    manager.start_probe()
    try:
        yield
    finally:
        await manager.stop_probe()


def create_app() -> FastAPI:
    """应用工厂。"""
    settings = get_settings()
    origins = [item.strip() for item in settings.allowed_origins.split(",") if item.strip()]
    development = settings.api_host in ("127.0.0.1", "localhost", "0.0.0.0")
    # 本地开发/Vite 代理不产生跨域；若显式开放来源则严格按白名单放行
    application = FastAPI(
        title="智慧鱼缸系统 API",
        description="单用户本地部署 · 米家数据源接入与仿真降级",
        version=__version__,
        lifespan=lifespan,
        servers=[{"url": settings.public_base_url, "description": "公开基址"}] if settings.public_base_url else None,
    )
    application.add_middleware(
        CORSMiddleware,
        allow_origins=origins if origins else ["*"] if development else [],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    # 认证中间件：注入账户上下文、拒绝未认证 API 访问；静态资源放行
    application.add_middleware(AuthMiddleware)
    install_log_filter()
    register_exception_handlers(application)
    application.include_router(api_router)

    # 单进程一键启动：构建后的前端由后端直接托管，非 API 路径回退 index.html
    if DIST_DIR.exists() and (DIST_DIR / "index.html").is_file():

        @application.get("/{full_path:path}", include_in_schema=False)
        def spa_fallback(full_path: str) -> FileResponse:
            """SPA 静态资源与前端路由回退。"""
            if full_path == "api" or full_path.startswith("api/"):
                raise HTTPException(status_code=404, detail="接口不存在")
            candidate = (DIST_DIR / full_path).resolve()
            try:
                candidate.relative_to(DIST_DIR.resolve())
            except ValueError:
                return FileResponse(DIST_DIR / "index.html")
            if candidate.is_file():
                return FileResponse(candidate)
            return FileResponse(DIST_DIR / "index.html")

        application.mount("/", StaticFiles(directory=str(DIST_DIR), html=True), name="static")

    del settings
    return application


app = create_app()


if __name__ == "__main__":  # pragma: no cover - 直接运行入口
    import uvicorn

    config = get_settings()
    uvicorn.run(app, host=config.api_host, port=config.api_port, log_level=config.log_level.lower())
