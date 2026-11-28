"""健康检查与信封回归测试。"""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_health_returns_raw_envelope(client: TestClient) -> None:
    """/api/health 必须裸返回 {"ok": true}。"""
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"ok": True}


def test_status_uses_envelope_and_camel_case(client: TestClient) -> None:
    """/api/status 使用统一信封且字段为 camelCase。"""
    body = client.get("/api/status").json()
    assert body["code"] == 0
    assert body["message"] == "ok"
    data = body["data"]
    assert data["isSimulation"] is True
    assert data["activeSource"] == "SIMULATION"
    assert "degradedReason" in data
    assert "updatedAt" in data
    assert len(data["sources"]) == 4


def test_unknown_api_returns_404_envelope(client: TestClient) -> None:
    """未知接口返回统一错误信封。"""
    response = client.get("/api/not-exists")
    assert response.status_code == 404
    assert response.json()["code"] == 2001
