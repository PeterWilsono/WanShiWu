"""桌面版后端入口：固定数据目录、自动迁移并静默提供页面与 API。"""

import importlib
import os
import secrets
import sqlite3
import sys
import threading
import time
from pathlib import Path

import uvicorn

# 与 alembic/versions 的最新 revision 保持一致（tests/test_desktop_backend.py 校验）。
EXPECTED_SCHEMA_REVISION = "c83e62a1f905"


def _resource_root() -> Path:
    if hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)
    return Path(__file__).resolve().parents[1]


def _data_directory() -> Path:
    configured = os.environ.get("WANSHIWU_DATA_DIR")
    if configured:
        return Path(configured).resolve()
    if os.name == "nt":
        local = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
        return local / "WanShiWu" / "data"
    return Path.home() / ".wanshiwu"


def _prepare_environment(root: Path, frozen: bool) -> None:
    data_dir = _data_directory()
    data_dir.mkdir(parents=True, exist_ok=True)
    secret_file = data_dir / "jwt-secret.txt"
    if not secret_file.exists():
        secret_file.write_text(secrets.token_urlsafe(48), encoding="utf-8")

    frontend = root / ("frontend" if frozen else "frontend/dist")
    os.environ.update(
        {
            "APP_ENV": "prod",
            "DATABASE_URL": f"sqlite:///{(data_dir / 'wanshiwu.db').as_posix()}",
            "FRONTEND_DIST": str(frontend),
            "JWT_SECRET": secret_file.read_text(encoding="utf-8").strip(),
        }
    )


def _database_is_current(data_dir: Path) -> bool:
    database = data_dir / "wanshiwu.db"
    if not database.exists():
        return False
    try:
        connection = sqlite3.connect(f"file:{database.as_posix()}?mode=ro", uri=True)
        try:
            row = connection.execute("SELECT version_num FROM alembic_version").fetchone()
        finally:
            connection.close()
    except sqlite3.Error:
        return False
    return bool(row) and row[0] == EXPECTED_SCHEMA_REVISION


def _migrate(root: Path, frozen: bool) -> None:
    started = time.perf_counter()
    if _database_is_current(_data_directory()):
        if os.environ.get("WANSHIWU_TIMING"):
            elapsed = round((time.perf_counter() - started) * 1000)
            print(f"WANSHIWU_MIGRATION skip {elapsed}ms", flush=True)
        return
    # 仅在首次建库或升级版本时导入 alembic，正常启动省去约 1 秒的迁移框架开销。
    from alembic import command
    from alembic.config import Config

    backend = root if frozen else root / "backend"
    config = Config(str(backend / "alembic.ini"))
    config.set_main_option("script_location", str(backend / "alembic"))
    command.upgrade(config, "head")
    if os.environ.get("WANSHIWU_TIMING"):
        elapsed = round((time.perf_counter() - started) * 1000)
        print(f"WANSHIWU_MIGRATION run {elapsed}ms", flush=True)


def _warm_optional_imports() -> None:
    """服务监听后在后台预热 AI 与网页抓取库，避免首次使用时再花数秒导入。"""
    for module in ("openai", "trafilatura"):
        try:
            importlib.import_module(module)
        except Exception:
            pass


def main() -> None:
    frozen = hasattr(sys, "_MEIPASS")
    root = _resource_root()
    _prepare_environment(root, frozen)
    started = time.perf_counter()
    # 显式导入让 PyInstaller 收集全部业务模块，同时保证环境变量先于应用配置加载。
    from app.main import app

    if os.environ.get("WANSHIWU_TIMING"):
        print(f"WANSHIWU_IMPORT {round((time.perf_counter() - started) * 1000)}ms", flush=True)
    _migrate(root, frozen)
    # 后台预热放在服务就绪之后，不阻塞窗口与页面加载。
    timer = threading.Timer(1.5, _warm_optional_imports)
    timer.daemon = True
    timer.start()
    uvicorn.run(
        app,
        host="127.0.0.1",
        port=int(os.environ.get("WANSHIWU_PORT", "8765")),
        log_level=os.environ.get("LOG_LEVEL", "info").lower(),
        access_log=False,
    )


if __name__ == "__main__":
    main()
