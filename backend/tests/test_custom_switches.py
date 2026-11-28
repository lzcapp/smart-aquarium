"""自定义开关测试：空凭证隐藏、CRUD、档位、GAUGE 拒绝、目录与生命周期。

每个用例使用独立注册账户（无凭证），避免共享会话客户端被其他测试写入的凭证污染。
v1.2 硬性契约：无凭证 → 列表空、options 空、不填仿真占位、读不到显示 UNKNOWN。
"""

from __future__ import annotations

import json
import uuid
from typing import Any

from fastapi.testclient import TestClient


def _fresh_headers(client: TestClient) -> dict[str, str]:
    """注册一个全新账户（无凭证），返回其 Bearer 头。"""
    email = f"sw-{uuid.uuid4().hex[:12]}@local"
    response = client.post(
        "/api/auth/register",
        json={"email": email, "password": "SwitchPass123", "displayName": "开关测试账户"},
    )
    assert response.status_code == 201, response.text
    return {"Authorization": f"Bearer {response.json()['data']['accessToken']}"}


def _create_switch(client: TestClient, headers: dict[str, str], name: str, **overrides: Any) -> dict[str, Any]:
    """创建开关并返回 data。"""
    payload = {
        "name": name,
        "category": "LIGHT",
        "iconKey": "lightbulb",
        "controlKind": "SWITCH",
        "sourceKind": "CLOUD",
        "externalId": "did-test-001",
    }
    payload.update(overrides)
    response = client.post("/api/custom-switches", json=payload, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()["data"]


def test_no_credentials_empty_list_and_options(client: TestClient) -> None:
    """无凭证时列表与选项均为空，不展示仿真占位。"""
    headers = _fresh_headers(client)
    listing = client.get("/api/custom-switches", headers=headers).json()["data"]
    assert listing["items"] == []
    options = client.get("/api/custom-switches/options", headers=headers).json()["data"]
    assert options["sources"] == []
    assert options["virtualProperties"] == []


def test_catalog_has_10_system_categories(client: TestClient) -> None:
    """分类目录含 10 个系统分类。"""
    headers = _fresh_headers(client)
    catalog = client.get("/api/custom-switches/catalog", headers=headers).json()["data"]
    keys = {item["key"] for item in catalog["categories"]}
    assert {"SOCKET", "PUMP", "FILTER_LIFE", "LIGHT"}.issubset(keys)
    assert len(catalog["categories"]) >= 10
    assert "commandMapDefaults" in catalog


def test_switch_crud_and_duplicate(client: TestClient) -> None:
    """开关增删改查与重名 409；无凭证不填仿真值、状态 UNKNOWN。"""
    headers = _fresh_headers(client)
    item = _create_switch(client, headers, "测试缸灯")
    assert item["controlKind"] == "SWITCH"
    # v1.2：无凭证 → 不展示仿真占位，simulated=False、状态 UNKNOWN
    assert item["simulated"] is False
    assert item["runtimeState"] == "UNKNOWN"

    duplicate = client.post(
        "/api/custom-switches",
        json={"name": "测试缸灯", "category": "LIGHT", "sourceKind": "CLOUD"},
        headers=headers,
    )
    assert duplicate.status_code == 409
    assert duplicate.json()["code"] == 3001

    updated = client.put(
        f"/api/custom-switches/{item['id']}", json={"note": "改过"}, headers=headers
    ).json()["data"]
    assert updated["note"] == "改过"
    assert client.delete(
        f"/api/custom-switches/{item['id']}", headers=headers
    ).json()["data"]["deleted"] is True


def test_level_command_set_level(client: TestClient) -> None:
    """档位开关下发 SET_LEVEL + value，回显 levelLabel。"""
    headers = _fresh_headers(client)
    options = [
        {"value": 2, "label": "二档"},
        {"value": 1, "label": "一档"},
        {"value": 0, "label": "关闭"},
    ]
    item = _create_switch(
        client,
        headers,
        "测试水泵",
        category="PUMP",
        iconKey="water",
        controlKind="LEVEL",
        optionsJson=json.dumps(options, ensure_ascii=False),
    )
    result = client.post(
        f"/api/custom-switches/{item['id']}/command",
        json={"command": "SET_LEVEL", "value": 2},
        headers=headers,
    )
    assert result.status_code == 200, result.text
    data = result.json()["data"]
    assert data["mode"] == "LEVEL"
    assert data["levelLabel"] == "二档"
    assert data["simulated"] is True  # 无凭证 → 仿真执行，明确标记，不伪装真实


def test_gauge_rejects_control(client: TestClient) -> None:
    """GAUGE 只读量表下发控制返回 1001。"""
    headers = _fresh_headers(client)
    item = _create_switch(
        client,
        headers,
        "测试滤芯寿命",
        category="FILTER_LIFE",
        controlKind="GAUGE",
        gaugeMetricKey="FILTER_LIFE_PERCENT",
    )
    result = client.post(
        f"/api/custom-switches/{item['id']}/command", json={"command": "ON"}, headers=headers
    )
    assert result.status_code == 400
    assert result.json()["code"] == 1001


def test_reorder(client: TestClient) -> None:
    """排序在单事务内完成。"""
    headers = _fresh_headers(client)
    a = _create_switch(client, headers, "排序A")
    b = _create_switch(client, headers, "排序B")
    result = client.post(
        "/api/custom-switches/reorder", json={"ids": [b["id"], a["id"]]}, headers=headers
    )
    assert result.status_code == 200, result.text
    assert result.json()["code"] == 0
