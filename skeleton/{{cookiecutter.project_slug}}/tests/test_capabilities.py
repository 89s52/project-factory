"""能力注册表校验模块测试：load_registry / validate_manifest。"""

from __future__ import annotations

from pathlib import Path

from {{cookiecutter.project_slug}}.kernel.capabilities import load_registry, validate_manifest


def _write_registry(path: Path, content: str) -> Path:
    path.write_text(content, encoding="utf-8")
    return path


# ── load_registry：汇总所有分组 ──────────────────────────────────


def test_load_registry_aggregates_all_groups(tmp_path: Path) -> None:
    toml = tmp_path / "capabilities.toml"
    _write_registry(
        toml,
        'runtime = ["tasks", "queue"]\n' 'data = ["store", "audit"]\n' 'observability = ["log"]\n',
    )
    reg = load_registry(toml)
    assert reg == {"tasks", "queue", "store", "audit", "log"}


def test_load_registry_matches_factory_contract_shape(tmp_path: Path) -> None:
    """与 contracts/capabilities.toml 同构的内容应正确解析出所有分组名。"""
    toml = tmp_path / "capabilities.toml"
    _write_registry(
        toml,
        'runtime = ["tasks", "queue", "worker", "bus", "http"]\n'
        'data = ["store", "outbox", "audit"]\n'
        'auth = ["auth", "guard"]\n'
        'observability = ["log", "metrics", "trace"]\n',
    )
    reg = load_registry(toml)
    assert reg == {
        "tasks",
        "queue",
        "worker",
        "bus",
        "http",
        "store",
        "outbox",
        "audit",
        "auth",
        "guard",
        "log",
        "metrics",
        "trace",
    }


def test_load_registry_ignores_non_list_values(tmp_path: Path) -> None:
    toml = tmp_path / "capabilities.toml"
    _write_registry(
        toml,
        'runtime = ["tasks"]\n' 'meta = "should be ignored"\n' "nested = {x = 1}\n",
    )
    assert load_registry(toml) == {"tasks"}


# ── validate_manifest：合法通过 / 非法拒绝 ────────────────────────


def test_validate_manifest_accepts_registered_names(tmp_path: Path) -> None:
    toml = tmp_path / "capabilities.toml"
    _write_registry(toml, 'runtime = ["tasks", "bus"]\nobservability = ["log"]\n')
    reg = load_registry(toml)
    manifest = {"provides": ["tasks"], "requires": ["log", "bus"]}
    assert validate_manifest(manifest, reg) == []


def test_validate_manifest_rejects_unregistered_in_provides(tmp_path: Path) -> None:
    toml = tmp_path / "capabilities.toml"
    _write_registry(toml, 'runtime = ["tasks"]\n')
    reg = load_registry(toml)
    manifest = {"provides": ["tasks", "bogus_cap"], "requires": []}
    errors = validate_manifest(manifest, reg)
    assert errors == ["manifest 声明了未登记的能力名: bogus_cap"]


def test_validate_manifest_ignores_requires_plugin_ids(tmp_path: Path) -> None:
    """requires 存的是插件 id（拓扑排序用），不是能力名，不应校验。"""
    toml = tmp_path / "capabilities.toml"
    _write_registry(toml, 'runtime = ["tasks"]\n')
    reg = load_registry(toml)
    # requires 里的名字不在能力总账里也不该报错（它们是插件 id）
    manifest = {"provides": [], "requires": ["learning", "some_plugin_id"]}
    assert validate_manifest(manifest, reg) == []


def test_validate_manifest_skips_non_list_fields(tmp_path: Path) -> None:
    toml = tmp_path / "capabilities.toml"
    _write_registry(toml, 'runtime = ["tasks"]\n')
    reg = load_registry(toml)
    # provides 不是 list → 跳过，不报错
    manifest = {"provides": "tasks", "requires": None}
    assert validate_manifest(manifest, reg) == []


# ── 向后兼容：toml 不存在 → 放行 ──────────────────────────────────


def test_load_registry_missing_file_returns_empty(tmp_path: Path) -> None:
    missing = tmp_path / "no_such_capabilities.toml"
    assert load_registry(missing) == set()


def test_validate_manifest_passes_when_registry_empty(tmp_path: Path) -> None:
    missing = tmp_path / "no_such_capabilities.toml"
    reg = load_registry(missing)  # 空 set
    manifest = {"provides": ["anything_goes"], "requires": ["whatever"]}
    assert validate_manifest(manifest, reg) == []
