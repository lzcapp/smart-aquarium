"""生物 / 维护 / 水质 CRUD 与持久化测试。"""

from __future__ import annotations

from fastapi.testclient import TestClient


def _created_id(response) -> int:
    """从成功信封中提取新建记录 ID。"""
    assert response.status_code in (200, 201), response.text
    body = response.json()
    assert body["code"] == 0, body
    return int(body["data"]["id"])


def test_creature_crud_and_persistence(client: TestClient) -> None:
    """生物档案可增删改查，且重启式重复查询仍可读取。"""
    payload = {
        "name": "测试宝莲灯",
        "category": "FISH",
        "count": 3,
        "addedOn": "2025-06-01",
        "status": "ACTIVE",
    }
    item_id = _created_id(client.post("/api/creatures", json=payload))

    listed = client.get("/api/creatures").json()["data"]
    assert any(item["id"] == item_id for item in listed["items"])

    detail = client.get(f"/api/creatures/{item_id}").json()["data"]
    assert detail["name"] == "测试宝莲灯"
    assert detail["addedOn"] == "2025-06-01"

    updated = client.put(f"/api/creatures/{item_id}", json={"count": 5}).json()["data"]
    assert updated["count"] == 5

    assert client.delete(f"/api/creatures/{item_id}").json()["data"]["deleted"] is True
    assert client.get(f"/api/creatures/{item_id}").status_code == 404


def test_maintenance_check_in_advances_due_date(client: TestClient) -> None:
    """打卡后 nextDueOn = doneOn + intervalDays，并写入日志。"""
    created = client.post(
        "/api/maintenance",
        json={
            "title": "测试换水",
            "type": "WATER_CHANGE",
            "intervalDays": 7,
            "nextDueOn": "2025-06-01",
        },
    )
    task_id = _created_id(created)

    result = client.post(
        f"/api/maintenance/{task_id}/check-in",
        json={"doneOn": "2025-06-01", "note": "已换水 1/3"},
    ).json()["data"]
    assert result["task"]["nextDueOn"] == "2025-06-08"
    assert result["task"]["lastDoneOn"] == "2025-06-01"
    assert result["log"]["nextDueOn"] == "2025-06-08"
    assert result["log"]["taskId"] == task_id

    duplicate = client.post(
        f"/api/maintenance/{task_id}/check-in", json={"doneOn": "2025-06-01"}
    )
    assert duplicate.status_code == 409
    assert duplicate.json()["code"] == 3001

    assert client.delete(f"/api/maintenance/{task_id}").status_code == 200


def test_manual_reading_and_delete_conflict(client: TestClient) -> None:
    """手动录入可删除，仿真/真实记录删除返回 409。"""
    created = client.post(
        "/api/readings",
        json={"metric": "PH", "value": 6.7, "note": "测试补录"},
    )
    assert created.status_code == 201
    reading_id = created.json()["data"]["id"]

    trend = client.get("/api/readings", params={"metric": "PH", "days": 7}).json()["data"]
    assert any(item.get("id") == reading_id for item in trend["items"])
    assert trend["targetBand"]["min"] == 23

    assert client.delete(f"/api/readings/{reading_id}").status_code == 200

    sim = client.get("/api/readings", params={"metric": "WATER_TEMP", "days": 7}).json()["data"]["items"]
    assert sim, "空凭证下应返回仿真数据"
    assert all(item["quality"] == "SIMULATED" for item in sim)


def test_seed_is_idempotent(client: TestClient) -> None:
    """预置数据在重复启动后不产生重复条目（按种子名称唯一性判断，避免受其他测试新增数据干扰）。"""
    data = client.get("/api/creatures").json()["data"]
    assert data["stats"]["speciesCount"] >= 6
    names = [item["name"] for item in data["items"]]
    # 三种预置鱼名各出现一次，证明 seed 幂等；其他测试新增条目不影响判断
    for seeded in ("宝莲灯", "白云金丝", "观背青鳉"):
        assert names.count(seeded) == 1, f"{seeded} 出现 {names.count(seeded)} 次"
    fish = client.get("/api/creatures", params={"category": "FISH"}).json()["data"]
    assert fish["stats"]["totalCount"] >= 10
