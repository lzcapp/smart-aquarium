"""指标绑定增量测试：字典、默认绑定、优先级、降级与 API。"""

from __future__ import annotations

from datetime import datetime, timedelta

from fastapi.testclient import TestClient

from app.datasources.manager import DataSourceManager
from app.metrics.registry import REGISTRY
from app.models.enums import SourceKind
from app.utils.timeutil import UTC


def test_registry_definitions_and_aliases() -> None:
    """注册表包含全部定义（含 NH3/NO2）并正确展开旧别名。"""
    dictionary = REGISTRY.dictionary()
    assert dictionary["version"]  # 动态版本（定义表最大 updated_at）
    all_metrics = [item for group in dictionary["groups"] for item in group["metrics"]]
    assert len(all_metrics) == 15
    keys = {item["key"] for item in all_metrics}
    assert {"NH3", "NO2"}.issubset(keys)
    assert REGISTRY.expand("INDOOR_TEMP") == ["INDOOR_TEMP", "AIR_TEMP"]
    assert REGISTRY.expand("INDOOR_HUMIDITY") == ["INDOOR_HUMIDITY", "HUMIDITY"]
    assert REGISTRY.canonical("AIR_TEMP") == "INDOOR_TEMP"
    assert REGISTRY.validate("OUTDOOR_TEMP") is True
    assert REGISTRY.validate("NOT_A_METRIC") is False


def test_default_bindings_seeded(client: TestClient) -> None:
    """空库启动时写入 7 条默认仿真绑定。"""
    body = client.get("/api/metric-bindings").json()
    assert body["code"] == 0
    items = body["data"]["items"]
    assert len(items) >= 7
    keys = {item["semanticKey"] for item in items}
    assert {"WATER_TEMP", "INDOOR_TEMP", "OUTDOOR_HUMIDITY"}.issubset(keys)
    assert all(item["sourceKind"] == "SIMULATION" for item in items if item["semanticKey"] in keys)


def test_metric_dictionary_api_is_camel_case(client: TestClient) -> None:
    """字典接口返回 camelCase。"""
    data = client.get("/api/metrics/dictionary").json()["data"]
    assert "groups" in data
    first = data["groups"][0]["metrics"][0]
    assert "colorToken" in first
    assert "targetBand" in first or first["targetBand"] is None


def test_indoor_temperature_trend_uses_semantic_key(client: TestClient) -> None:
    """按室内温度查询返回 INDOOR_TEMP 语义记录且质量为 SIMULATED。"""
    data = client.get("/api/readings", params={"metric": "INDOOR_TEMP", "days": 7}).json()["data"]
    assert data["items"]
    assert all(item["metric"] == "INDOOR_TEMP" for item in data["items"])
    assert all(item["quality"] == "SIMULATED" for item in data["items"])
    assert any(item["key"] == "INDOOR_TEMP" for item in data["definitions"])


def test_binding_crud_and_primary(client: TestClient) -> None:
    """绑定可新增、设为首选、删除；重复绑定返回 409。"""
    payload = {
        "semanticKey": "OUTDOOR_TEMP",
        "sourceKind": "SIMULATION",
        "sourceDeviceId": None,
        "propertyKey": "OUTDOOR_TEMP_CUSTOM",
        "label": "室外温度备用",
        "unit": "°C",
    }
    created = client.post("/api/metric-bindings", json=payload)
    assert created.status_code == 201
    binding_id = created.json()["data"]["id"]

    duplicate = client.post("/api/metric-bindings", json=payload)
    assert duplicate.status_code == 409
    assert duplicate.json()["code"] == 3001

    primary = client.post(f"/api/metric-bindings/{binding_id}/set-primary").json()["data"]
    assert primary["isPrimary"] is True
    others = [
        item
        for item in client.get("/api/metric-bindings").json()["data"]["items"]
        if item["semanticKey"] == "OUTDOOR_TEMP" and item["isPrimary"]
    ]
    assert len(others) == 1

    assert client.delete(f"/api/metric-bindings/{binding_id}").status_code == 200
    assert client.post("/api/metric-bindings/reset").status_code == 200


def test_binding_failure_falls_back_to_simulation(manager: DataSourceManager) -> None:
    """绑定属性不存在时逐候选回退，最终仿真且 quality 不升级。"""
    from app.datasources.manager import BindingCandidate

    # 用不存在的属性模拟候选失败，管理器应保持可用并落到仿真
    manager._bindings.resolve = lambda key: [  # type: ignore[method-assign]
        BindingCandidate(
            id=999,
            semantic_key="INDOOR_TEMP",
            source_kind=SourceKind.CLOUD.value,
            source_device_id="missing-did",
            property_key="not_exists",
            unit="°C",
            scale_factor=1.0,
            offset=0.0,
            priority=1,
            is_primary=True,
        )
    ]
    now = datetime.now(UTC)
    items = manager.read_semantic_metric("INDOOR_TEMP", now - timedelta(days=3), now)
    assert items
    assert all(item.quality.value == "SIMULATED" for item in items)
    assert all(item.source.value == "SIMULATION" for item in items)
