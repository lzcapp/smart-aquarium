"""指标绑定业务服务：CRUD、首选互斥、选项枚举与恢复默认。"""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.bindings.discovery import describe_binding_targets
from app.datasources.manager import DataSourceManager, get_manager
from app.middleware.auth import current_owner_id
from app.middleware.errors import ConflictError, NotFoundError
from app.metrics.registry import REGISTRY
from app.models.enums import SourceKind
from app.models.metric_binding import MetricBinding
from app.repositories.metric_binding_repo import MetricBindingRepo
from app.schemas.common import storage_dict
from app.schemas.metric import MetricBindingCreate, MetricBindingUpdate
from app.services.binding_seed import DEFAULT_BINDINGS
from app.utils.redact import redact_detail

_PROPERTY_LABEL: dict[str, str] = {
    "temperature": "温度",
    "temp": "温度",
    "humidity": "湿度",
    "relative_humidity": "相对湿度",
    "power": "功率",
    "powerW": "功率",
    "state": "开关状态",
    "WATER_TEMP": "鱼缸水温（仿真）",
    "PH": "pH（仿真）",
    "TDS": "TDS（仿真）",
    "AIR_TEMP": "环境温度（仿真）",
    "HUMIDITY": "湿度（仿真）",
    "OUTDOOR_TEMP": "室外温度（仿真）",
    "OUTDOOR_HUMIDITY": "室外湿度（仿真）",
    "MANUAL_VALUE": "手动录入值",
}


def binding_to_dict(row: MetricBinding) -> dict[str, Any]:
    """ORM 转 API 字典。"""
    definition = REGISTRY.get(row.semantic_key)
    return {
        "id": row.id,
        "semanticKey": row.semantic_key,
        "sourceKind": row.source_kind,
        "sourceDeviceId": row.source_device_id,
        "propertyKey": row.property_key,
        "label": row.label,
        "unit": row.unit,
        "scaleFactor": float(row.scale_factor),
        "offset": float(row.offset),
        "enabled": bool(row.enabled),
        "priority": int(row.priority),
        "isPrimary": bool(row.is_primary),
        "metricLabel": definition.label if definition else row.semantic_key,
        "group": definition.group if definition else None,
    }


class MetricBindingService:
    """指标绑定服务。"""

    def __init__(self, db: Session, manager: DataSourceManager | None = None) -> None:
        self.repo = MetricBindingRepo(db)
        self.manager = manager or get_manager()

    def list(self) -> dict[str, Any]:
        """查询全部绑定。"""
        return {"items": [binding_to_dict(row) for row in self.repo.list_bindings()]}

    def _check_duplicate(
        self,
        semantic_key: str,
        source_kind: str,
        source_device_id: str | None,
        property_key: str,
        exclude_id: int | None = None,
    ) -> None:
        """显式查重；重复返回 409。"""
        if self.repo.find_duplicate(semantic_key, source_kind, source_device_id, property_key, exclude_id):
            raise ConflictError("该来源属性已绑定到同一语义指标")

    def create(self, payload: MetricBindingCreate) -> dict[str, Any]:
        """新增绑定。"""
        data = storage_dict(payload)
        definition = REGISTRY.require(data["semantic_key"])
        data.setdefault("unit", definition.unit)
        self._check_duplicate(
            data["semantic_key"],
            data["source_kind"],
            data.get("source_device_id"),
            data["property_key"],
        )
        row = self.repo.create(data)
        if row.is_primary:
            self.repo.set_primary(row.id)
        self.manager.invalidate_bindings()
        return binding_to_dict(self.repo.get(row.id) or row)

    def update(self, binding_id: int, payload: MetricBindingUpdate) -> dict[str, Any]:
        """编辑绑定。"""
        row = self.repo.get(binding_id)
        if row is None:
            raise NotFoundError("指标绑定不存在")
        data = storage_dict(payload)
        semantic_key = data.get("semantic_key", row.semantic_key)
        source_kind = data.get("source_kind", row.source_kind)
        device_id = data.get("source_device_id", row.source_device_id)
        property_key = data.get("property_key", row.property_key)
        if data.get("semantic_key"):
            REGISTRY.require(semantic_key)
        self._check_duplicate(semantic_key, source_kind, device_id, property_key, binding_id)
        updated = self.repo.update(binding_id, data)
        if updated is None:  # pragma: no cover
            raise NotFoundError("指标绑定不存在")
        if data.get("is_primary"):
            self.repo.set_primary(binding_id)
        self.manager.invalidate_bindings()
        return binding_to_dict(self.repo.get(binding_id) or updated)

    def delete(self, binding_id: int) -> bool:
        """删除绑定。"""
        if not self.repo.delete(binding_id):
            raise NotFoundError("指标绑定不存在")
        self.manager.invalidate_bindings()
        return True

    def set_primary(self, binding_id: int) -> dict[str, Any]:
        """设为首选（同语义互斥）。"""
        row = self.repo.set_primary(binding_id)
        if row is None:
            raise NotFoundError("指标绑定不存在")
        self.manager.invalidate_bindings()
        return binding_to_dict(row)

    def options(self) -> dict[str, Any]:
        """级联下拉选项（v1.2）：无凭证返回空 sources，绝不列仿真虚拟设备。"""
        credential_configured: dict[str, bool] = {}
        for kind in (SourceKind.CLOUD, SourceKind.LAN):
            source = self.manager.sources.get(kind)
            try:
                credential_configured[kind.value] = bool(source.credential_configured()) if source else False
            except Exception:  # noqa: BLE001
                credential_configured[kind.value] = False
        return describe_binding_targets(
            self.manager, filter="metric", credential_configured=credential_configured
        )

    def reset(self) -> dict[str, Any]:
        """恢复默认仿真绑定。"""
        self.repo.reset_defaults([dict(item) for item in DEFAULT_BINDINGS])
        self.manager.invalidate_bindings()
        return self.list()


__all__ = ["MetricBindingService", "binding_to_dict", "redact_detail"]
