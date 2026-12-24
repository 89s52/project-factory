"""统一内核测试：Context（服务/事件/生命周期）+ PluginLoader（发现/装配/生命周期）。"""

from __future__ import annotations

import json
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest

from {{cookiecutter.project_slug}}.kernel import Context, Plugin, PluginLoader
from {{cookiecutter.project_slug}}.kernel.null_service import NullService

# ── Context: 服务注册表 ────────────────────────────────────────


def test_service_register_and_dispose() -> None:
    ctx = Context()
    disp = ctx.service("db", "postgres")
    assert ctx.inject("db") == "postgres"
    assert ctx.has("db")
    assert "db" in ctx.services()
    disp()
    assert ctx.inject("db") is None
    assert not ctx.has("db")


def test_inject_missing_returns_default() -> None:
    ctx = Context()
    assert ctx.inject("nope") is None
    assert ctx.inject("nope", "fallback") == "fallback"


def test_resolve_missing_raises_keyerror() -> None:
    ctx = Context()
    with pytest.raises(KeyError):
        ctx.resolve("nope")
    ctx.service("x", 1)
    assert ctx.resolve("x") == 1


def test_service_override_keeps_latest() -> None:
    ctx = Context()
    old = ctx.service("k", "v1")
    ctx.service("k", "v2")
    assert ctx.inject("k") == "v2"
    old()  # 旧撤销函数：impl 已不匹配，不应删掉新值
    assert ctx.inject("k") == "v2"


# ── Context: 事件（异常隔离 + disposer + 兼容）────────────────


def test_emit_str_autofills_fields() -> None:
    ctx = Context()
    got: list[dict] = []
    ctx.on("task_done", got.append)
    evt = ctx.emit("task_done", actor="a")
    assert evt["type"] == "task_done"
    assert evt["actor"] == "a"
    assert evt["id"] and evt["timestamp"] and evt["session_id"] and evt["success"] is True
    assert len(got) == 1


def test_emit_dict_merges_payload() -> None:
    ctx = Context()
    got: list[dict] = []
    ctx.on("review", got.append)
    ctx.emit({"type": "review", "actor": "b"}, extra=1)
    assert got[0]["actor"] == "b"
    assert got[0]["extra"] == 1


def test_event_exception_isolation() -> None:
    ctx = Context()
    calls: list[str] = []

    def bad(_e: dict) -> None:
        raise RuntimeError("boom")

    ctx.on("x", lambda _e: calls.append("first"))
    ctx.on("x", bad)
    ctx.on("x", lambda _e: calls.append("third"))
    ctx.emit("x")  # 单个 handler 抛错不应中断其余
    assert calls == ["first", "third"]


def test_on_returns_disposer() -> None:
    ctx = Context()
    got: list[dict] = []
    off = ctx.on("y", got.append)
    ctx.emit("y")
    assert len(got) == 1
    off()
    ctx.emit("y")
    assert len(got) == 1  # 取消订阅后不再收到


def test_of_type_and_events_append_only() -> None:
    ctx = Context()
    ctx.emit("a")
    ctx.emit("b")
    ctx.emit("a")
    assert len(ctx.events) == 3
    assert len(ctx.of_type("a")) == 2
    assert len(ctx.of_type("none")) == 0


# ── Context: mount / unmount 逆序撤销 ──────────────────────────


def test_mount_unmount_cleans_registrations() -> None:
    ctx = Context()

    def plugin(c: Context) -> None:
        c.service("p_svc", 1)
        c.on("p_evt", lambda _e: None)

    ctx.mount("p1", plugin)
    assert ctx.has("p_svc")
    assert "p1" in ctx.mounted()
    n = ctx.unmount("p1")
    assert n >= 1
    assert not ctx.has("p_svc")
    assert "p1" not in ctx.mounted()


def test_unmount_reversed_order() -> None:
    ctx = Context()
    order: list[str] = []
    ctx.mount(
        "p",
        lambda c: (
            c.effect(lambda: order.append("registered-last")),
            c.effect(lambda: order.append("registered-first")),
        ),
    )
    ctx.unmount("p")
    assert order == ["registered-first", "registered-last"]  # 逆序撤销


def test_reset_clears_all() -> None:
    ctx = Context()
    ctx.mount("p", lambda c: c.service("s", 1))
    ctx.emit("e")
    ctx.reset()
    assert ctx.services() == []
    assert ctx.events == []
    assert ctx.mounted() == []


# ── PluginLoader ───────────────────────────────────────────────


def _write_plugin(
    root: Path,
    pid: str,
    requires: list[str] | None = None,
    body: str = "ctx.service({pid!r}, {pid!r})\n",
) -> None:
    d = root / pid
    d.mkdir(exist_ok=True)
    (d / "__init__.py").write_text(
        "def apply(ctx):\n    " + body.format(pid=pid),
        encoding="utf-8",
    )
    req = ", ".join(f'"{r}"' for r in (requires or []))
    (d / "manifest.toml").write_text(
        f'id = "{pid}"\nname = "{pid}"\nversion = "1.0.0"\n'
        f'entry_point = "{pid}:apply"\nrequires = [{req}]\n',
        encoding="utf-8",
    )


@contextmanager
def _with_path(root: Path) -> Iterator[None]:
    sys.path.insert(0, str(root))
    try:
        yield
    finally:
        sys.path.pop(0)


def test_loader_discover_and_setup(tmp_path: Path) -> None:
    _write_plugin(tmp_path, "alpha")
    with _with_path(tmp_path):
        loader = PluginLoader()
        loader.discover(tmp_path)
        ctx = Context()
        connected = loader.setup(ctx)
        assert connected["alpha"] is True
        assert ctx.inject("alpha") == "alpha"
        assert "alpha" in loader.enabled()
        assert len(loader.all()) == 1


def test_loader_topological_dependency_order(tmp_path: Path) -> None:
    _write_plugin(tmp_path, "base")
    _write_plugin(tmp_path, "upper", requires=["base"])
    with _with_path(tmp_path):
        loader = PluginLoader()
        loader.discover(tmp_path)
        ctx = Context()
        connected = loader.setup(ctx)
        assert connected["base"] is True
        assert connected["upper"] is True


def test_loader_skips_when_dependency_missing(tmp_path: Path) -> None:
    _write_plugin(tmp_path, "lonely", requires=["nonexistent"])
    with _with_path(tmp_path):
        loader = PluginLoader()
        loader.discover(tmp_path)
        ctx = Context()
        connected = loader.setup(ctx)
        assert connected["lonely"] is False


def test_loader_disable_calls_cleanup(tmp_path: Path) -> None:
    d = tmp_path / "cplug"
    d.mkdir()
    (d / "__init__.py").write_text(
        "cleaned: list[str] = []\n"
        "def apply(ctx):\n"
        "    ctx.service('cplug', 1)\n"
        "    return lambda: cleaned.append('yes')\n",
        encoding="utf-8",
    )
    (d / "manifest.toml").write_text(
        'id = "cplug"\nname = "cplug"\nversion = "1.0.0"\n'
        'entry_point = "cplug:apply"\nrequires = []\n',
        encoding="utf-8",
    )
    with _with_path(tmp_path):
        import cplug

        loader = PluginLoader()
        loader.discover(tmp_path)
        ctx = Context()
        loader.setup(ctx)
        assert ctx.has("cplug")
        assert loader.disable("cplug") is True
        assert cplug.cleaned == ["yes"]
        assert "cplug" not in loader.enabled()


def test_loader_enable_after_disable(tmp_path: Path) -> None:
    _write_plugin(tmp_path, "renew")
    with _with_path(tmp_path):
        loader = PluginLoader()
        loader.discover(tmp_path)
        ctx = Context()
        loader.setup(ctx)
        loader.disable("renew")
        assert loader.enable("renew", ctx) is True
        assert "renew" in loader.enabled()


def test_loader_remove(tmp_path: Path) -> None:
    _write_plugin(tmp_path, "rmplug")
    with _with_path(tmp_path):
        loader = PluginLoader()
        loader.discover(tmp_path)
        assert loader.get("rmplug") is not None
        assert loader.remove("rmplug") is True
        assert loader.get("rmplug") is None
        assert loader.remove("rmplug") is False


# ── PluginLoader: 错误分支覆盖 ────────────────────────────────


def test_from_manifest_missing_field_raises(tmp_path: Path) -> None:
    bad = tmp_path / "bad.toml"
    bad.write_text('id = "x"\nname = "x"\n', encoding="utf-8")  # 缺 version / entry_point
    with pytest.raises(ValueError):
        Plugin.from_manifest(bad)


def test_discover_skips_invalid_manifest(tmp_path: Path) -> None:
    (tmp_path / "broken").mkdir()
    (tmp_path / "broken" / "manifest.toml").write_text("not = valid = [[[\n", encoding="utf-8")
    _write_plugin(tmp_path, "goodplug")
    with _with_path(tmp_path):
        loader = PluginLoader()
        discovered = loader.discover(tmp_path)
        assert [p.id for p in discovered] == ["goodplug"]  # broken 被跳过，不中断


def test_setup_skips_unimportable_entry(tmp_path: Path) -> None:
    d = tmp_path / "ghost"
    d.mkdir()
    (d / "manifest.toml").write_text(
        'id = "ghost"\nname = "ghost"\nversion = "1.0.0"\n'
        'entry_point = "nonexistent_module_xyz:apply"\nrequires = []\n',
        encoding="utf-8",
    )
    with _with_path(tmp_path):
        loader = PluginLoader()
        loader.discover(tmp_path)
        assert loader.setup(Context())["ghost"] is False


def test_setup_skips_entry_bad_format(tmp_path: Path) -> None:
    d = tmp_path / "bf"
    d.mkdir()
    (d / "manifest.toml").write_text(
        'id = "bf"\nname = "bf"\nversion = "1.0.0"\n'
        'entry_point = "no_colon_here"\nrequires = []\n',
        encoding="utf-8",
    )
    with _with_path(tmp_path):
        loader = PluginLoader()
        loader.discover(tmp_path)
        assert loader.setup(Context())["bf"] is False


def test_setup_skips_entry_not_callable(tmp_path: Path) -> None:
    d = tmp_path / "nc"
    d.mkdir()
    (d / "manifest.toml").write_text(
        'id = "nc"\nname = "nc"\nversion = "1.0.0"\n'
        'entry_point = "sys:version"\nrequires = []\n',  # sys.version 是字符串，不可调用
        encoding="utf-8",
    )
    with _with_path(tmp_path):
        loader = PluginLoader()
        loader.discover(tmp_path)
        assert loader.setup(Context())["nc"] is False


def test_setup_skips_when_apply_raises(tmp_path: Path) -> None:
    d = tmp_path / "boom"
    d.mkdir()
    (d / "__init__.py").write_text(
        "def apply(ctx):\n    raise RuntimeError('apply boom')\n", encoding="utf-8"
    )
    (d / "manifest.toml").write_text(
        'id = "boom"\nname = "boom"\nversion = "1.0.0"\n'
        'entry_point = "boom:apply"\nrequires = []\n',
        encoding="utf-8",
    )
    with _with_path(tmp_path):
        loader = PluginLoader()
        loader.discover(tmp_path)
        assert loader.setup(Context())["boom"] is False


def test_disable_before_setup_returns_false(tmp_path: Path) -> None:
    _write_plugin(tmp_path, "notsetup")
    with _with_path(tmp_path):
        loader = PluginLoader()
        loader.discover(tmp_path)
        assert loader.disable("notsetup") is False
        assert loader.disable("nonexistent") is False


def test_disable_cleanup_raises_still_succeeds(tmp_path: Path) -> None:
    d = tmp_path / "dirty"
    d.mkdir()
    (d / "__init__.py").write_text(
        "def _cleanup():\n    raise RuntimeError('cleanup boom')\n"
        "def apply(ctx):\n    return _cleanup\n",
        encoding="utf-8",
    )
    (d / "manifest.toml").write_text(
        'id = "dirty"\nname = "dirty"\nversion = "1.0.0"\n'
        'entry_point = "dirty:apply"\nrequires = []\n',
        encoding="utf-8",
    )
    with _with_path(tmp_path):
        loader = PluginLoader()
        loader.discover(tmp_path)
        loader.setup(Context())
        assert loader.disable("dirty") is True  # cleanup 抛错不中断 disable


def test_enable_wrong_state_returns_false(tmp_path: Path) -> None:
    _write_plugin(tmp_path, "notdisabled")
    with _with_path(tmp_path):
        loader = PluginLoader()
        loader.discover(tmp_path)
        ctx = Context()
        loader.setup(ctx)
        assert loader.enable("notdisabled", ctx) is False  # enabled 状态不能再 enable
        assert loader.enable("nonexistent", ctx) is False


def test_enable_apply_raises_returns_false(tmp_path: Path) -> None:
    d = tmp_path / "efail"
    d.mkdir()
    (d / "__init__.py").write_text(
        "def apply(ctx):\n    raise RuntimeError('enable boom')\n", encoding="utf-8"
    )
    (d / "manifest.toml").write_text(
        'id = "efail"\nname = "efail"\nversion = "1.0.0"\n'
        'entry_point = "efail:apply"\nrequires = []\n',
        encoding="utf-8",
    )
    with _with_path(tmp_path):
        loader = PluginLoader()
        loader.discover(tmp_path)
        ctx = Context()
        loader.setup(ctx)
        loader.disable("efail")
        assert loader.enable("efail", ctx) is False


# ── Context: 边界覆盖（bus property / mount 无 setup / unmount disposer 抛错）──


def test_bus_property_accessible() -> None:
    ctx = Context()
    assert ctx.bus is not None


def test_mount_without_setup_records_empty() -> None:
    ctx = Context()
    ctx.mount("empty")  # 不传 setup
    assert "empty" in ctx.mounted()
    assert ctx.unmount("empty") == 0


def test_unmount_disposer_raises_continues_cleanup() -> None:
    ctx = Context()
    done: list[str] = []

    def bad() -> None:
        raise RuntimeError("dispose boom")

    ctx.mount(
        "p",
        lambda c: (
            c.effect(bad),
            c.effect(lambda: done.append("ok")),
        ),
    )
    assert ctx.unmount("p") == 1  # 抛错的不计入成功撤销数，其余正常执行
    assert done == ["ok"]


# ── PluginLoader: 剩余分支覆盖（环 / 重试抛错 / remove 带 cleanup）──


def test_loader_cycle_appended_to_tail(tmp_path: Path) -> None:
    _write_plugin(tmp_path, "cyc_a", requires=["cyc_b"])
    _write_plugin(tmp_path, "cyc_b", requires=["cyc_a"])
    with _with_path(tmp_path):
        loader = PluginLoader()
        loader.discover(tmp_path)
        connected = loader.setup(Context())
        assert connected["cyc_a"] is False  # 环上插件都因缺对方而装配失败
        assert connected["cyc_b"] is False


def test_loader_enable_retry_apply_raises(tmp_path: Path) -> None:
    d = tmp_path / "flaky"
    d.mkdir()
    (d / "__init__.py").write_text(
        "calls: list[int] = []\n"
        "def apply(ctx):\n"
        "    if calls:\n"
        "        raise RuntimeError('retry boom')\n"
        "    calls.append(1)\n"
        "    ctx.service('flaky', 1)\n",
        encoding="utf-8",
    )
    (d / "manifest.toml").write_text(
        'id = "flaky"\nname = "flaky"\nversion = "1.0.0"\n'
        'entry_point = "flaky:apply"\nrequires = []\n',
        encoding="utf-8",
    )
    with _with_path(tmp_path):
        loader = PluginLoader()
        loader.discover(tmp_path)
        ctx = Context()
        assert loader.setup(ctx)["flaky"] is True
        loader.disable("flaky")
        assert loader.enable("flaky", ctx) is False  # 第二次 apply 抛错


def test_loader_remove_enabled_cleanup_raises(tmp_path: Path) -> None:
    d = tmp_path / "rmdirty"
    d.mkdir()
    (d / "__init__.py").write_text(
        "def _cleanup():\n    raise RuntimeError('rm cleanup boom')\n"
        "def apply(ctx):\n    ctx.service('rmdirty', 1)\n    return _cleanup\n",
        encoding="utf-8",
    )
    (d / "manifest.toml").write_text(
        'id = "rmdirty"\nname = "rmdirty"\nversion = "1.0.0"\n'
        'entry_point = "rmdirty:apply"\nrequires = []\n',
        encoding="utf-8",
    )
    with _with_path(tmp_path):
        loader = PluginLoader()
        loader.discover(tmp_path)
        loader.setup(Context())
        assert loader.remove("rmdirty") is True  # cleanup 抛错不中断 remove
        assert loader.get("rmdirty") is None


# ── Context: require / NullService ──────────────────────────────


def test_require_missing_raises_runtime_error() -> None:
    ctx = Context()
    with pytest.raises(RuntimeError, match="服务未注册"):
        ctx.require("nope")
    ctx.service("x", 1)
    assert ctx.require("x") == 1


def test_null_service_call_raises_clear_error() -> None:
    ns = NullService()
    with pytest.raises(RuntimeError, match="能力未安装"):
        ns.process(1, 2, key="v")
    # 作为 inject 的 default：缺服务启动不报错，调用时报清晰错
    ctx = Context()
    svc = ctx.inject("missing", NullService())
    with pytest.raises(RuntimeError, match="能力未安装"):
        svc.do()


# ── PluginLoader: 禁用持久化 ────────────────────────────────────


def test_disable_persists_and_reloads_on_new_loader(tmp_path: Path) -> None:
    _write_plugin(tmp_path, "dp_a")
    _write_plugin(tmp_path, "dp_b")
    _write_plugin(tmp_path, "dp_c")
    state_dir = tmp_path / "state"
    disabled_file = state_dir / "disabled_plugins.json"
    with _with_path(tmp_path):
        loader = PluginLoader(state_dir=state_dir)
        loader.discover(tmp_path)
        loader.setup(Context())
        assert loader.disable("dp_a") is True
        assert loader.disable("dp_b") is True
        # 落盘
        assert disabled_file.is_file()
        data = json.loads(disabled_file.read_text(encoding="utf-8"))
        assert "dp_a" in data and "dp_b" in data
        # 新 loader 重读：setup 前应用禁用，dp_a/dp_b 不装配，dp_c 正常
        loader2 = PluginLoader(state_dir=state_dir)
        loader2.discover(tmp_path)
        connected = loader2.setup(Context())
        assert connected["dp_a"] is False
        assert connected["dp_b"] is False
        assert connected["dp_c"] is True
        assert "dp_a" not in loader2.enabled()
        # enable dp_a → 清单重写（仍含 dp_b）
        assert loader2.enable("dp_a", Context()) is True
        data = json.loads(disabled_file.read_text(encoding="utf-8"))
        assert "dp_a" not in data and "dp_b" in data
        # enable 最后一个 → 清单清空，文件被删
        assert loader2.enable("dp_b", Context()) is True
        assert not disabled_file.exists()


def test_disable_without_state_dir_is_memory_only(tmp_path: Path) -> None:
    _write_plugin(tmp_path, "mem")
    with _with_path(tmp_path):
        loader = PluginLoader()  # state_dir=None：不落盘
        loader.discover(tmp_path)
        loader.setup(Context())
        assert loader.disable("mem") is True
        assert not (tmp_path / "disabled_plugins.json").exists()


# ── PluginLoader: 内核服务重放 ──────────────────────────────────


def test_register_core_service_replays_on_ctx_rebuild(tmp_path: Path) -> None:
    _write_plugin(tmp_path, "rp")
    with _with_path(tmp_path):
        loader = PluginLoader()
        loader.discover(tmp_path)
        calls: list[str] = []

        def registrar(c: Context) -> None:
            calls.append("registered")
            c.service("core_svc", "present")

        loader.register_core_service(registrar)
        # 第一次 setup（ctx 由外部传入）：重放注册
        ctx1 = Context()
        loader.setup(ctx1)
        assert ctx1.inject("core_svc") == "present"
        # 第二次 setup（模拟 ctx 重建 / reload）：再次重放，服务不丢
        ctx2 = Context()
        loader.setup(ctx2)
        assert ctx2.inject("core_svc") == "present"
        assert calls == ["registered", "registered"]


# ── PluginLoader: 保护插件白名单 ────────────────────────────────


def test_protected_plugin_cannot_be_disabled(tmp_path: Path) -> None:
    d = tmp_path / "prot"
    d.mkdir()
    (d / "__init__.py").write_text(
        "def apply(ctx):\n    ctx.service('prot', 1)\n", encoding="utf-8"
    )
    (d / "manifest.toml").write_text(
        'id = "prot"\nname = "prot"\nversion = "1.0.0"\n'
        'entry_point = "prot:apply"\nrequires = []\nprotected = true\n',
        encoding="utf-8",
    )
    with _with_path(tmp_path):
        loader = PluginLoader()
        loader.discover(tmp_path)
        loader.setup(Context())
        assert loader.get("prot").protected is True
        assert loader.disable("prot") is False  # 保护插件被拒
        assert "prot" in loader.enabled()  # 仍启用
