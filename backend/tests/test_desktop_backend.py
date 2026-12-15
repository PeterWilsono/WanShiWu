"""桌面后端入口的快速迁移判断与版本一致性。"""

import importlib.util
import sqlite3
from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory

BACKEND_DIR = Path(__file__).parents[1]
DESKTOP_ENTRY = BACKEND_DIR.parent / "desktop" / "backend_entry.py"


def load_desktop_entry():
    spec = importlib.util.spec_from_file_location("desktop_backend_entry", DESKTOP_ENTRY)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_expected_revision_matches_latest_alembic_head() -> None:
    entry = load_desktop_entry()
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    assert ScriptDirectory.from_config(config).get_current_head() == entry.EXPECTED_SCHEMA_REVISION


def test_database_is_current_only_when_revision_matches(tmp_path: Path) -> None:
    entry = load_desktop_entry()
    assert entry._database_is_current(tmp_path) is False

    database = tmp_path / "wanshiwu.db"
    connection = sqlite3.connect(database)
    connection.execute("CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL)")
    connection.execute("INSERT INTO alembic_version VALUES (?)", (entry.EXPECTED_SCHEMA_REVISION,))
    connection.commit()
    connection.close()
    assert entry._database_is_current(tmp_path) is True

    connection = sqlite3.connect(database)
    connection.execute("UPDATE alembic_version SET version_num = 'old-revision'")
    connection.commit()
    connection.close()
    assert entry._database_is_current(tmp_path) is False
