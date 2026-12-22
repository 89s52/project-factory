"""事件总线 EventBus 测试。"""

from __future__ import annotations

from {{cookiecutter.project_slug}}.events import EventBus


def test_publish_autofills_required_fields() -> None:
    bus = EventBus(session_id="s1")
    event = bus.publish({"type": "task_done", "actor": "a"})
    assert event["id"]
    assert event["timestamp"]
    assert event["session_id"] == "s1"
    assert event["success"] is True
    assert bus.events == [event]


def test_subscribe_only_receives_matching_type() -> None:
    bus = EventBus()
    received: list[dict] = []
    bus.subscribe("review", received.append)
    bus.publish({"type": "review", "actor": "a"})
    bus.publish({"type": "task_done", "actor": "a"})
    assert len(received) == 1
    assert received[0]["type"] == "review"


def test_multiple_subscribers_all_called() -> None:
    bus = EventBus()
    a: list[int] = []
    b: list[int] = []
    bus.subscribe("x", lambda e: a.append(1))
    bus.subscribe("x", lambda e: b.append(1))
    bus.publish({"type": "x", "actor": "a"})
    assert a == [1] and b == [1]


def test_of_type_filters() -> None:
    bus = EventBus()
    bus.publish({"type": "review", "actor": "a"})
    bus.publish({"type": "task_fail", "actor": "a"})
    bus.publish({"type": "review", "actor": "b"})
    assert len(bus.of_type("review")) == 2
    assert len(bus.of_type("nope")) == 0
