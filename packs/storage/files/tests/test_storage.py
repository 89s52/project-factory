"""存储适配器一致性测试：同一套用例跑两个实现。"""

from pathlib import Path

import pytest

from {{ cookiecutter.project_slug }}.adapters.local_file import LocalFileStore
from {{ cookiecutter.project_slug }}.adapters.sqlite_store import SqliteStore
from {{ cookiecutter.project_slug }}.errors import NotFoundError, ValidationError
from {{ cookiecutter.project_slug }}.ports.store import Store


@pytest.fixture(params=["local_file", "sqlite"])
def store(request: pytest.FixtureRequest, tmp_path: Path) -> Store:
    """按参数返回两种存储实现。"""
    if request.param == "local_file":
        return LocalFileStore(tmp_path / "files")
    return SqliteStore(tmp_path / "store.db")


def test_roundtrip(store: Store) -> None:
    """写入后可读、可判断存在、可列出。"""
    store.put("a.txt", b"hello")
    assert store.get("a.txt") == b"hello"
    assert store.exists("a.txt")
    assert store.list() == ["a.txt"]


def test_list_by_prefix(store: Store) -> None:
    """只返回匹配前缀的 key。"""
    store.put("run-1.json", b"x")
    store.put("run-2.json", b"y")
    store.put("other.txt", b"z")
    assert store.list("run-") == ["run-1.json", "run-2.json"]


def test_delete(store: Store) -> None:
    """删除后不再存在。"""
    store.put("a.txt", b"hello")
    store.delete("a.txt")
    assert not store.exists("a.txt")


def test_get_missing_raises(store: Store) -> None:
    """读取不存在的 key 抛 NotFoundError。"""
    with pytest.raises(NotFoundError):
        store.get("missing")


def test_delete_missing_raises(store: Store) -> None:
    """删除不存在的 key 抛 NotFoundError。"""
    with pytest.raises(NotFoundError):
        store.delete("missing")


def test_local_file_rejects_path_key(tmp_path: Path) -> None:
    """本地文件实现拒绝带路径分隔符的 key。"""
    with pytest.raises(ValidationError):
        LocalFileStore(tmp_path / "files").put("a/b", b"x")
