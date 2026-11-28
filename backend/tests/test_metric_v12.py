"""指标 v1.2 测试：配置驱动定义、寿命推导、新鲜度、字典驱动。"""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_registry_has_13_definitions_and_5_groups(client: TestClient) -> None:
    """注册表含 15 条定义（含 NH3/NO2）与 5 个分组，含寿命指标（经 API 校验 camelCase 契约）。"""
    dictionary = client.get("/api/metrics/dictionary").json()["data"]
    all_metrics = [item for group in dictionary["groups"] for item in group["metrics"]]
    assert len(all_metrics) == 15
    assert len(dictionary["groups"]) == 5
    keys = {item["key"] for item in all_metrics}
    assert {"FILTER_LIFE_PERCENT", "FILTER_REMAINING_HOURS", "OUTDOOR_TEMP", "NH3", "NO2"}.issubset(keys)
    filter_life = next(item for item in all_metrics if item["key"] == "FILTER_LIFE_PERCENT")
    assert filter_life["valueType"] == "PERCENT"
    assert filter_life["displayRule"] == "progress"
    assert filter_life["freshnessThresholdSec"] == 86400


def test_definitions_and_groups_api(client: TestClient) -> None:
    """定义/分组 API 可用且 camelCase。"""
    body = client.get("/api/metric-definitions").json()
    assert body["code"] == 0
    assert len(body["data"]["items"]) >= 13
    assert len(body["data"]["groups"]) >= 5


def test_create_custom_definition(client: TestClient) -> None:
    """用户可新增 CUSTOM_* 指标且字典即时刷新。"""
    response = client.post(
        "/api/metric-definitions",
        json={
            "key": "CUSTOM_TEST_KEY",
            "label": "测试指标",
            "unit": "x",
            "group": "TANK",
            "valueType": "NUMBER",
        },
    )
    assert response.status_code == 201, response.text
    dictionary = client.get("/api/metrics/dictionary").json()["data"]
    all_keys = [item["key"] for group in dictionary["groups"] for item in group["metrics"]]
    assert "CUSTOM_TEST_KEY" in all_keys
    # 系统定义不可删除
    system_delete = client.delete("/api/metric-definitions/WATER_TEMP")
    assert system_delete.status_code == 409
    # 自定义定义可删除
    assert client.delete("/api/metric-definitions/CUSTOM_TEST_KEY").status_code == 200


def test_freshness_fields_present(client: TestClient) -> None:
    """趋势与仪表盘记录含 ageSeconds/stale（后端计算）。"""
    trend = client.get("/api/readings", params={"metric": "WATER_TEMP", "days": 7}).json()["data"]
    assert trend["items"]
    first = trend["items"][0]
    assert "ageSeconds" in first and "stale" in first
    assert isinstance(first["ageSeconds"], int)

    summary = client.get("/api/dashboard/summary").json()["data"]
    assert "metricGroups" in summary
    assert "targetBands" in summary


def test_filter_life_derivation_quality(client: TestClient) -> None:
    """寿命指标由维护周期推导，quality=DERIVED 且 note 注明。"""
    data = client.get("/api/readings", params={"metric": "FILTER_LIFE_PERCENT", "days": 7}).json()["data"]
    assert data["items"]
    item = data["items"][-1]
    assert item["quality"] == "DERIVED"
    assert item["note"] == "由维护周期推算"
    assert 0 <= item["value"] <= 100
