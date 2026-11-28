"""第 4 批洞察功能测试：健康分 / 周报 / 异常 / 维护联动 / owner 隔离。"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

UTC = timezone.utc


def _fresh_headers(client: TestClient) -> dict[str, str]:
    """注册独立账户（隔离数据），返回 Bearer 头。"""
    email = f"ins-{uuid.uuid4().hex[:12]}@local"
    response = client.post(
        "/api/auth/register",
        json={"email": email, "password": "InsightPass123", "displayName": "洞察测试"},
    )
    assert response.status_code == 201, response.text
    return {"Authorization": f"Bearer {response.json()['data']['accessToken']}"}


def _post_reading(client: TestClient, headers: dict[str, str], metric: str, value: float, ts: str | None = None) -> None:
    payload = {"metric": metric, "value": value}
    if ts:
        payload["ts"] = ts
    response = client.post("/api/readings", json=payload, headers=headers)
    assert response.status_code == 201, response.text


# ---------- 健康分 ----------

def test_health_score_structure_and_no_data(client: TestClient) -> None:
    """新账户无真实数据时 source=NO_DATA，返回 6 个维度明细。"""
    headers = _fresh_headers(client)
    data = client.get("/api/health-score", headers=headers).json()["data"]
    assert 0 <= data["score"] <= 100
    assert data["source"] == "NO_DATA"
    assert len(data["components"]) == 6
    codes = {item["code"] for item in data["components"]}
    assert {"waterTemp", "ph", "nh3", "no2", "maintenance", "freshness"}.issubset(codes)


def test_health_score_improves_with_good_water(client: TestClient) -> None:
    """录入理想水温/pH 后健康分提升，且 source 变为 PARTIAL/REAL。"""
    headers = _fresh_headers(client)
    now = datetime.now(UTC)
    _post_reading(client, headers, "WATER_TEMP", 23.5, now.isoformat())
    _post_reading(client, headers, "PH", 6.5, now.isoformat())
    data = client.get("/api/health-score", headers=headers).json()["data"]
    assert data["source"] in ("PARTIAL", "REAL")
    # 水温分量应接近满分（23.5 在 23–24 目标带内）
    water = next(item for item in data["components"] if item["code"] == "waterTemp")
    assert water["score"] == water["maxScore"]


def test_health_score_excludes_simulated(client: TestClient) -> None:
    """空账户（仅仿真数据）健康分 source=NO_DATA，不因仿真数据拉高分数。"""
    headers = _fresh_headers(client)
    data = client.get("/api/health-score", headers=headers).json()["data"]
    assert data["source"] == "NO_DATA"
    # 水温/酸碱度分量在无真实数据时均为 0
    water = next(item for item in data["components"] if item["code"] == "waterTemp")
    assert water["score"] == 0


# ---------- 周报 ----------

def test_weekly_report_structure(client: TestClient) -> None:
    """周报返回周期、水温统计、维护、生物、健康分趋势等结构。"""
    headers = _fresh_headers(client)
    data = client.get("/api/reports/weekly", headers=headers).json()["data"]
    assert "period" in data
    assert {"from", "to", "weekLabel"}.issubset(data["period"])
    assert "waterTemp" in data and "count" in data["waterTemp"]
    assert "maintenance" in data
    assert "creatures" in data
    assert len(data["healthScoreTrend"]) == 7
    assert "generatedAt" in data


def test_weekly_report_aggregates_manual_readings(client: TestClient) -> None:
    """本周手动录入的读数计入水温统计（quality=MANUAL 不排除）。"""
    headers = _fresh_headers(client)
    now = datetime.now(UTC)
    _post_reading(client, headers, "WATER_TEMP", 24.0, now.isoformat())
    _post_reading(client, headers, "WATER_TEMP", 25.0, (now - timedelta(hours=1)).isoformat())
    data = client.get("/api/reports/weekly", headers=headers).json()["data"]
    assert data["waterTemp"]["count"] >= 2
    assert data["waterTemp"]["max"] >= 24.9


# ---------- 异常检测 ----------

def test_anomalies_empty_without_data(client: TestClient) -> None:
    """无手动数据时异常列表为空（仿真不触发）。"""
    headers = _fresh_headers(client)
    data = client.get("/api/anomalies", headers=headers).json()["data"]
    assert data["items"] == []


def test_anomaly_temp_rise_triggered(client: TestClient) -> None:
    """24h 内水温上升超 2°C 触发 TEMP_RISE_24H。"""
    headers = _fresh_headers(client)
    now = datetime.now(UTC)
    _post_reading(client, headers, "WATER_TEMP", 23.0, (now - timedelta(hours=20)).isoformat())
    _post_reading(client, headers, "WATER_TEMP", 26.0, now.isoformat())
    data = client.get("/api/anomalies", headers=headers).json()["data"]
    codes = {item["code"] for item in data["items"]}
    assert "TEMP_RISE_24H" in codes


def test_anomaly_toxin_spike_triggered(client: TestClient) -> None:
    """氨氮突增触发 TOXIN_SPIKE。"""
    headers = _fresh_headers(client)
    now = datetime.now(UTC)
    _post_reading(client, headers, "NH3", 0.01, (now - timedelta(hours=10)).isoformat())
    _post_reading(client, headers, "NH3", 0.05, now.isoformat())
    data = client.get("/api/anomalies", headers=headers).json()["data"]
    codes = {item["code"] for item in data["items"]}
    assert "TOXIN_SPIKE" in codes
    # 同 code+metric 去重：只保留一条
    nh3 = [item for item in data["items"] if item["code"] == "TOXIN_SPIKE" and item["metric"] == "NH3"]
    assert len(nh3) == 1


def test_anomaly_recompute(client: TestClient) -> None:
    """强制重算返回 items 与 evaluatedAt。"""
    headers = _fresh_headers(client)
    data = client.post("/api/anomalies/recompute", headers=headers).json()["data"]
    assert "items" in data and "evaluatedAt" in data


# ---------- 维护记录与加鱼联动 ----------

def test_quick_record_water_change(client: TestClient) -> None:
    """一次性换水记录写入时间线。"""
    headers = _fresh_headers(client)
    created = client.post(
        "/api/maintenance/records",
        json={"type": "WATER_CHANGE", "note": "测试换水 1/3"},
        headers=headers,
    )
    assert created.status_code == 201, created.text
    record = created.json()["data"]
    assert record["type"] == "WATER_CHANGE"
    assert record["typeLabel"] == "换水"
    timeline = client.get("/api/maintenance/timeline", headers=headers).json()["data"]
    assert any(item["id"] == record["id"] for item in timeline["items"])


def test_add_fish_creates_creature(client: TestClient) -> None:
    """加鱼记录联动新建生物档案。"""
    headers = _fresh_headers(client)
    created = client.post(
        "/api/maintenance/records",
        json={
            "type": "ADD_FISH",
            "creature": {"name": "联调宝莲灯", "category": "FISH", "count": 3},
        },
        headers=headers,
    )
    assert created.status_code == 201, created.text
    record = created.json()["data"]
    assert record["creatureLink"] is not None
    assert record["creatureLink"]["finalCount"] == 3
    # 生物档案中出现该鱼
    creatures = client.get("/api/creatures", headers=headers).json()["data"]
    assert any(item["name"] == "联调宝莲灯" and item["count"] == 3 for item in creatures["items"])


def test_add_fish_accumulates_existing_creature(client: TestClient) -> None:
    """重复加同名同分类鱼，数量累加而非新增。"""
    headers = _fresh_headers(client)
    client.post(
        "/api/maintenance/records",
        json={"type": "ADD_FISH", "creature": {"name": "累加金丝", "category": "FISH", "count": 2}},
        headers=headers,
    )
    client.post(
        "/api/maintenance/records",
        json={"type": "ADD_FISH", "creature": {"name": "累加金丝", "category": "FISH", "count": 3}},
        headers=headers,
    )
    creatures = client.get("/api/creatures", headers=headers).json()["data"]
    matches = [item for item in creatures["items"] if item["name"] == "累加金丝"]
    assert len(matches) == 1
    assert matches[0]["count"] == 5


# ---------- owner 隔离 ----------

def test_insight_data_isolated_between_accounts(client: TestClient) -> None:
    """账户 A 的维护记录/健康分数据不被账户 B 看到。"""
    headers_a = _fresh_headers(client)
    headers_b = _fresh_headers(client)
    client.post(
        "/api/maintenance/records",
        json={"type": "WATER_CHANGE", "note": "A 的记录"},
        headers=headers_a,
    )
    timeline_b = client.get("/api/maintenance/timeline", headers=headers_b).json()["data"]
    assert timeline_b["items"] == []
