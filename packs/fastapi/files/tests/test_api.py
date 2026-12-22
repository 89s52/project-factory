"""服务入口测试。"""

from fastapi.testclient import TestClient

from {{ cookiecutter.project_slug }}.entrypoints.api import app


def test_health() -> None:
    """健康检查返回 ok。"""
    client = TestClient(app)
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_version() -> None:
    """版本接口返回当前版本。"""
    client = TestClient(app)
    response = client.get("/version")
    assert response.status_code == 200
    assert response.json()["version"] == "{{ cookiecutter.version }}"
