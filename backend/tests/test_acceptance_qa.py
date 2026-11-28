"""QA 独立验收测试（Edward / 严过关）：智慧鱼缸系统端到端验收。

设计原则：
- 每条测试对应验收项编号（B1…B13 / C1…C3），失败时可直接定位验收项。
- 账户隔离用「新注册账户」而非 bootstrap 管理员，避免其他用例（凭证写入等）污染前提。
- 尽量走真实 HTTP（TestClient），只有「构造仿真/旧数据」等场景才直连 SQLite。
- 期望「该有的行为」，不做只验证现状的空断言。

运行：cd backend && python -m pytest tests/test_acceptance_qa.py -q -s
"""

from __future__ import annotations

import json
import os
import sqlite3
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Iterator

import pytest
from fastapi.testclient import TestClient

from app.db.base import SessionLocal
from app.models.maintenance import MaintenanceLog, MaintenanceTask
from app.models.reading import Reading
from app.services.event_migration_service import EventMigrationService
from app.utils.timeutil import iso_utc

TIMELINE_FIELDS = {
    "id",
    "type",
    "typeLabel",
    "occurredAt",
    "title",
    "summary",
    "details",
    "legacy",
}


# ----------------------------------------------------------------------
# 工具
# ----------------------------------------------------------------------
def _uniq(prefix: str) -> str:
    """生成唯一后缀，保证用例在共享会话库中互不干扰。"""
    return f"{prefix}{uuid.uuid4().hex[:8]}"


def _db_path() -> str:
    """conftest 注入的临时库路径（不污染 data/smart_aquarium.db）。"""
    return os.environ["DB_PATH"]


def _sql(query: str, params: tuple[Any, ...] = ()) -> list[tuple[Any, ...]]:
    """直连临时 SQLite 做数据层取证。"""
    conn = sqlite3.connect(_db_path())
    try:
        return conn.execute(query, params).fetchall()
    finally:
        conn.close()


def _register(client: TestClient, prefix: str) -> dict[str, Any]:
    """注册一个全新账户，返回邮箱/令牌/请求头/用户 id。"""
    tag = _uniq(prefix)
    email = f"{tag}@local"
    response = client.post(
        "/api/auth/register",
        json={"email": email, "password": "QaPass12345", "displayName": f"QA {tag}"},
    )
    assert response.status_code == 201, response.text
    data = response.json()["data"]
    return {
        "email": email,
        "token": data["accessToken"],
        "headers": {"Authorization": f"Bearer {data['accessToken']}"},
        "id": int(data["user"]["id"]),
    }


def _ok(response: Any) -> Any:
    """断言统一成功信封并返回 data。"""
    assert response.status_code in (200, 201), f"{response.status_code}: {response.text}"
    body = response.json()
    assert body["code"] == 0, body
    return body["data"]


def _set_tank_volume(client: TestClient, headers: dict[str, str], volume: float) -> dict[str, Any]:
    """把默认缸容积改为指定值（幂等）。"""
    tanks = _ok(client.get("/api/tanks", headers=headers))["items"]
    default = next(item for item in tanks if item["isDefault"])
    return _ok(
        client.put(
            f"/api/tanks/{default['id']}",
            json={"totalVolumeL": volume},
            headers=headers,
        )
    )


@pytest.fixture(scope="module")
def client() -> Iterator[TestClient]:
    """本模块独享的测试客户端（覆盖 conftest 的 session 级 client）。

    原因：DataSourceManager 按账户缓存且全局共享，session 级客户端长期持有后台探活任务；
    若其他模块的函数级 TestClient 在其后 enter/exit，会在另一个事件循环里取消该任务而抛
    RuntimeError（await wasn't used with future）。模块级客户端在模块结束时干净关闭，
    每个模块各自起停探活任务，互不影响。
    """
    from app.main import app

    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture(scope="module")
def acc(client: TestClient) -> dict[str, Any]:
    """主验收账户 A。"""
    return _register(client, "qa-a-")


@pytest.fixture(scope="module")
def acc_b(client: TestClient) -> dict[str, Any]:
    """隔离用账户 B（不得看到 A 的数据）。"""
    return _register(client, "qa-b-")


@pytest.fixture(scope="module")
def acc_c(client: TestClient) -> dict[str, Any]:
    """洞察类验收账户 C（保持无读数前提）。"""
    return _register(client, "qa-c-")


# ----------------------------------------------------------------------
# B1 认证
# ----------------------------------------------------------------------
def test_b01_auth_required_and_public_health(client: TestClient) -> None:
    """未带 token 访问受保护接口 401/6001；/api/health 免认证。

    说明：这里不新开 TestClient（会与 session 级客户端共享 DataSourceManager 的
    后台探活任务，跨事件循环取消会报 RuntimeError），改为在请求头层面清空令牌。
    """
    response = client.get("/api/creatures", headers={"Authorization": ""})
    print("[B1] no-token /api/creatures ->", response.status_code, response.json())
    assert response.status_code == 401
    assert response.json()["code"] == 6001

    bad = client.get("/api/creatures", headers={"Authorization": "Bearer not-a-jwt"})
    print("[B1] bad-token /api/creatures ->", bad.status_code, bad.json()["code"])
    assert bad.status_code == 401
    assert bad.json()["code"] == 6001

    health = client.get("/api/health", headers={"Authorization": ""})
    print("[B1] /api/health ->", health.status_code, health.json())
    assert health.status_code == 200


def test_b01_register_login_and_me(client: TestClient, acc_b: dict[str, Any]) -> None:
    """注册后可用邮箱/密码登录，/api/auth/me 返回本账户且不含密码哈希。"""
    login = client.post(
        "/api/auth/login", json={"email": acc_b["email"], "password": "QaPass12345"}
    )
    data = _ok(login)
    assert data["accessToken"]
    headers = {"Authorization": f"Bearer {data['accessToken']}"}
    me = _ok(client.get("/api/auth/me", headers=headers))
    print("[B1] login -> me:", me["email"], "keys:", sorted(me))
    assert me["email"] == acc_b["email"]
    assert "passwordHash" not in login.text and "password_hash" not in login.text


# ----------------------------------------------------------------------
# B2 账户隔离
# ----------------------------------------------------------------------
def test_b02_account_isolation_all_resources(
    client: TestClient, acc: dict[str, Any], acc_b: dict[str, Any]
) -> None:
    """A 的档案/加鱼事件/换水事件/自定义开关，B 一律不可见、不可改（404）。"""
    a = acc["headers"]
    b = acc_b["headers"]
    species = _uniq("隔离鱼")

    creature = _ok(
        client.post(
            "/api/creatures",
            json={"name": species, "category": "FISH", "count": 1, "addedOn": "2025-06-01"},
            headers=a,
        )
    )
    livestock = _ok(
        client.post(
            "/api/livestock-events",
            json={
                "clientRequestId": f"qa-iso-{_uniq('')}",
                "eventType": "ADD",
                "speciesName": species,
                "count": 2,
                "sizeCm": 2.0,
            },
            headers=a,
        )
    )
    water = _ok(
        client.post(
            "/api/water-changes",
            json={
                "clientRequestId": f"qa-iso-w-{_uniq('')}",
                "volumeL": 3,
                "waterType": "RO",
            },
            headers=a,
        )
    )
    switch = _ok(
        client.post(
            "/api/custom-switches",
            json={"name": _uniq("隔离开关"), "category": "OTHER"},
            headers=a,
        )
    )
    # 维护记录与手动读数：这两条链路的服务层不显式传 owner_id，只依赖中间件注入的
    # ContextVar，是隔离最脆弱的路径，必须单独验证。
    record = _ok(
        client.post(
            "/api/maintenance/records",
            json={"type": "TRIM", "note": _uniq("隔离修剪")},
            headers=a,
        )
    )
    reading_note = _uniq("隔离读数")
    _ok(
        client.post(
            "/api/readings",
            json={"metric": "TDS", "value": 41.5, "note": reading_note},
            headers=a,
        )
    )
    print("[B2] A 创建:", creature["id"], livestock["id"], water["id"], switch["id"], record["id"])

    # 1) 列表不可见
    b_creatures = _ok(client.get("/api/creatures", headers=b))["items"]
    b_livestock = _ok(client.get("/api/livestock-events", headers=b))["items"]
    b_water = _ok(client.get("/api/water-changes", headers=b))["items"]
    b_maintenance = _ok(client.get("/api/maintenance/timeline", headers=b))["items"]
    b_readings = _ok(client.get("/api/readings?metric=TDS&days=30", headers=b))["items"]
    assert all(item["id"] != creature["id"] for item in b_creatures)
    assert all(item["id"] != livestock["id"] for item in b_livestock)
    assert all(item["id"] != water["id"] for item in b_water)
    assert all(item["id"] != record["id"] for item in b_maintenance)
    assert all(item.get("note") != reading_note for item in b_readings)

    # 2) 按 id 直接 GET / PUT / DELETE 一律 404
    cases = [
        ("GET", f"/api/creatures/{creature['id']}", None),
        ("PUT", f"/api/creatures/{creature['id']}", {"count": 2}),
        ("DELETE", f"/api/creatures/{creature['id']}", None),
        ("PUT", f"/api/livestock-events/{livestock['id']}", {"count": 3}),
        ("DELETE", f"/api/livestock-events/{livestock['id']}", None),
        ("PUT", f"/api/water-changes/{water['id']}", {"volumeL": 4}),
        ("DELETE", f"/api/water-changes/{water['id']}", None),
        ("PUT", f"/api/custom-switches/{switch['id']}", {"name": _uniq("改名")}),
        ("DELETE", f"/api/custom-switches/{switch['id']}", None),
        (
            "POST",
            f"/api/custom-switches/{switch['id']}/command",
            {"command": "ON"},
        ),
        ("PUT", f"/api/maintenance/{record['id']}", {"note": "越权修改"}),
        ("DELETE", f"/api/maintenance/{record['id']}", None),
    ]
    for method, url, payload in cases:
        if method == "GET":
            response = client.get(url, headers=b)
        elif method == "PUT":
            response = client.put(url, json=payload, headers=b)
        elif method == "DELETE":
            response = client.delete(url, headers=b)
        else:
            response = client.post(url, json=payload, headers=b)
        print(f"[B2] B {method} {url} -> {response.status_code} {response.json()['code']}")
        assert response.status_code == 404, f"{method} {url} -> {response.status_code}"
        assert response.json()["code"] in (2001, 6002)

    # 3) 资源仍然存在且属于 A（不是被 B 删掉了）
    assert _ok(client.get(f"/api/creatures/{creature['id']}", headers=a))["id"] == creature["id"]
    assert _ok(client.get(f"/api/livestock-events?species={species}", headers=a))["items"]


# ----------------------------------------------------------------------
# B3 Tank
# ----------------------------------------------------------------------
def test_b03_default_tank_and_update(client: TestClient, acc: dict[str, Any]) -> None:
    """默认缸存在；PUT totalVolumeL 生效。"""
    headers = acc["headers"]
    tanks = _ok(client.get("/api/tanks", headers=headers))["items"]
    print("[B3] tanks:", [(t["id"], t["name"], t["totalVolumeL"], t["isDefault"]) for t in tanks])
    default = [item for item in tanks if item["isDefault"]]
    assert len(default) == 1, "每个账户应有且仅有一个默认缸"

    updated = _set_tank_volume(client, headers, 20)
    print("[B3] 更新后 totalVolumeL =", updated["totalVolumeL"])
    assert updated["totalVolumeL"] == 20.0
    assert updated["isDefault"] is True


# ----------------------------------------------------------------------
# B4 加鱼事件（幂等 + 档案联动）
# ----------------------------------------------------------------------
def test_b04_livestock_add_upserts_creature_and_is_idempotent(
    client: TestClient, acc: dict[str, Any]
) -> None:
    """ADD 自动建档/累加；重复 clientRequestId 返回同一条且不重复计数。"""
    headers = acc["headers"]
    species = _uniq("宝莲灯QA")
    first_id = f"qa-add-{_uniq('')}"

    first = client.post(
        "/api/livestock-events",
        json={
            "clientRequestId": first_id,
            "eventType": "ADD",
            "speciesName": species,
            "count": 3,
            "sizeCm": 2.5,
        },
        headers=headers,
    )
    print("[B4] 首次 POST ->", first.status_code)
    assert first.status_code == 201, first.text
    created = first.json()["data"]
    assert created["count"] == 3
    assert created["sizeCm"] == 2.5
    assert created["eventType"] == "ADD"
    assert created["creatureId"] is not None

    def creature_count() -> int:
        items = _ok(client.get("/api/creatures", headers=headers))["items"]
        matches = [item for item in items if item["name"] == species]
        assert len(matches) == 1, f"档案应唯一，实际 {len(matches)}"
        return int(matches[0]["count"])

    assert creature_count() == 3

    second = _ok(
        client.post(
            "/api/livestock-events",
            json={
                "clientRequestId": f"qa-add2-{_uniq('')}",
                "eventType": "ADD",
                "speciesName": species,
                "count": 2,
                "sizeCm": 2.5,
            },
            headers=headers,
        )
    )
    print("[B4] 第二次 ADD -> creatureId", second["creatureId"], "档计数 =", creature_count())
    assert creature_count() == 5

    replay = _ok(
        client.post(
            "/api/livestock-events",
            json={
                "clientRequestId": first_id,
                "eventType": "ADD",
                "speciesName": species,
                "count": 3,
                "sizeCm": 2.5,
            },
            headers=headers,
        )
    )
    print("[B4] 幂等重放 -> id", replay["id"], "档计数 =", creature_count())
    assert replay["id"] == created["id"], "同一 clientRequestId 应返回同一条事件"
    assert creature_count() == 5, "重放不得重复累加档案数量"


# ----------------------------------------------------------------------
# B5 换水事件
# ----------------------------------------------------------------------
def test_b05_water_change_ratio_confirm_and_warning(
    client: TestClient, acc: dict[str, Any]
) -> None:
    """changeRatio 计算、超 2 倍缸容需确认（3002）、自来水未除氯仅告警。"""
    headers = acc["headers"]
    _set_tank_volume(client, headers, 20)

    normal = client.post(
        "/api/water-changes",
        json={
            "clientRequestId": f"qa-wc-{_uniq('')}",
            "volumeL": 6,
            "waterType": "RO",
        },
        headers=headers,
    )
    assert normal.status_code == 201, normal.text
    data = normal.json()["data"]
    print("[B5] 6L/20L -> changeRatio", data["changeRatio"], "warning", data["warning"])
    assert data["changeRatio"] == 0.3
    assert data["waterType"] == "RO"

    too_large = client.post(
        "/api/water-changes",
        json={
            "clientRequestId": f"qa-wc-big-{_uniq('')}",
            "volumeL": 50,
            "waterType": "RO",
        },
        headers=headers,
    )
    print("[B5] 50L 未确认 ->", too_large.status_code, too_large.json())
    assert too_large.status_code == 409
    assert too_large.json()["code"] == 3002

    confirmed = client.post(
        "/api/water-changes",
        json={
            "clientRequestId": f"qa-wc-big2-{_uniq('')}",
            "volumeL": 50,
            "waterType": "RO",
            "confirmLargeVolume": True,
        },
        headers=headers,
    )
    print("[B5] 50L 已确认 ->", confirmed.status_code, confirmed.json()["code"])
    assert confirmed.status_code == 201, confirmed.text
    assert confirmed.json()["data"]["volumeL"] == 50.0

    tap = client.post(
        "/api/water-changes",
        json={
            "clientRequestId": f"qa-wc-tap-{_uniq('')}",
            "volumeL": 5,
            "waterType": "TAP",
            "dechlorinated": False,
        },
        headers=headers,
    )
    assert tap.status_code == 201, tap.text
    tap_data = tap.json()["data"]
    print("[B5] TAP 未除氯 ->", tap.status_code, "warning:", tap_data["warning"])
    assert tap_data["warning"], "自来水未除氯应返回 warning"
    assert tap_data["dechlorinated"] is False


# ----------------------------------------------------------------------
# B6 时间线
# ----------------------------------------------------------------------
def test_b06_timeline_merges_and_sorts_desc(client: TestClient, acc: dict[str, Any]) -> None:
    """时间线包含刚建的加鱼/换水事件，倒序，字段齐全。"""
    headers = acc["headers"]
    species = _uniq("时间线鱼")
    livestock = _ok(
        client.post(
            "/api/livestock-events",
            json={
                "clientRequestId": f"qa-tl-{_uniq('')}",
                "eventType": "ADD",
                "speciesName": species,
                "count": 1,
            },
            headers=headers,
        )
    )
    water = _ok(
        client.post(
            "/api/water-changes",
            json={
                "clientRequestId": f"qa-tl-w-{_uniq('')}",
                "volumeL": 4,
                "waterType": "RO",
            },
            headers=headers,
        )
    )
    payload = _ok(
        client.get(
            "/api/timeline?types=livestock,water,maintenance,reading&limit=30", headers=headers
        )
    )
    items = payload["items"]
    print("[B6] 时间线条数:", len(items), "首条:", items[0]["id"] if items else None)
    ids = [item["id"] for item in items]
    assert f"livestock:{livestock['id']}" in ids
    assert f"water:{water['id']}" in ids

    for item in items:
        assert TIMELINE_FIELDS.issubset(set(item)), f"字段缺失: {TIMELINE_FIELDS - set(item)}"
        assert item["typeLabel"]
        assert item["occurredAt"]
    occurred = [item["occurredAt"] for item in items]
    assert occurred == sorted(occurred, reverse=True), "时间线必须倒序"

    only_water = _ok(client.get("/api/timeline?types=water&limit=30", headers=headers))["items"]
    print("[B6] types=water 条数:", len(only_water))
    assert only_water and all(item["type"] == "WATER_CHANGE" for item in only_water)


# ----------------------------------------------------------------------
# B7 健康分（SIMULATED 不参与扣分）
# ----------------------------------------------------------------------
def test_b07_health_score_excludes_simulated(client: TestClient, acc_c: dict[str, Any]) -> None:
    """健康分 0–100 + grade + components；仿真异常值不得扣分，真实值才扣分。"""
    headers = acc_c["headers"]
    now = datetime.now(timezone.utc)

    baseline = _ok(client.get("/api/health-score", headers=headers))
    print("[B7] 无数据基线:", baseline["score"], baseline["grade"], baseline["source"])
    assert 0 <= baseline["score"] <= 100
    assert baseline["grade"] in {"优", "良", "注意", "告急"}
    codes = {item["code"] for item in baseline["components"]}
    assert {"waterTemp", "ph", "nh3", "no2", "maintenance", "freshness"} <= codes
    assert baseline["source"] == "NO_DATA"

    # 插入一条极端 SIMULATED 水温（40°C），故意在目标带 23–24°C 之外
    db = SessionLocal()
    try:
        db.add(
            Reading(
                owner_id=acc_c["id"],
                metric="WATER_TEMP",
                value=40.0,
                unit="°C",
                property_key="temperature",
                source="SIMULATION",
                source_device_id="sim-qa",
                quality="SIMULATED",
                ts=iso_utc(now - timedelta(hours=1)),
            )
        )
        db.commit()
    finally:
        db.close()

    simulated = _ok(client.get("/api/health-score", headers=headers))
    temp_component = next(i for i in simulated["components"] if i["code"] == "waterTemp")
    print(
        "[B7] 仅仿真 40°C 时: score",
        simulated["score"],
        "| source",
        simulated["source"],
        "| waterTemp",
        temp_component["score"],
        temp_component["reason"],
    )
    assert simulated["score"] == baseline["score"], "仿真数据不得影响健康分"
    assert simulated["source"] == "NO_DATA"
    assert temp_component["score"] == 0.0
    assert "暂无真实水温数据" in temp_component["reason"]

    # 真实（MANUAL）数据必须计入：氨氮无仿真序列，0.01 ≤ warn 0.02 → 满分 15
    in_band = _ok(
        client.post(
            "/api/readings",
            json={
                "metric": "NH3",
                "value": 0.01,
                "ts": iso_utc(now - timedelta(minutes=2)),
                "note": "QA 氨氮达标真实值",
            },
            headers=headers,
        )
    )
    assert in_band["quality"] == "MANUAL"
    good = _ok(client.get("/api/health-score", headers=headers))
    good_nh3 = next(i for i in good["components"] if i["code"] == "nh3")
    print("[B7] 真实 NH3=0.01 后: score", good["score"], "| source", good["source"], "|", good_nh3["reason"])
    assert good_nh3["score"] == 15.0, "氨氮达标真实值应满分"
    assert good["score"] > baseline["score"]
    assert good["source"] == "PARTIAL"

    # 真实超标值（0.5 ≥ floor 0.1）必须扣满，证明扣分链路没有被整体短路
    _ok(
        client.post(
            "/api/readings",
            json={
                "metric": "NH3",
                "value": 0.5,
                "ts": iso_utc(now - timedelta(minutes=1)),
                "note": "QA 氨氮超标真实值",
            },
            headers=headers,
        )
    )
    bad = _ok(client.get("/api/health-score", headers=headers))
    bad_nh3 = next(i for i in bad["components"] if i["code"] == "nh3")
    print("[B7] 真实 NH3=0.5 后: score", bad["score"], "|", bad_nh3["score"], bad_nh3["reason"])
    assert bad_nh3["score"] == 0.0
    assert bad["score"] < good["score"], "真实超标值必须扣分"


# ----------------------------------------------------------------------
# B8 周报
# ----------------------------------------------------------------------
def test_b08_weekly_report_structure(client: TestClient, acc: dict[str, Any]) -> None:
    """offset=0 结构完整，offset=1 可用且周期不同。"""
    headers = acc["headers"]
    this_week = _ok(client.get("/api/reports/weekly?offset=0", headers=headers))
    expected = {
        "period",
        "waterTemp",
        "waterQuality",
        "maintenance",
        "creatures",
        "readingsAdded",
        "healthScoreTrend",
        "anomaliesCount",
        "generatedAt",
    }
    print("[B8] offset=0 keys:", sorted(this_week), "period:", this_week["period"])
    assert expected <= set(this_week)
    assert {"from", "to", "weekLabel"} <= set(this_week["period"])
    assert this_week["period"]["from"] < this_week["period"]["to"]

    last_week = _ok(client.get("/api/reports/weekly?offset=1", headers=headers))
    print("[B8] offset=1 period:", last_week["period"])
    assert last_week["period"]["from"] < this_week["period"]["from"]


# ----------------------------------------------------------------------
# B9 异常检测
# ----------------------------------------------------------------------
def test_b09_anomalies_ignores_simulated_but_detects_manual(client: TestClient) -> None:
    """GET/POST 异常接口可用；SIMULATED 不触发，MANUAL 真实异常必须触发。

    用本用例内新注册账户，保证「无任何历史读数」的前提（避免与健康分用例互相污染）。
    """
    fresh = _register(client, "qa-anom-")
    headers = fresh["headers"]
    empty = _ok(client.get("/api/anomalies", headers=headers))
    print("[B9] 初始 anomalies:", empty)
    assert empty["items"] == []

    now = datetime.now(timezone.utc)
    db = SessionLocal()
    try:
        for offset_day, value in enumerate((7.0, 6.9, 6.8)):
            db.add(
                Reading(
                    owner_id=fresh["id"],
                    metric="PH",
                    value=value,
                    unit="",
                    property_key="ph",
                    source="SIMULATION",
                    source_device_id="sim-qa",
                    quality="SIMULATED",
                    ts=iso_utc(now - timedelta(days=2 - offset_day)),
                )
            )
        db.commit()
    finally:
        db.close()

    simulated_only = _ok(client.get("/api/anomalies", headers=headers))
    print("[B9] 仅仿真 pH 连续下降 ->", simulated_only["items"])
    assert simulated_only["items"] == [], "仿真数据不得触发异常"

    for offset_day, value in enumerate((7.0, 6.8, 6.5)):
        _ok(
            client.post(
                "/api/readings",
                json={
                    "metric": "PH",
                    "value": value,
                    "ts": iso_utc(now - timedelta(days=2 - offset_day, minutes=10)),
                    "note": "QA pH 下降序列",
                },
                headers=headers,
            )
        )

    detected = _ok(client.get("/api/anomalies", headers=headers))
    codes = [item["code"] for item in detected["items"]]
    print("[B9] 真实 pH 数据 -> 触发:", codes)
    assert "PH_DROP_3D" in codes, "真实 pH 连续下降必须触发异常"
    for item in detected["items"]:
        assert item["kind"] == "ANOMALY"
        assert item["message"]

    recomputed = _ok(client.post("/api/anomalies/recompute", headers=headers))
    print("[B9] recompute ->", recomputed["evaluatedAt"], len(recomputed["items"]), "条")
    assert recomputed["evaluatedAt"]
    assert recomputed["items"]


# ----------------------------------------------------------------------
# B10 无凭证隐藏（硬性）
# ----------------------------------------------------------------------
def test_b10_no_credentials_hides_everything(client: TestClient, acc: dict[str, Any]) -> None:
    """无米家凭证时：开关列表为空、两处 options.sources 为空、无 SIMULATION 卡片。"""
    headers = acc["headers"]
    switches = _ok(client.get("/api/custom-switches", headers=headers))
    print("[B10] custom-switches:", switches)
    assert switches["items"] == []
    assert switches["total"] == 0
    assert all(item.get("sourceKind") != "SIMULATION" for item in switches["items"])

    switch_options = _ok(client.get("/api/custom-switches/options", headers=headers))
    metric_options = _ok(client.get("/api/metric-bindings/options", headers=headers))
    print("[B10] switch options.sources:", switch_options["sources"])
    print("[B10] metric options.sources:", metric_options["sources"])
    assert switch_options["sources"] == []
    assert metric_options["sources"] == []

    catalog = _ok(client.get("/api/custom-switches/catalog", headers=headers))
    assert catalog["categories"], "分类目录应表驱动返回（与凭证无关）"


# ----------------------------------------------------------------------
# B11 档位与仪表
# ----------------------------------------------------------------------
def test_b11_level_and_gauge_switches(client: TestClient, acc: dict[str, Any]) -> None:
    """LEVEL 下发 SET_LEVEL 返回档位名；GAUGE 下发控制被 1001 拒绝。"""
    headers = acc["headers"]
    level = _ok(
        client.post(
            "/api/custom-switches",
            json={
                "name": _uniq("二档水泵"),
                "category": "OTHER",
                "controlKind": "LEVEL",
                "optionsJson": json.dumps(
                    [
                        {"value": 1, "label": "一档"},
                        {"value": 2, "label": "二档"},
                        {"value": 3, "label": "三档"},
                    ],
                    ensure_ascii=False,
                ),
            },
            headers=headers,
        )
    )
    print("[B11] LEVEL switch:", level["id"], level["controlKind"], level["options"])
    assert level["controlKind"] == "LEVEL"
    assert len(level["options"]) == 3

    command = client.post(
        f"/api/custom-switches/{level['id']}/command",
        json={"command": "SET_LEVEL", "value": 2},
        headers=headers,
    )
    print("[B11] SET_LEVEL 2 ->", command.status_code, command.json()["data"])
    data = _ok(command)
    assert data["levelLabel"] == "二档"
    assert data["mode"] == "LEVEL"

    gauge = _ok(
        client.post(
            "/api/custom-switches",
            json={
                "name": _uniq("滤材寿命表"),
                "category": "OTHER",
                "controlKind": "GAUGE",
                "gaugeMetricKey": "FILTER_LIFE_PERCENT",
                "valueUnit": "%",
            },
            headers=headers,
        )
    )
    rejected = client.post(
        f"/api/custom-switches/{gauge['id']}/command", json={"command": "ON"}, headers=headers
    )
    print("[B11] GAUGE 控制 ->", rejected.status_code, rejected.json())
    assert rejected.status_code == 400
    assert rejected.json()["code"] == 1001


# ----------------------------------------------------------------------
# B12 维护记录
# ----------------------------------------------------------------------
def test_b12_maintenance_records_and_metadata_untouched(
    client: TestClient, acc: dict[str, Any]
) -> None:
    """维护时间线/一次性记录可用；新代码不再把事件语义写进 metadata_json。"""
    headers = acc["headers"]
    before = _ok(client.get("/api/maintenance/timeline", headers=headers))
    print("[B12] timeline 初始条数:", len(before["items"]))

    created = client.post(
        "/api/maintenance/records",
        json={"type": "WATER_CHANGE", "note": "QA 一次性换水记录"},
        headers=headers,
    )
    assert created.status_code == 201, created.text
    record = created.json()["data"]
    print("[B12] 新建记录:", record)

    after = _ok(client.get("/api/maintenance/timeline", headers=headers))
    assert len(after["items"]) == len(before["items"]) + 1
    print("[B12] 时间线首条:", {k: after["items"][0][k] for k in ("id", "type", "typeLabel", "doneOn")})
    assert after["items"][0]["type"] == "WATER_CHANGE"
    assert after["items"][0]["typeLabel"]

    rows = _sql(
        "SELECT id, event_type, metadata_json FROM maintenance_logs WHERE owner_id = ? ORDER BY id DESC LIMIT 1",
        (acc["id"],),
    )
    print("[B12] maintenance_logs 最新行:", rows[0])
    assert rows[0][1] == "WATER_CHANGE"
    assert rows[0][2] is None, "换水类一次性记录不应再写 metadata_json"

    # 新代码新建的日志不得包含旧语义键（name/count/volume）
    legacy_rows = _sql(
        "SELECT metadata_json FROM maintenance_logs WHERE owner_id = ? AND metadata_json IS NOT NULL",
        (acc["id"],),
    )
    for (raw,) in legacy_rows:
        parsed = json.loads(raw)
        assert not ({"name", "count", "volume"} & set(parsed)), f"metadata_json 仍含旧语义: {raw}"


# ----------------------------------------------------------------------
# B13 SPA 回退
# ----------------------------------------------------------------------
@pytest.mark.parametrize("path", ["/", "/aquarium", "/creatures", "/reports", "/login"])
def test_b13_spa_fallback(client: TestClient, path: str) -> None:
    """前端路由由后端回退到 index.html。

    依赖 `frontend/dist`（后端仅在 dist 存在时挂载 SPA 回退）。CI 先 `npm run build`
    再跑 pytest（ci.yml:29-36）；本地未构建时跳过而不是误报失败。
    """
    from app.config import PROJECT_ROOT

    if not (PROJECT_ROOT / "frontend" / "dist" / "index.html").is_file():
        pytest.skip("前端未构建（frontend/dist 缺失），先在 frontend 下 npm run build")
    response = client.get(path)
    body = response.text
    print(f"[B13] GET {path} ->", response.status_code, response.headers.get("content-type"))
    assert response.status_code == 200, f"{path} -> {response.status_code}"
    assert "text/html" in response.headers.get("content-type", "")
    assert '<div id="root">' in body or "/assets/" in body


# ----------------------------------------------------------------------
# C1/C3 数据层
# ----------------------------------------------------------------------
def test_c01_schema_tables_indexes_constraints() -> None:
    """tanks / livestock_events / water_change_events 表、索引与 CHECK 真实存在。"""
    tables = {
        row[0] for row in _sql("SELECT name FROM sqlite_master WHERE type='table'")
    }
    required = {"tanks", "livestock_events", "water_change_events", "readings", "maintenance_logs"}
    print("[C1] 表:", sorted(required & tables))
    assert required <= tables

    livestock_cols = {row[1] for row in _sql("PRAGMA table_info(livestock_events)")}
    print("[C1] livestock_events 列:", sorted(livestock_cols))
    assert {
        "owner_id",
        "tank_id",
        "event_type",
        "species_name",
        "count",
        "size_cm",
        "event_date",
        "client_request_id",
    } <= livestock_cols

    water_cols = {row[1] for row in _sql("PRAGMA table_info(water_change_events)")}
    assert {"volume_l", "water_type", "dechlorinated", "client_request_id", "event_at"} <= water_cols

    indexes = {row[0] for row in _sql("SELECT name FROM sqlite_master WHERE type='index'")}
    print("[C1] 关键索引:", sorted(i for i in indexes if "livestock" in i or "water" in i))
    for expected in (
        "idx_livestock_owner_date",
        "idx_livestock_owner_species",
        "idx_livestock_owner_type",
        "idx_water_owner_at",
        "idx_water_owner_type",
    ):
        assert expected in indexes, f"缺少索引 {expected}"

    # 唯一约束（幂等基础）
    assert "uq_livestock_client" in _ddl("livestock_events")
    assert "uq_water_client" in _ddl("water_change_events")

    # CHECK 约束必须真实生效：
    with pytest.raises(sqlite3.IntegrityError):
        _insert_violating_volume()


def _ddl(table: str) -> str:
    rows = _sql("SELECT sql FROM sqlite_master WHERE type='table' AND name = ?", (table,))
    return rows[0][0] if rows else ""


def _insert_violating_volume() -> None:
    """直接插入 volume_l=0 必须被 CHECK 拒绝。"""
    conn = sqlite3.connect(_db_path())
    try:
        conn.execute(
            "INSERT INTO water_change_events "
            "(owner_id, tank_id, event_type, volume_l, water_type, dechlorinated, event_at, client_request_id, created_at) "
            "VALUES (99999, 1, 'CHANGE', 0, 'RO', 0, '2025-01-01T00:00:00Z', 'qa-violate', '2025-01-01T00:00:00Z')"
        )
        conn.commit()
    finally:
        conn.close()


def test_c03_reading_and_maintenance_columns() -> None:
    """readings 有 property_key/binding_id；maintenance_logs 有 event_type/metadata_json。"""
    reading_cols = {row[1] for row in _sql("PRAGMA table_info(readings)")}
    log_cols = {row[1] for row in _sql("PRAGMA table_info(maintenance_logs)")}
    print("[C3] readings:", sorted(reading_cols))
    print("[C3] maintenance_logs:", sorted(log_cols))
    assert {"property_key", "binding_id"} <= reading_cols
    assert {"event_type", "metadata_json"} <= log_cols


# ----------------------------------------------------------------------
# C2 旧库迁移
# ----------------------------------------------------------------------
def test_c02_legacy_metadata_migration(client: TestClient) -> None:
    """metadata_json 加鱼记录搬入 livestock_events；幂等；不可解析记录保留并标 legacy。

    说明：必须用「本用例内新注册」的账户——启动期 init_db 会对已有维护日志的账户
    跑一次迁移并把 event_migration_version 置为 1，复用共享账户会让本用例空转。
    """
    mig = _register(client, "qa-mig-")
    owner_id = mig["id"]
    db = SessionLocal()
    try:
        task = MaintenanceTask(
            owner_id=owner_id,
            title="QA 迁移父任务",
            type="ADD_FISH",
            interval_days=0,
            next_due_on="2025-01-01",
            last_done_on="2025-01-01",
            status="DONE",
        )
        db.add(task)
        db.commit()
        db.refresh(task)

        good = MaintenanceLog(
            owner_id=owner_id,
            task_id=task.id,
            done_on="2025-01-01",
            done_at="2025-01-01T08:00:00Z",
            next_due_on="2025-01-01",
            event_type="ADD_FISH",
            metadata_json=json.dumps(
                {"name": "迁移测试鱼", "count": 2, "size": 3.0}, ensure_ascii=False
            ),
        )
        bad = MaintenanceLog(
            owner_id=owner_id,
            task_id=task.id,
            done_on="2025-01-02",
            done_at="2025-01-02T08:00:00Z",
            next_due_on="2025-01-02",
            event_type="ADD_FISH",
            metadata_json=json.dumps({"name": "缺数量鱼"}, ensure_ascii=False),
        )
        db.add_all([good, bad])
        db.commit()
        good_id, bad_id = good.id, bad.id
    finally:
        db.close()

    db = SessionLocal()
    try:
        first = EventMigrationService(db, owner_id=owner_id).run()
    finally:
        db.close()
    print("[C2] 首次迁移:", first)
    assert first["migrated"] == 1
    assert first["failed"] == 1

    migrated = _sql(
        "SELECT id, event_type, species_name, count, maintenance_log_id, client_request_id "
        "FROM livestock_events WHERE owner_id = ? AND client_request_id = ?",
        (owner_id, f"legacy-{good_id}"),
    )
    print("[C2] 迁移结果行:", migrated)
    assert migrated, "应搬入 livestock_events 且 clientRequestId=legacy-{id}"
    assert migrated[0][1] == "ADD"
    assert migrated[0][2] == "迁移测试鱼"
    assert migrated[0][3] == 2
    assert migrated[0][4] == good_id

    bad_meta = _sql("SELECT metadata_json FROM maintenance_logs WHERE id = ?", (bad_id,))
    print("[C2] 不可解析记录保留:", bad_meta[0][0])
    assert bad_meta, "不可解析记录必须保留"
    assert json.loads(bad_meta[0][0])["legacy"] is True

    db = SessionLocal()
    try:
        second = EventMigrationService(db, owner_id=owner_id).run()
    finally:
        db.close()
    print("[C2] 重复运行:", second)
    assert second["migrated"] == 0, "迁移必须幂等"

    duplicates = _sql(
        "SELECT COUNT(*) FROM livestock_events WHERE owner_id = ? AND client_request_id = ?",
        (owner_id, f"legacy-{good_id}"),
    )
    assert duplicates[0][0] == 1


# ----------------------------------------------------------------------
# 缺陷回归用例（D-1..D-4 已由工程师修复，QA 复核后清理 xfail 标记；断言强度保持不变）
# ----------------------------------------------------------------------
def test_d01_new_account_receives_seeded_data(client: TestClient) -> None:
    """auth_service 声称新账户获得幂等预置数据（演示生物/维护任务/趋势/演示设备）。

    修复：seed_database 内 SettingRepo(db, owner_id=owner_id) 显式传账户，
    避免免认证路径读到 bootstrap 的 seed_version 而漏种新账户。
    """
    fresh = _register(client, "qa-seed-")
    headers = fresh["headers"]
    creatures = _ok(client.get("/api/creatures", headers=headers))["items"]
    maintenance = _ok(client.get("/api/maintenance?view=all", headers=headers))["items"]
    seeded_readings = _sql("SELECT COUNT(*) FROM readings WHERE owner_id = ?", (fresh["id"],))[0][0]
    print(
        "[D1] 新账户", fresh["id"], "creatures:", len(creatures),
        "maintenance:", len(maintenance), "seeded readings:", seeded_readings,
    )
    assert creatures, "新账户应有预置演示生物（auth_service 注释承诺）"
    assert maintenance, "新账户应有预置维护任务"
    assert seeded_readings > 0, "新账户应有 30 天趋势基线（readings 落库）"


def test_d02_duplicate_manual_reading_same_second(client: TestClient) -> None:
    """同一秒内两次补录同一指标，应被去重（唯一约束/服务层幂等）。

    修复：create_manual 先按 (metric, ts, source=MANUAL) 查重，命中返回已存在记录，
    规避 SQLite 可空列 NULL != NULL 导致唯一约束失效。
    """
    fresh = _register(client, "qa-dup-")
    headers = fresh["headers"]
    now = iso_utc(datetime.now(timezone.utc))
    for value in (23.5, 24.5):
        _ok(
            client.post(
                "/api/readings",
                json={"metric": "WATER_TEMP", "value": value, "ts": now},
                headers=headers,
            )
        )
    rows = _sql(
        "SELECT value FROM readings WHERE owner_id = ? AND metric = 'WATER_TEMP' AND ts = ?",
        (fresh["id"], now),
    )
    print("[D2] 同一 (metric, ts, source) 落库行:", rows)
    assert len(rows) == 1, f"唯一约束失效，产生 {len(rows)} 条重复读数"


def test_d03_simulated_command_returns_ok(client: TestClient) -> None:
    """无凭证时控制应「回退仿真并返回 simulated=true, ok=true」（DEVICE_SWITCH_DESIGN 1.4）。

    修复：CustomSwitchService.command 无凭证分支显式置 ok=true（仿真源只认内置 4 个
    固定 id，用户自定义开关 id 不在其中，故服务层显式标记模拟执行成功）。
    """
    fresh = _register(client, "qa-cmd-")
    headers = fresh["headers"]
    switch = _ok(
        client.post(
            "/api/custom-switches",
            json={"name": _uniq("演示开关"), "category": "OTHER", "controlKind": "SWITCH"},
            headers=headers,
        )
    )
    result = _ok(
        client.post(
            f"/api/custom-switches/{switch['id']}/command",
            json={"command": "ON"},
            headers=headers,
        )
    )
    print("[D3] 无凭证 ON 回执:", result)
    assert result["simulated"] is True
    assert result["ok"] is True, f"回退仿真应回 ok=true，实际 {result['message']}"


def test_d04_maintenance_checkin_writes_typed_events(client: TestClient) -> None:
    """设计要求：maintenance_logs.metadata_json 冻结只读，加鱼/换水打卡应写类型化事件表。

    修复：check_in / create_record 改为写入 livestock_events / water_change_events，
    metadata_json 不再写入；creatureLink 从关联类型化事件派生。
    """
    fresh = _register(client, "qa-maint-")
    headers = fresh["headers"]
    species = _uniq("维护加鱼")

    record = _ok(
        client.post(
            "/api/maintenance/records",
            json={
                "type": "ADD_FISH",
                "note": "QA 维护加鱼",
                "creature": {"name": species, "category": "FISH", "count": 2},
            },
            headers=headers,
        )
    )
    meta = _sql("SELECT metadata_json FROM maintenance_logs WHERE id = ?", (record["id"],))[0][0]
    events = _sql(
        "SELECT COUNT(*) FROM livestock_events WHERE owner_id = ? AND species_name = ?",
        (fresh["id"], species),
    )[0][0]
    print("[D4] 维护加鱼 metadata_json:", meta, "| livestock_events:", events)
    assert meta is None, "API 不应再写 metadata_json"
    assert events == 1, "维护加鱼必须写入 typed livestock_events"

    task = _ok(
        client.post(
            "/api/maintenance",
            json={"title": _uniq("QA 周期换水"), "type": "WATER_CHANGE", "intervalDays": 7,
                  "nextDueOn": iso_utc(datetime.now(timezone.utc))[:10]},
            headers=headers,
        )
    )
    _ok(
        client.post(
            f"/api/maintenance/{task['id']}/check-in",
            json={"doneOn": iso_utc(datetime.now(timezone.utc))[:10], "note": "QA 周期换水打卡"},
            headers=headers,
        )
    )
    water_events = _sql(
        "SELECT COUNT(*) FROM water_change_events WHERE owner_id = ?", (fresh["id"],)
    )[0][0]
    print("[D4] 周期换水打卡后 water_change_events:", water_events)
    assert water_events == 1, "周期换水打卡必须同事务写 water_change_events"


def test_d05_legacy_duplicate_null_readings_still_boots(client: TestClient) -> None:
    """旧库含同 key 的 NULL 设备重复读数时，init_db 必须去重后归一，不得拒绝启动。

    修复前：`_normalize_reading_source_device()` 直接 UPDATE NULL→''，撞 uq_reading
    抛 IntegrityError → 应用拒绝启动。修复后：先按 (owner,metric,ts,source) 去重
    保留 MIN(id)，再 UPDATE。
    """
    from app.db.init_db import init_db

    owner = 990001  # 独立 owner，避免与用例数据互相干扰
    conn = sqlite3.connect(_db_path())
    try:
        for value in (23.5, 24.5):
            conn.execute(
                "INSERT INTO readings (owner_id, metric, value, unit, source, source_device_id, "
                "quality, ts, created_at) VALUES (?, 'WATER_TEMP', ?, '°C', 'MANUAL', NULL, "
                "'MANUAL', '2026-01-01T00:00:00Z', '2026-01-01T00:00:00Z')",
                (owner, value),
            )
        conn.commit()
        before = conn.execute(
            "SELECT COUNT(*) FROM readings WHERE owner_id = ? AND source_device_id IS NULL", (owner,)
        ).fetchone()[0]
    finally:
        conn.close()
    assert before == 2

    init_db()  # 修复前此处抛 IntegrityError；现应静默去重归一

    rows = _sql(
        "SELECT id, value, source_device_id FROM readings WHERE owner_id = ? ORDER BY id", (owner,)
    )
    nulls = _sql(
        "SELECT COUNT(*) FROM readings WHERE owner_id = ? AND source_device_id IS NULL", (owner,)
    )[0][0]
    print("[D5] 旧库重复 NULL 行 -> 启动后:", rows, "| 剩余 NULL:", nulls)
    assert len(rows) == 1, "同 key 重复行应去重保留 1 行"
    assert rows[0][1] == 23.5, "应保留 MIN(id) 的那条"
    assert rows[0][2] == "", "归一后 source_device_id 应为空串"
    assert nulls == 0


def test_d06_water_change_write_readings_never_writes_null(client: TestClient) -> None:
    """换水「同时写读数」不得再产生 NULL 设备行/重复行（P1 触发面 + 幂等）。"""
    fresh = _register(client, "qa-wr-")
    headers = fresh["headers"]
    _set_tank_volume(client, headers, 20)
    for index in range(2):
        _ok(
            client.post(
                "/api/water-changes",
                json={
                    "clientRequestId": f"qa-wr-{_uniq('')}-{index}",
                    "volumeL": 6,
                    "waterType": "RO",
                    "phAfter": 6.8,
                    "eventAt": "2026-11-28T00:00:00Z",
                    "writeReadings": True,
                },
                headers=headers,
            )
        )
    rows = _sql(
        "SELECT id, value, source_device_id FROM readings "
        "WHERE owner_id = ? AND metric = 'PH' AND source = 'MANUAL'",
        (fresh["id"],),
    )
    nulls = _sql(
        "SELECT COUNT(*) FROM readings WHERE owner_id = ? AND source_device_id IS NULL", (fresh["id"],)
    )[0][0]
    print("[D6] 两次 writeReadings 后的 PH 行:", rows, "| NULL 行:", nulls)
    assert len(rows) == 1, "同 (metric, ts) 应幂等跳过，不产生重复"
    assert rows[0][2] == "", "source_device_id 应为空串，不得为 NULL"
    assert nulls == 0


def test_d07_maintenance_event_time_and_final_count(client: TestClient) -> None:
    """维护打卡换水事件 event_at 应等于 log.done_at；creatureLink.finalCount 应为档案累计。"""
    fresh = _register(client, "qa-r56-")
    headers = fresh["headers"]
    today = iso_utc(datetime.now(timezone.utc))[:10]

    task = _ok(
        client.post(
            "/api/maintenance",
            json={"title": _uniq("QA 周期换水"), "type": "WATER_CHANGE",
                  "intervalDays": 7, "nextDueOn": today},
            headers=headers,
        )
    )
    data = _ok(
        client.post(
            f"/api/maintenance/{task['id']}/check-in",
            json={"doneOn": today, "note": "R5", "water": {"volumeL": 8, "waterType": "RO"}},
            headers=headers,
        )
    )
    log_id, done_at = data["log"]["id"], data["log"]["doneAt"]
    events = _sql(
        "SELECT event_at FROM water_change_events WHERE owner_id = ? AND maintenance_log_id = ?",
        (fresh["id"], log_id),
    )
    print("[D7] log.doneAt:", done_at, "| water_event.event_at:", events)
    assert events and events[0][0] == done_at, "换水事件 event_at 应等于打卡时刻"

    first = _ok(
        client.post(
            "/api/maintenance/records",
            json={"type": "ADD_FISH", "creature": {"name": "QA累计鱼", "category": "FISH", "count": 2}},
            headers=headers,
        )
    )
    second = _ok(
        client.post(
            "/api/maintenance/records",
            json={"type": "ADD_FISH", "creature": {"name": "QA累计鱼", "category": "FISH", "count": 1}},
            headers=headers,
        )
    )
    archived = _sql(
        "SELECT count FROM creatures WHERE owner_id = ? AND name = 'QA累计鱼'", (fresh["id"],)
    )[0][0]
    print(
        "[D7] finalCount 第一/第二次:",
        first["creatureLink"]["finalCount"], second["creatureLink"]["finalCount"],
        "| 档案累计:", archived,
    )
    assert first["creatureLink"]["finalCount"] == 2
    assert second["creatureLink"]["finalCount"] == 3 == archived, "finalCount 应为档案累计，不得低报"
