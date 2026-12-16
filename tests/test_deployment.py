from pathlib import Path
import os
import sqlite3
import subprocess
import sys
from unittest.mock import patch

from django.core.management import call_command
from django.db import OperationalError
import pytest

from deploy.backup import backup
from apps.items.models import Item


def test_liveness_does_not_need_authentication(client):
    response = client.get("/health/live/")
    assert response.status_code == 200 and response.json() == {"status": "ok"}
    assert "no-store" in response["Cache-Control"]
    assert client.post("/health/live/").status_code == 405


@pytest.mark.django_db
def test_readiness_and_database_outage(client):
    assert client.get("/health/ready/").status_code == 200
    with patch(
        "config.health.connection.cursor",
        side_effect=OperationalError("private database path"),
    ):
        response = client.get("/health/ready/")
    assert response.status_code == 503
    assert "private" not in response.content.decode()


@pytest.mark.django_db
def test_bootstrap_does_not_replace_data(inventory_db):
    Item.objects.filter(pk=1).update(quantity=4)
    call_command("bootstrap_inventory")
    assert Item.objects.get(pk=1).quantity == 4
    assert Item.objects.count() == 8


def test_backup_is_consistent_and_independent(tmp_path):
    source = tmp_path / "source.sqlite3"
    with sqlite3.connect(source) as conn:
        conn.execute("CREATE TABLE demo(value INTEGER)")
        conn.execute("INSERT INTO demo VALUES (5)")
    target = backup(source, tmp_path / "backup")
    with sqlite3.connect(source) as conn:
        conn.execute("DELETE FROM demo")
    with sqlite3.connect(target) as conn:
        assert conn.execute("SELECT value FROM demo").fetchone()[0] == 5
    assert target.stat().st_mode & 0o777 == 0o600


@pytest.mark.parametrize("bad", ["secret", "hosts"])
def test_production_rejects_missing_security_settings(tmp_path, bad):
    env = {
        **os.environ,
        "DJANGO_SETTINGS_MODULE": "config.settings_production",
        "DJANGO_SECRET_KEY": "x" * 64,
        "DJANGO_ALLOWED_HOSTS": "localhost",
        "DJANGO_DB_PATH": str(tmp_path / "db.sqlite3"),
    }
    env.pop("DJANGO_DEBUG_TOOLBAR", None)
    env["DJANGO_SECRET_KEY" if bad == "secret" else "DJANGO_ALLOWED_HOSTS"] = (
        ""
    )
    result = subprocess.run(
        [sys.executable, "manage.py", "check"],
        env=env,
        cwd=Path(__file__).resolve().parents[1],
        capture_output=True,
        text=True,
    )
    assert result.returncode != 0
    assert "ImproperlyConfigured" in result.stderr
