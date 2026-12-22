"""第三层：HTTP 事件投递（跨机）。"""

from __future__ import annotations

import json
from urllib.request import Request, urlopen

from ..errors import AppError


class HttpTransport:
    """把事件 POST 到远端；失败统一抛 ERR_TRANSPORT。"""

    def __init__(self, url: str, timeout: float = 5.0) -> None:
        self._url = url
        self._timeout = timeout

    def send(self, topic: str, payload: dict[str, object]) -> None:
        body = json.dumps({"topic": topic, "payload": payload}, ensure_ascii=False).encode("utf-8")
        request = Request(
            self._url,
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urlopen(request, timeout=self._timeout) as response:
                response.read()
        except OSError as exc:
            raise AppError(f"发送失败: {exc}", code="ERR_TRANSPORT") from exc
