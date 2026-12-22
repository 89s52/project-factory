"""第二层：本机文件桥（跨进程，原子写）。"""

from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import cast


def _read_json(path: Path) -> dict[str, object]:
    return cast(dict[str, object], json.loads(path.read_text(encoding="utf-8")))


class FileBridge:
    """发送方写 outbox，接收方从 inbox 取出并删除。"""

    def __init__(self, outbox: Path, inbox: Path) -> None:
        self._outbox = outbox
        self._inbox = inbox
        outbox.mkdir(parents=True, exist_ok=True)
        inbox.mkdir(parents=True, exist_ok=True)

    def send(self, topic: str, payload: dict[str, object]) -> None:
        event = {"seq": uuid.uuid4().hex, "topic": topic, "payload": payload}
        target = self._outbox / f"{event['seq']}.json"
        temp = target.with_name(target.name + ".tmp")
        temp.write_text(json.dumps(event, ensure_ascii=False), encoding="utf-8")
        temp.replace(target)

    def receive(self) -> list[dict[str, object]]:
        """按文件名顺序取出所有事件，取完即删。"""
        events: list[dict[str, object]] = []
        for path in sorted(self._inbox.glob("*.json")):
            events.append(_read_json(path))
            path.unlink(missing_ok=True)
        return events
