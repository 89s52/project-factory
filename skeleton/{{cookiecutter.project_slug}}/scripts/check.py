"""本地全量门禁：ruff、格式、mypy、pytest。任一失败立即返回非 0。"""

from __future__ import annotations

import subprocess
import sys

COMMANDS: list[list[str]] = [
    [sys.executable, "-m", "ruff", "check", "."],
    [sys.executable, "-m", "ruff", "format", "--check", "."],
    [sys.executable, "-m", "mypy", "src"],
    [sys.executable, "-m", "pytest", "-q"],
]


def main() -> int:
    for command in COMMANDS:
        print(f"$ {' '.join(command)}")
        result = subprocess.run(command, check=False)
        if result.returncode != 0:
            print(f"门禁失败：{' '.join(command)}")
            return result.returncode
    print("全部检查通过")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
