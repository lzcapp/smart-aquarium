"""自定义开关业务服务：CRUD、排序、档位控制、批量、目录与能量。

v1.2 硬性：无凭证时列表为空、options 为空；读不到状态显示 UNKNOWN，不填仿真值。
"""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any

from sqlalchemy.orm import Session

from app.bindings.discovery import describe_binding_targets
from app.datasources.base import CommandResult
from app.datasources.manager import DataSourceManager, get_manager
from app.middleware.auth import current_owner_id
from app.middleware.errors import BadRequestError, ConflictError, NotFoundError
from app.models.custom_switch import CustomSwitch
from app.models.enums import DataQuality, DeviceCommand, MetricType, SourceKind
from app.repositories.custom_switch_repo import CustomSwitchRepo, SwitchCategoryRepo
from app.schemas.common import storage_dict
from app.schemas.custom_switch import (
    BatchCommandPayload,
    CustomSwitchCreate,
    CustomSwitchDTO,
    CustomSwitchUpdate,
    ImportPayload,
    SwitchCommandPayload,
)
from app.services.credential_service import load_credentials_for_user
from app.switches.catalog import ICON_CATALOG, command_map_defaults
from app.utils.timeutil import UTC

_ALLOWED_COMMANDS = {"ON", "OFF", "SET_LEVEL"}


def _parse_options(row: CustomSwitch) -> list[dict[str, Any]]:
    """解析档位选项 JSON。"""
    if not row.options_json:
        return []
    try:
        value = json.loads(row.options_json)
        return [item for item in value if isinstance(item, dict)] if isinstance(value, list) else []
    except (ValueError, TypeError):
        return []


def _level_label(row: CustomSwitch, value: Any) -> str | None:
    """档位值 -> 显示名；兼容 int/float/str 三种入参（Pydantic 会把 2 转成 2.0）。"""
    for option in _parse_options(row):
        candidate = option.get("value")
        if candidate == value or str(candidate) == str(value):
            return str(option.get("label") or value)
        try:
            if float(candidate) == float(value):  # type: ignore[arg-type]
                return str(option.get("label") or value)
        except (ValueError, TypeError):
            continue
    return None


class CustomSwitchService:
    """自定义开关服务。"""

    def __init__(
        self,
        db: Session,
        manager: DataSourceManager | None = None,
        owner_id: int | None = None,
    ) -> None:
        self.db = db
        self.owner_id = int(owner_id) if owner_id is not None else int(current_owner_id.get())
        self.repo = CustomSwitchRepo(db, owner_id=self.owner_id)
        self.category_repo = SwitchCategoryRepo(db, owner_id=self.owner_id)
        self.manager = manager or get_manager(self.owner_id)

    def _to_dto(self, row: CustomSwitch, device_map: dict[str, dict[str, Any]] | None = None) -> CustomSwitchDTO:
        """ORM 转 DTO：状态回读失败显示 UNKNOWN，绝不填仿真值。"""
        device_map = device_map or {}
        device = device_map.get(row.external_id or "", {})
        state_value = device.get("state") or device.get("on")
        runtime_state: str | None = None
        if row.control_kind == "GAUGE":
            runtime_state = None
        elif isinstance(state_value, bool):
            runtime_state = "ON" if state_value else "OFF"
        elif isinstance(state_value, str):
            upper = state_value.upper()
            runtime_state = upper if upper in ("ON", "OFF") else "UNKNOWN"
        else:
            runtime_state = "UNKNOWN"

        current_value = row.current_value
        if row.control_kind == "GAUGE" and row.gauge_metric_key:
            # 复用指标侧寿命推导（DERIVED），不另起炉灶
            current_value = self._gauge_value(row.gauge_metric_key)

        options = _parse_options(row)
        label = _level_label(row, current_value) if current_value is not None else None
        if row.control_kind == "GAUGE" and current_value is not None:
            label = f"{current_value}{row.value_unit or ''}".strip()

        return CustomSwitchDTO(
            id=row.id,
            name=row.name,
            icon_key=row.icon_key,
            category=row.category,
            control_kind=row.control_kind,
            options_json=row.options_json,
            value_unit=row.value_unit,
            gauge_metric_key=row.gauge_metric_key,
            current_value=current_value,
            current_value_label=label,
            source_kind=SourceKind(row.source_kind) if row.source_kind in SourceKind._value2member_map_ else SourceKind.CLOUD,
            external_id=row.external_id,
            config_ref=row.config_ref,
            state_property=row.state_property,
            power_property=row.power_property,
            freshness_threshold_sec=row.freshness_threshold_sec,
            typical_power_w=float(row.typical_power_w),
            enabled=bool(row.enabled),
            sort_order=int(row.sort_order),
            note=row.note,
            runtime_state=runtime_state,
            online=bool(device.get("online", False)),
            power_w=float(device.get("powerW")) if isinstance(device.get("powerW"), (int, float)) else None,
            simulated=bool(device.get("simulated", False)),
            age_seconds=0,
            stale=False,
            source_label=row.source_kind,
            options=options,
        )

    def _gauge_value(self, key: str) -> float | None:
        """读取 GAUGE 绑定的语义指标值（寿命类走推导）。"""
        try:
            from app.services.derivation_service import derive_consumable_metrics
            from app.repositories.reading_repo import ReadingRepo

            if key in ("FILTER_LIFE_PERCENT", "FILTER_REMAINING_HOURS"):
                items = derive_consumable_metrics(
                    self.owner_id, key, ReadingRepo(self.db, owner_id=self.owner_id)
                )
                return float(items[-1].value) if items else None
            metric = MetricType(key)
            from datetime import timedelta

            now = datetime.now(UTC)
            items = self.manager.read_semantic_metric(key, now - timedelta(days=1), now)
            return float(items[-1].value) if items else None
        except Exception:  # noqa: BLE001
            return None

    def _device_map(self) -> dict[str, dict[str, Any]]:
        """读取真实设备状态映射（不回退仿真）。"""
        result: dict[str, dict[str, Any]] = {}
        try:
            if not load_credentials_for_user(self.owner_id):
                return result
            for device in self.manager.read_devices():
                if device.source == SourceKind.SIMULATION:
                    continue
                result[device.id] = {**device.properties, "online": device.online}
        except Exception:  # noqa: BLE001
            return result
        return result

    def list(self) -> dict[str, Any]:
        """列表：无凭证返回空；SIMULATION 占位默认过滤。"""
        if not load_credentials_for_user(self.owner_id):
            return {"items": [], "source": self.manager.active().kind.value, "total": 0}
        device_map = self._device_map()
        items = [self._to_dto(row, device_map) for row in self.repo.ordered()]
        return {"items": [item.model_dump(by_alias=True) for item in items], "source": self.manager.active().kind.value, "total": len(items)}

    def _validate_create(self, data: dict[str, Any], exclude_id: int | None = None) -> None:
        """重名 / 控制模式 / 档位校验。"""
        name = str(data.get("name", "")).strip()
        if self.repo.find_by_name(name, exclude_id):
            raise ConflictError("开关名称已存在")
        category = str(data.get("category", "OTHER")).upper()
        if self.category_repo.find(category) is None:
            raise BadRequestError("无效的设备分类")
        control_kind = str(data.get("control_kind", "SWITCH")).upper()
        if control_kind == "LEVEL":
            options = data.get("options_json")
            if not options:
                raise BadRequestError("档位模式必须提供 optionsJson")
            try:
                parsed = json.loads(str(options))
                if not isinstance(parsed, list) or not parsed:
                    raise ValueError
            except (ValueError, TypeError) as exc:
                raise BadRequestError("档位选项不是合法的 JSON 数组") from exc

    def create(self, payload: CustomSwitchCreate) -> dict[str, Any]:
        """新增开关（无凭证也允许先配置，但列表不展示）。"""
        data = storage_dict(payload)
        self._validate_create(data)
        data.setdefault("sort_order", self.repo.count())
        row = self.repo.create(data)
        return self._to_dto(row).model_dump(by_alias=True)

    def update(self, switch_id: int, payload: CustomSwitchUpdate) -> dict[str, Any]:
        """编辑开关。"""
        row = self.repo.get(switch_id)
        if row is None:
            raise NotFoundError("开关不存在")
        data = storage_dict(payload)
        if "name" in data:
            self._validate_create(data, exclude_id=switch_id)
        updated = self.repo.update(switch_id, data)
        if updated is None:  # pragma: no cover
            raise NotFoundError("开关不存在")
        return self._to_dto(updated).model_dump(by_alias=True)

    def delete(self, switch_id: int) -> bool:
        """删除开关。"""
        if not self.repo.delete(switch_id):
            raise NotFoundError("开关不存在")
        return True

    def reorder(self, ids: list[int]) -> dict[str, Any]:
        """批量重排；非法 id 直接 404。"""
        existing = {int(row.id) for row in self.repo.ordered()}
        for item_id in ids:
            if int(item_id) not in existing:
                raise NotFoundError("开关不存在")
        self.repo.reorder(ids)
        return self.list()

    def command(
        self, switch_id: int, payload: SwitchCommandPayload
    ) -> dict[str, Any]:
        """下发控制：SWITCH→ON/OFF；LEVEL→SET_LEVEL+value；GAUGE 拒绝。"""
        row = self.repo.get(switch_id)
        if row is None:
            raise NotFoundError("开关不存在")
        command = str(payload.command).upper()
        if command not in _ALLOWED_COMMANDS:
            raise BadRequestError("无效的控制命令")
        if row.control_kind == "GAUGE":
            raise BadRequestError("只读量表不支持控制指令")
        if command == "SET_LEVEL":
            if row.control_kind != "LEVEL":
                raise BadRequestError("该开关不支持档位控制")
            if payload.value is None:
                raise BadRequestError("档位控制缺少 value")
        else:
            if row.control_kind == "LEVEL":
                raise BadRequestError("档位开关请使用 SET_LEVEL 命令")

        # 经 command_map_json 映射实际命令；无凭证时仿真执行并标记 simulated=true
        command_map = {"ON": "ON", "OFF": "OFF", "SET_LEVEL": "SET_LEVEL"}
        if row.command_map_json:
            try:
                loaded = json.loads(row.command_map_json)
                if isinstance(loaded, dict):
                    command_map.update({str(k).upper(): str(v).upper() for k, v in loaded.items()})
            except (ValueError, TypeError):
                pass
        actual_command = command_map.get(command, command)

        if not load_credentials_for_user(self.owner_id):
            result = self.manager.sources[SourceKind.SIMULATION].control_device(
                row.external_id or f"switch-{row.id}",
                DeviceCommand(actual_command),
                payload.value,
            )
            # 无真实凭证：按设计「解析不到目标设备时回退仿真，返回 simulated=true, ok=true」。
            # 仿真源只认内置 4 个固定 id，用户自定义开关 id 不在其中，故此处显式置 ok=true。
            result.ok = True
            result.simulated = True
            result.message = "演示模式：已模拟执行，未控制真实设备"
            if payload.value is not None:
                result.actual_value = payload.value
            if row.control_kind == "LEVEL":
                row.current_value = str(payload.value)
                self.db.commit()
        else:
            result: CommandResult = self.manager.control_device(
                row.external_id or "", DeviceCommand(actual_command), payload.value
            )
            # 有凭证但目标不可达：属真实失败语义（ok=false、simulated=false、message 说明不可达），
            # 不再沿用仿真回退的「未知的仿真设备」文案，避免误导用户以为是演示。
            if not result.ok:
                result.simulated = False
                result.message = "设备不可达或控制失败，请检查设备在线状态与网络"
            if row.control_kind == "LEVEL" and result.ok:
                row.current_value = str(payload.value)
                self.db.commit()

        data = result.to_dict()
        data["levelLabel"] = _level_label(row, payload.value)
        data["mode"] = row.control_kind
        return data

    def batch(self, payload: BatchCommandPayload) -> dict[str, Any]:
        """批量控制；缺省=全部启用开关，跳过 GAUGE。"""
        rows = self.repo.ordered(enabled_only=True)
        if payload.ids:
            id_set = {int(item) for item in payload.ids}
            rows = [row for row in rows if int(row.id) in id_set]
        results: list[dict[str, Any]] = []
        succeeded = failed = 0
        for row in rows:
            if row.control_kind == "GAUGE":
                continue
            try:
                data = self.command(
                    int(row.id),
                    SwitchCommandPayload(command=payload.command, value=payload.value),
                )
                ok = bool(data.get("ok"))
                results.append(
                    {
                        "id": row.id,
                        "ok": ok,
                        "simulated": bool(data.get("simulated")),
                        "message": data.get("message", ""),
                        "actualValue": data.get("actualValue"),
                    }
                )
                succeeded += int(ok)
                failed += int(not ok)
            except Exception as exc:  # noqa: BLE001
                succeeded += 0
                failed += 1
                results.append({"id": row.id, "ok": False, "simulated": False, "message": str(exc)[:80], "actualValue": None})
        return {"results": results, "succeeded": succeeded, "failed": failed}

    def catalog(self) -> dict[str, Any]:
        """下发分类目录（表驱动）+ 图标清单 + 命令映射默认值。"""
        categories = [
            {
                "key": row.key,
                "label": row.label,
                "iconKeys": __import__("json").loads(row.icon_keys_json),
                "defaultControlMode": row.default_control_kind,
            }
            for row in self.category_repo.ordered(enabled_only=True)
        ]
        return {
            "categories": categories,
            "icons": [dict(item) for item in ICON_CATALOG],
            "commandMapDefaults": command_map_defaults(),
        }

    def options(self) -> dict[str, Any]:
        """选项：无凭证 sources 为空，绝不列仿真虚拟设备。"""
        credential_configured: dict[str, bool] = {}
        for kind in (SourceKind.CLOUD, SourceKind.LAN):
            source = self.manager.sources.get(kind)
            try:
                credential_configured[kind.value] = bool(source.credential_configured()) if source else False
            except Exception:  # noqa: BLE001
                credential_configured[kind.value] = False
        return describe_binding_targets(
            self.manager, filter="switch", credential_configured=credential_configured
        )

    def energy(self, switch_id: int, days: int = 7) -> dict[str, Any]:
        """近 N 日耗电点（复用耗电链路）。"""
        row = self.repo.get(switch_id)
        if row is None:
            raise NotFoundError("开关不存在")
        if not row.external_id:
            return {"points": []}
        points = self.manager.get_statistics(row.external_id, days)
        return {"points": [point.to_dict() for point in points]}

    def import_devices(self, payload: ImportPayload) -> dict[str, Any]:
        """从已发现真实设备导入开关；无凭证 imported=0。"""
        if not load_credentials_for_user(self.owner_id):
            return {"items": [], "imported": 0, "skipped": 0}
        try:
            devices = self.manager.read_devices()
        except Exception:  # noqa: BLE001
            devices = []
        wanted = set(payload.devices or []) if payload.devices else None
        imported = skipped = 0
        created: list[dict[str, Any]] = []
        for device in devices:
            if device.source == SourceKind.SIMULATION:
                continue
            if wanted is not None and device.id not in wanted:
                continue
            if self.repo.find_by_name(device.name):
                skipped += 1
                continue
            category = device.type.value if self.category_repo.find(device.type.value) else "OTHER"
            data = {
                "name": device.name,
                "icon_key": "power",
                "category": category,
                "control_kind": "SWITCH",
                "source_kind": device.source.value,
                "external_id": device.id,
                "sort_order": self.repo.count(),
            }
            row = self.repo.create(data)
            created.append(self._to_dto(row).model_dump(by_alias=True))
            imported += 1
        return {"items": created, "imported": imported, "skipped": skipped}


__all__ = ["CustomSwitchService"]
