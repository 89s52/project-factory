"""本地文件存储适配器：原子写，扁平 key。"""

from __future__ import annotations

from pathlib import Path

from ..errors import NotFoundError, ValidationError


class LocalFileStore:
    """把每个 key 存成 root 下的一个文件。"""

    def __init__(self, root: Path) -> None:
        self._root = root

    def _path(self, key: str) -> Path:
        if not key or key.startswith(".") or "/" in key or "\\" in key:
            raise ValidationError(f"非法 key: {key!r}")
        return self._root / key

    def put(self, key: str, data: bytes) -> None:
        """先写临时文件再替换，避免读到半截内容。"""
        target = self._path(key)
        self._root.mkdir(parents=True, exist_ok=True)
        temp = target.with_name(target.name + ".tmp")
        temp.write_bytes(data)
        temp.replace(target)

    def get(self, key: str) -> bytes:
        target = self._path(key)
        if not target.is_file():
            raise NotFoundError("blob", key)
        return target.read_bytes()

    def exists(self, key: str) -> bool:
        return self._path(key).is_file()

    def delete(self, key: str) -> None:
        target = self._path(key)
        if not target.is_file():
            raise NotFoundError("blob", key)
        target.unlink()

    def list(self, prefix: str = "") -> list[str]:
        if not self._root.is_dir():
            return []
        return sorted(
            path.name
            for path in self._root.iterdir()
            if path.is_file() and path.name.startswith(prefix)
        )
