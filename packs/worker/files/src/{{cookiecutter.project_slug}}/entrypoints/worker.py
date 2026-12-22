"""执行器入口：python -m {{ cookiecutter.project_slug }}.entrypoints.worker --once"""

from __future__ import annotations

import argparse
from pathlib import Path

from ..adapters.file_queue import FileQueue
from ..worker import Worker


def build_parser() -> argparse.ArgumentParser:
    """构建执行器参数。"""
    parser = argparse.ArgumentParser(prog="{{ cookiecutter.project_slug }}-worker")
    parser.add_argument("--root", default="./data/queue", help="队列目录")
    parser.add_argument("--worker-id", default="worker-1", help="节点标识")
    parser.add_argument("--lease-seconds", type=int, default=60, help="租约秒数")
    parser.add_argument("--poll-seconds", type=float, default=1.0, help="空队列轮询间隔")
    parser.add_argument("--once", action="store_true", help="只处理一条后退出")
    return parser


def main(argv: list[str] | None = None) -> int:
    """执行器主入口；handler 由使用方替换。"""
    args = build_parser().parse_args(argv)
    worker = Worker(
        queue=FileQueue(Path(args.root)),
        handler=lambda payload: None,
        worker_id=args.worker_id,
        lease_seconds=args.lease_seconds,
        poll_seconds=args.poll_seconds,
    )
    if args.once:
        worker.run_once()
    else:
        worker.run_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
