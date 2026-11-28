"""领域事件测试：Tank / 加鱼联动 / 换水 / 时间线 / 幂等 / 迁移 / owner 隔离。"""

from __future__ import annotations

import uuid

from fastapi.testclient import TestClient


def _fresh_headers(client: TestClient) -> dict[str, str]:
    """注册独立账户，返回 Bearer 头。"""
    email = f"dom-{uuid.uuid4().hex[:12]}@local"
    response = client.post(
        "/api/auth/register",
        json={"email": email, "password": "DomainPass123", "displayName": "领域测试"},
    )
    assert response.status_code == 201, response.text
    return {"Authorization": f"Bearer {response.json()['data']['accessToken']}"}


def _default_tank(client: TestClient, headers: dict[str, str]) -> dict:
    tanks = client.get("/api/tanks", headers=headers).json()["data"]["items"]
    assert tanks, "新账户应自动创建默认缸"
    return tanks[0]


# ---------- Tank ----------

def test_default_tank_created_per_account(client: TestClient) -> None:
    """新账户自动创建唯一默认缸。"""
    headers = _fresh_headers(client)
    tank = _default_tank(client, headers)
    assert tank["isDefault"] is True
    assert tank["totalVolumeL"] > 0


def test_tank_crud_and_delete_guard(client: TestClient) -> None:
    """鱼缸增改删；有事件时删缸返回 409。"""
    headers = _fresh_headers(client)
    created = client.post(
        "/api/tanks",
        json={"name": "繁殖缸", "totalVolumeL": 30},
        headers=headers,
    )
    assert created.status_code == 201, created.text
    tank_id = created.json()["data"]["id"]

    updated = client.put(
        f"/api/tanks/{tank_id}", json={"totalVolumeL": 40}, headers=headers
    ).json()["data"]
    assert updated["totalVolumeL"] == 40

    # 在该缸加鱼后不可删除
    client.post(
        "/api/livestock-events",
        json={
            "clientRequestId": str(uuid.uuid4()),
            "eventType": "ADD",
            "speciesName": "缸内鱼",
            "category": "FISH",
            "count": 1,
            "tankId": tank_id,
        },
        headers=headers,
    )
    blocked = client.delete(f"/api/tanks/{tank_id}", headers=headers)
    assert blocked.status_code == 409


# ---------- Livestock ----------

def test_add_fish_upsert_creature(client: TestClient) -> None:
    """ADD 事件联动新建档案，重复加同种累加。"""
    headers = _fresh_headers(client)
    first = client.post(
        "/api/livestock-events",
        json={
            "clientRequestId": str(uuid.uuid4()),
            "eventType": "ADD",
            "speciesName": "联调青鳉",
            "category": "FISH",
            "count": 3,
            "sizeCm": 2.0,
        },
        headers=headers,
    )
    assert first.status_code == 201, first.text
    assert first.json()["data"]["creatureId"] is not None

    second = client.post(
        "/api/livestock-events",
        json={
            "clientRequestId": str(uuid.uuid4()),
            "eventType": "ADD",
            "speciesName": "联调青鳉",
            "category": "FISH",
            "count": 2,
        },
        headers=headers,
    )
    assert second.status_code == 201
    creatures = client.get("/api/creatures", headers=headers).json()["data"]["items"]
    matches = [item for item in creatures if item["name"] == "联调青鳉"]
    assert len(matches) == 1
    assert matches[0]["count"] == 5


def test_remove_exceeding_count_conflict(client: TestClient) -> None:
    """REMOVE 超过档案数量返回 409。"""
    headers = _fresh_headers(client)
    client.post(
        "/api/livestock-events",
        json={
            "clientRequestId": str(uuid.uuid4()),
            "eventType": "ADD",
            "speciesName": "少量鱼",
            "category": "FISH",
            "count": 2,
        },
        headers=headers,
    )
    response = client.post(
        "/api/livestock-events",
        json={
            "clientRequestId": str(uuid.uuid4()),
            "eventType": "REMOVE",
            "speciesName": "少量鱼",
            "category": "FISH",
            "count": 5,
        },
        headers=headers,
    )
    assert response.status_code == 409
    assert response.json()["code"] == 3001


def test_livestock_idempotent(client: TestClient) -> None:
    """相同 clientRequestId 重复提交返回同一条。"""
    headers = _fresh_headers(client)
    body = {
        "clientRequestId": str(uuid.uuid4()),
        "eventType": "ADD",
        "speciesName": "幂等鱼",
        "category": "FISH",
        "count": 1,
    }
    first = client.post("/api/livestock-events", json=body, headers=headers).json()["data"]
    second = client.post("/api/livestock-events", json=body, headers=headers).json()["data"]
    assert first["id"] == second["id"]
    # 档案数量只累加一次
    creatures = client.get("/api/creatures", headers=headers).json()["data"]["items"]
    matches = [item for item in creatures if item["name"] == "幂等鱼"]
    assert matches[0]["count"] == 1


def test_livestock_stats(client: TestClient) -> None:
    """统计返回累计加鱼数与平均体长。"""
    headers = _fresh_headers(client)
    for count, size in ((2, 2.0), (3, 3.0)):
        client.post(
            "/api/livestock-events",
            json={
                "clientRequestId": str(uuid.uuid4()),
                "eventType": "ADD",
                "speciesName": "统计鱼",
                "category": "FISH",
                "count": count,
                "sizeCm": size,
            },
            headers=headers,
        )
    stats = client.get("/api/livestock-events", headers=headers).json()["data"]["stats"]
    assert stats["totalAdded"] == 5
    assert stats["avgSizeCm"] == 2.5


# ---------- Water ----------

def test_water_change_ratio(client: TestClient) -> None:
    """换水比例 = 水量 / 缸容。"""
    headers = _fresh_headers(client)
    tank = _default_tank(client, headers)
    volume = tank["totalVolumeL"] / 2
    response = client.post(
        "/api/water-changes",
        json={"clientRequestId": str(uuid.uuid4()), "volumeL": volume, "waterType": "RO"},
        headers=headers,
    )
    assert response.status_code == 201, response.text
    assert abs(response.json()["data"]["changeRatio"] - 0.5) < 0.01


def test_water_over_volume_requires_confirm(client: TestClient) -> None:
    """超缸容 2 倍返回 409 3002，带 confirmLargeVolume 放行。"""
    headers = _fresh_headers(client)
    tank = _default_tank(client, headers)
    big = tank["totalVolumeL"] * 2.5
    blocked = client.post(
        "/api/water-changes",
        json={"clientRequestId": str(uuid.uuid4()), "volumeL": big, "waterType": "TAP"},
        headers=headers,
    )
    assert blocked.status_code == 409
    assert blocked.json()["code"] == 3002
    allowed = client.post(
        "/api/water-changes",
        json={
            "clientRequestId": str(uuid.uuid4()),
            "volumeL": big,
            "waterType": "TAP",
            "confirmLargeVolume": True,
        },
        headers=headers,
    )
    assert allowed.status_code == 201


def test_water_tap_warning(client: TestClient) -> None:
    """自来水未除氯返回 warning，不阻断保存。"""
    headers = _fresh_headers(client)
    response = client.post(
        "/api/water-changes",
        json={
            "clientRequestId": str(uuid.uuid4()),
            "volumeL": 10,
            "waterType": "TAP",
            "dechlorinated": False,
        },
        headers=headers,
    )
    assert response.status_code == 201
    assert response.json()["data"]["warning"] is not None


def test_water_idempotent_and_stats(client: TestClient) -> None:
    """换水幂等；统计返回总量与次数。"""
    headers = _fresh_headers(client)
    body = {"clientRequestId": str(uuid.uuid4()), "volumeL": 12, "waterType": "RO"}
    first = client.post("/api/water-changes", json=body, headers=headers).json()["data"]
    second = client.post("/api/water-changes", json=body, headers=headers).json()["data"]
    assert first["id"] == second["id"]
    stats = client.get("/api/water-changes", headers=headers).json()["data"]["stats"]
    assert stats["changeCount"] == 1
    assert stats["totalVolumeL"] == 12


# ---------- Timeline ----------

def test_timeline_merges_and_isolates(client: TestClient) -> None:
    """时间线归并多域事件；跨账户隔离。"""
    headers_a = _fresh_headers(client)
    headers_b = _fresh_headers(client)
    client.post(
        "/api/livestock-events",
        json={
            "clientRequestId": str(uuid.uuid4()),
            "eventType": "ADD",
            "speciesName": "时间线鱼",
            "category": "FISH",
            "count": 1,
        },
        headers=headers_a,
    )
    client.post(
        "/api/water-changes",
        json={"clientRequestId": str(uuid.uuid4()), "volumeL": 8, "waterType": "RO"},
        headers=headers_a,
    )
    items_a = client.get("/api/timeline", headers=headers_a).json()["data"]["items"]
    types = {item["type"] for item in items_a}
    assert "LIVESTOCK" in types and "WATER_CHANGE" in types
    # 账户 B 看不到 A 的事件
    items_b = client.get("/api/timeline", headers=headers_b).json()["data"]["items"]
    assert all(item["type"] != "LIVESTOCK" for item in items_b)


def test_timeline_type_filter(client: TestClient) -> None:
    """types 过滤只返回指定域。"""
    headers = _fresh_headers(client)
    client.post(
        "/api/livestock-events",
        json={
            "clientRequestId": str(uuid.uuid4()),
            "eventType": "ADD",
            "speciesName": "过滤鱼",
            "category": "FISH",
            "count": 1,
        },
        headers=headers,
    )
    items = client.get("/api/timeline", params={"types": "water"}, headers=headers).json()["data"]["items"]
    assert all(item["type"] == "WATER_CHANGE" for item in items)


# ---------- Migration ----------

def test_event_migration_idempotent() -> None:
    """旧 metadata_json 迁移幂等：重复运行不重复插入。"""
    from app.db.base import SessionLocal
    from app.services.event_migration_service import EventMigrationService

    db = SessionLocal()
    try:
        first = EventMigrationService(db).run()
        second = EventMigrationService(db).run()
        # 第二次因 event_migration_version=1 直接跳过，不新增
        assert second["migrated"] == 0
        assert "migrated" in first
    finally:
        db.close()


def test_event_migration_moves_legacy_log() -> None:
    """构造 legacy 日志 → 迁移服务把可解析项搬入类型化事件表。"""
    from app.db.base import SessionLocal
    from app.models.maintenance import MaintenanceLog, MaintenanceTask
    from app.services.event_migration_service import EventMigrationService
    from app.repositories.setting_repo import SettingRepo
    from app.utils.timeutil import iso_utc, today_str

    db = SessionLocal()
    try:
        # 重置该 owner 的迁移版本，强制重新扫描
        setting = SettingRepo(db, owner_id=1)
        setting.set("event_migration_version", "0")
        task = MaintenanceTask(
            owner_id=1,
            title="历史加鱼",
            type="ADD_FISH",
            interval_days=0,
            next_due_on=today_str(),
            status="DONE",
            created_at=iso_utc(),
            updated_at=iso_utc(),
        )
        db.add(task)
        db.commit()
        db.refresh(task)
        log = MaintenanceLog(
            owner_id=1,
            task_id=int(task.id),
            done_on=today_str(),
            done_at=iso_utc(),
            next_due_on=today_str(),
            event_type="ADD_FISH",
            metadata_json='{"name":"迁移宝莲灯","count":4,"size_cm":2.8,"price":15}',
            created_at=iso_utc(),
        )
        db.add(log)
        db.commit()
        db.refresh(log)
        log_id = int(log.id)

        EventMigrationService(db).run()

        from app.repositories.livestock_event_repo import LivestockEventRepo

        migrated = LivestockEventRepo(db, owner_id=1).find_by_client_id(f"legacy-{log_id}")
        assert migrated is not None
        assert migrated.species_name == "迁移宝莲灯"
        assert migrated.count == 4
    finally:
        db.close()



# ---------- P1 回归：旧库重复 NULL 读数归一化不阻断启动 ----------

def test_normalize_dedupes_duplicate_null_readings(client: TestClient) -> None:
    """旧库含同键重复 NULL 读数 → 归一化去重后每组仅 1 行、device=''、NULL 清零、不抛错。

    声明 client 夹具以确保建表/迁移已执行（单独 -k/分片运行时不依赖其它用例的副作用）。
    """
    from sqlalchemy import text

    from app.db.base import engine
    from app.db.init_db import _normalize_reading_source_device

    _ = client  # 仅用于触发 conftest 建表/迁移夹具
    ts = "2020-01-01T00:00:00Z"  # 唯一历史时间戳，避免与种子/其他用例冲突
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM readings WHERE metric='WATER_TEMP' AND ts=:ts"), {"ts": ts})
        for value in (22.1, 22.9):
            conn.execute(
                text(
                    "INSERT INTO readings "
                    "(owner_id,metric,value,unit,source,source_device_id,quality,ts,created_at) "
                    "VALUES (1,'WATER_TEMP',:v,'','MANUAL',NULL,'MANUAL',:ts,:ts)"
                ),
                {"v": value, "ts": ts},
            )

    # 归一化不应因重复键撞唯一约束而抛错
    _normalize_reading_source_device()

    with engine.connect() as conn:
        rows = conn.execute(
            text("SELECT id, source_device_id FROM readings WHERE metric='WATER_TEMP' AND ts=:ts"),
            {"ts": ts},
        ).all()
        null_left = conn.execute(
            text("SELECT COUNT(*) FROM readings WHERE source_device_id IS NULL")
        ).scalar()
    assert len(rows) == 1, "同键重复 NULL 读数应去重为 1 行"
    assert rows[0][1] == "", "归一化后 source_device_id 应为空串"
    assert int(null_left or 0) == 0, "不应残留 NULL"
    # 幂等：再次归一化不报错、不重复处理
    _normalize_reading_source_device()


def test_water_write_readings_no_null_duplicates(client: TestClient) -> None:
    """新账户两次同 eventAt 换水（writeReadings）不产生 NULL 重复，重启归一化仍正常。"""
    from sqlalchemy import text

    from app.db.base import engine
    from app.db.init_db import _normalize_reading_source_device

    headers = _fresh_headers(client)
    # 取当前账户 id
    me = client.get("/api/auth/me", headers=headers).json()["data"]
    owner_id = int(me["id"])
    event_at = "2020-02-02T00:00:00Z"

    for _ in range(2):
        resp = client.post(
            "/api/water-changes",
            json={
                "clientRequestId": str(uuid.uuid4()),
                "volumeL": 5,
                "waterType": "RO",
                "phAfter": 6.5,
                "eventAt": event_at,
                "writeReadings": True,
            },
            headers=headers,
        )
        assert resp.status_code == 201, resp.text

    with engine.connect() as conn:
        null_rows = conn.execute(
            text(
                "SELECT COUNT(*) FROM readings WHERE owner_id=:o AND metric='PH' "
                "AND ts=:ts AND source_device_id IS NULL"
            ),
            {"o": owner_id, "ts": event_at},
        ).scalar()
        ph_rows = conn.execute(
            text(
                "SELECT COUNT(*) FROM readings WHERE owner_id=:o AND metric='PH' AND ts=:ts"
            ),
            {"o": owner_id, "ts": event_at},
        ).scalar()
    assert int(null_rows or 0) == 0, "writeReadings 不应写 NULL 读数"
    assert int(ph_rows or 0) == 1, "同 eventAt 的 PH 读数应幂等去重为 1 行"

    # 模拟重启：归一化应无副作用、不抛错
    _normalize_reading_source_device()
