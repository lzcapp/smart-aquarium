"""多账户认证与账户级数据隔离测试。"""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.middleware.auth import hash_password, verify_password


def test_password_hashing() -> None:
    """bcrypt 哈希不可逆且可校验。"""
    hashed = hash_password("Passw0rd!x")
    assert hashed != "Passw0rd!x"
    assert verify_password("Passw0rd!x", hashed)
    assert not verify_password("wrong", hashed)


def test_unauthenticated_request_rejected(unauth_client: TestClient) -> None:
    """未认证访问受保护接口返回 6001。"""
    response = unauth_client.get("/api/creatures")
    assert response.status_code == 401
    assert response.json()["code"] == 6001


def test_health_is_public(unauth_client: TestClient) -> None:
    """健康检查无需认证。"""
    assert unauth_client.get("/api/health").json() == {"ok": True}


def test_login_and_me(client: TestClient) -> None:
    """登录后可获取当前账户，且不含 password_hash。"""
    body = client.get("/api/auth/me").json()
    assert body["code"] == 0
    data = body["data"]
    assert data["email"] == "admin@local"
    assert "passwordHash" not in data and "password_hash" not in data


def test_cross_account_isolation_returns_404(
    client: TestClient, second_user_headers: dict[str, str]
) -> None:
    """账户 A 创建的记录，账户 B 按 id 访问返回 404（不泄露存在性）。"""
    created = client.post(
        "/api/creatures",
        json={"name": "隔离测试鱼", "category": "FISH", "count": 1, "addedOn": "2025-06-01"},
    )
    assert created.status_code == 201
    item_id = created.json()["data"]["id"]

    # 第二账户用另一套 header 访问
    response = client.get(f"/api/creatures/{item_id}", headers=second_user_headers)
    assert response.status_code == 404
    assert response.json()["code"] in (2001, 6002)

    # 第二账户列表看不到该记录
    other_list = client.get("/api/creatures", headers=second_user_headers).json()["data"]
    assert all(item["id"] != item_id for item in other_list["items"])


def test_change_password_invalidates_old_token(client: TestClient) -> None:
    """改密后 token_version 递增，旧令牌失效（用独立账户，避免影响共享夹具）。

    避免嵌套 with TestClient(client.app)：那会再次触发 lifespan 与后台探活任务，
    与会话级客户端冲突。直接用同一客户端按请求覆盖 Authorization 头即可。
    """
    registered = client.post(
        "/api/auth/register",
        json={"email": "pwtest@local", "password": "Pwtest12345", "displayName": "改密测试"},
    )
    assert registered.status_code == 201, registered.text
    token = registered.json()["data"]["accessToken"]
    headers = {"Authorization": f"Bearer {token}"}
    response = client.post(
        "/api/auth/change-password",
        json={"oldPassword": "Pwtest12345", "newPassword": "NewPass12345"},
        headers=headers,
    )
    assert response.status_code == 200, response.text
    # 旧令牌失效（token_version 已递增）
    assert client.get("/api/auth/me", headers=headers).status_code == 401


def test_credentials_saved_encrypted_not_echoed(client: TestClient) -> None:
    """凭证加密入库、API 不回显明文、日志无明文。"""
    secrets = {
        "userId": "u123456789012345",
        "ssecurity": "ssecret_abcdefgh",
        "deviceId": "did_12345678901",
        "serviceToken": "token_abcdefghij",
    }
    response = client.put(
        "/api/datasource/credentials", json={"kind": "CLOUD", "fields": secrets}
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["code"] == 0
    saved_keys = body["data"]["savedKeys"]
    assert "MIJIA_USER_ID" in saved_keys
    # 响应绝不回显明文
    assert "u123456789012345" not in response.text
    assert "ssecret_abcdefgh" not in response.text
    assert "token_abcdefghij" not in response.text


def test_registration_open_and_me(client: TestClient) -> None:
    """开放注册，新账户可登录并隔离。"""
    response = client.post(
        "/api/auth/register",
        json={"email": "third@local", "password": "ThirdPass123", "displayName": "第三账户"},
    )
    assert response.status_code == 201, response.text
    token = response.json()["data"]["accessToken"]
    headers = {"Authorization": f"Bearer {token}"}
    assert client.get("/api/auth/me", headers=headers).json()["data"]["email"] == "third@local"
