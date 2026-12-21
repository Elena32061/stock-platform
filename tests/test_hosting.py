import os
import subprocess
import sys
from pathlib import Path

from app.config import normalize_database_url


ROOT = Path(__file__).resolve().parent.parent


def test_normalize_postgres_url_for_asyncpg():
    url = normalize_database_url(
        "postgres://user:pass@db.example:5432/stocks?sslmode=require&channel_binding=require"
    )
    assert url.startswith("postgresql+asyncpg://")
    assert "ssl=require" in url
    assert "sslmode" not in url
    assert "channel_binding" not in url


def _run_root_check(extra_env: dict[str, str], cwd: Path) -> subprocess.CompletedProcess:
    env = os.environ.copy()
    env.update(extra_env)
    env["PYTHONPATH"] = str(cwd)
    script = """
from fastapi.testclient import TestClient
from main import app
with TestClient(app) as client:
    response = client.get("/")
    print(response.status_code)
    assert response.status_code == 200
"""
    return subprocess.run(
        [sys.executable, "-c", script],
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


def test_root_page_starts_when_published_without_database_url(tmp_path: Path):
    result = _run_root_check(
        {
            "CURSOR_APP_ID": "app_test",
            "DATABASE_URL": "",
            "LARK_WEBHOOK_URL": "",
            "LARK_WEBHOOK_SECRET": "",
        },
        ROOT,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "200" in result.stdout
