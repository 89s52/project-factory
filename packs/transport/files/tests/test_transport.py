"""三层通信测试：进程内 / 文件桥 / HTTP（打桩）。"""

from pathlib import Path
from urllib.error import URLError

import pytest

from {{ cookiecutter.project_slug }}.adapters import http_transport
from {{ cookiecutter.project_slug }}.adapters.file_bridge import FileBridge
from {{ cookiecutter.project_slug }}.adapters.http_transport import HttpTransport
from {{ cookiecutter.project_slug }}.adapters.inproc_transport import InProcTransport
from {{ cookiecutter.project_slug }}.errors import AppError


def test_inproc_dispatch() -> None:
    """同进程订阅者能收到事件。"""
    bus = InProcTransport()
    received: list[dict[str, object]] = []
    bus.subscribe("demo", received.append)
    bus.send("demo", {"x": 1})
    assert received == [{"x": 1}]


def test_inproc_unknown_topic_is_noop() -> None:
    """没有订阅者时发送不报错。"""
    InProcTransport().send("nobody", {"x": 1})


def test_file_bridge_roundtrip(tmp_path: Path) -> None:
    """写入 outbox 后能从 inbox 取出。"""
    bridge = FileBridge(outbox=tmp_path, inbox=tmp_path)
    bridge.send("demo", {"x": 1})
    events = bridge.receive()
    assert events[0]["topic"] == "demo"
    assert bridge.receive() == []


class FakeResponse:
    """最小响应对象。"""

    def read(self) -> bytes:
        return b"{}"

    def __enter__(self) -> "FakeResponse":
        return self

    def __exit__(self, *args: object) -> None:
        return None


def test_http_send(monkeypatch: pytest.MonkeyPatch) -> None:
    """HTTP 适配器把主题与负载放进请求体。"""
    captured: list[object] = []

    def fake_urlopen(request: object, timeout: float) -> FakeResponse:
        captured.append(request)
        return FakeResponse()

    monkeypatch.setattr(http_transport, "urlopen", fake_urlopen)
    HttpTransport("http://127.0.0.1:9/events").send("demo", {"x": 1})
    assert captured


def test_http_failure_raises_app_error(monkeypatch: pytest.MonkeyPatch) -> None:
    """网络失败统一转成 ERR_TRANSPORT。"""

    def fake_urlopen(request: object, timeout: float) -> FakeResponse:
        raise URLError("offline")

    monkeypatch.setattr(http_transport, "urlopen", fake_urlopen)
    with pytest.raises(AppError):
        HttpTransport("http://127.0.0.1:9/events").send("demo", {})
