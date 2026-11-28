"""API 路由汇总：统一挂载到 /api 前缀。"""

from __future__ import annotations

from fastapi import APIRouter

from app.api import (
    anomalies,
    auth,
    creatures,
    custom_switches,
    dashboard,
    datasource,
    devices,
    export,
    health,
    health_score,
    livestock,
    maintenance,
    metric_bindings,
    metric_definitions,
    metrics,
    readings,
    reports,
    settings,
    switch_categories,
    tanks,
    timeline,
    water,
)

api_router = APIRouter(prefix="/api")
api_router.include_router(auth.router)
api_router.include_router(health.router)
api_router.include_router(datasource.router)
api_router.include_router(dashboard.router)
api_router.include_router(creatures.router)
api_router.include_router(maintenance.router)
api_router.include_router(readings.router)
api_router.include_router(devices.router)
api_router.include_router(settings.router)
api_router.include_router(export.router)
api_router.include_router(metrics.router)
api_router.include_router(metric_bindings.router)
api_router.include_router(metric_definitions.router)
api_router.include_router(custom_switches.router)
api_router.include_router(switch_categories.router)
api_router.include_router(health_score.router)
api_router.include_router(reports.router)
api_router.include_router(anomalies.router)
api_router.include_router(tanks.router)
api_router.include_router(livestock.router)
api_router.include_router(water.router)
api_router.include_router(timeline.router)

__all__ = ["api_router"]
