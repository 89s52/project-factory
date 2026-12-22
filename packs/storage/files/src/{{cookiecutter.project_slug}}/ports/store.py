"""存储抽象接口。"""

from __future__ import annotations

from typing import Protocol


class Store(Protocol):
    """键值存储契约：key 为扁平字符串，不含路径分隔符。"""

    def put(self, key: str, data: bytes) -> None:
        """写入对象，同名覆盖。"""
        ...

    def get(self, key: str) -> bytes:
        """读取对象，不存在时抛 NotFoundError。"""
        ...

    def exists(self, key: str) -> bool:
        """判断对象是否存在。"""
        ...

    def delete(self, key: str) -> None:
        """删除对象，不存在时抛 NotFoundError。"""
        ...

    def list(self, prefix: str = "") -> list[str]:
        """按前缀列出 key。"""
        ...
