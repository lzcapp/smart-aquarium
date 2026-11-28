"""测试夹具：临时 SQLite、安全密钥、认证客户端与空凭证环境。

必须在导入 app 之前设置环境变量，确保引擎指向临时数据库。
"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path
from typing import Iterator

import pytest
from cryptography.fernet import Fernet

_TMP_DIR = tempfile.mkdtemp(prefix="smart-aquarium-test-")
os.environ["SMART_AQUARIUM_TESTING"] = "1"
os.environ["DB_PATH"] = str(Path(_TMP_DIR) / "test.db")
os.environ["DATA_SOURCE_MODE"] = "auto"
os.environ["SIM_SEED"] = "42"
# 安全配置：测试环境固定值，绝不为空
os.environ["JWT_SECRET"] = "test-jwt-secret-only-for-unit-tests-0123456789"
os.environ["CREDENTIAL_MASTER_KEY"] = Fernet.generate_key().decode("utf-8")
os.environ["BOOTSTRAP_ADMIN_EMAIL"] = "admin@local"
os.environ["BOOTSTRAP_ADMIN_PASSWORD"] = "AdminPass123"
for _key in (
    "MIJIA_USER_ID",
    "MIJIA_SSECURITY",
    "MIJIA_DEVICE_ID",
    "MIJIA_SERVICE_TOKEN",
    "MIIO_DEVICES_JSON",
):
    os.environ[_key] = ""

from fastapi.testclient import TestClient  # noqa: E402

from app.datasources.manager import DataSourceManager, set_manager  # noqa: E402
from app.main import app  # noqa: E402


def _auth_headers(client: TestClient) -> dict[str, str]:
    """登录 bootstrap 账户，返回 Bearer 头。"""
    response = client.post(
        "/api/auth/login",
        json={"email": "admin@local", "password": "AdminPass123"},
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['data']['accessToken']}"}


@pytest.fixture(scope="session")
def client() -> Iterator[TestClient]:
    """带 lifespan 且已认证的测试客户端。"""
    with TestClient(app) as test_client:
        headers = _auth_headers(test_client)
        test_client.headers.update(headers)
        yield test_client
        test_client.headers.clear()


@pytest.fixture()
def unauth_client() -> Iterator[TestClient]:
    """未认证客户端：用于验证 6001。"""
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def manager() -> DataSourceManager:
    """空凭证的自动模式管理器。"""
    instance = DataSourceManager()
    set_manager(instance)
    return instance


@pytest.fixture()
def second_user_headers(client: TestClient) -> dict[str, str]:
    """注册第二个账户并返回其 Bearer 头（跨账户隔离测试）。"""
    response = client.post(
        "/api/auth/register",
        json={"email": "second@local", "password": "SecondPass123", "displayName": "第二账户"},
    )
    assert response.status_code == 201, response.text
    return {"Authorization": f"Bearer {response.json()['data']['accessToken']}"}
