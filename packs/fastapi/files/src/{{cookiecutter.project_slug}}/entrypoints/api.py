"""FastAPI 服务入口：uvicorn {{ cookiecutter.project_slug }}.entrypoints.api:app"""

from __future__ import annotations

from fastapi import FastAPI

from .. import __version__

app = FastAPI(title="{{ cookiecutter.project_name }}", version=__version__)


@app.get("/health")
def health() -> dict[str, str]:
    """健康检查。"""
    return {"status": "ok"}


@app.get("/version")
def version() -> dict[str, str]:
    """返回服务版本。"""
    return {"version": __version__}
