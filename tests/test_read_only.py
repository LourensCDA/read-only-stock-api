"""The service cannot change the database, by any route or through its own connection."""

from __future__ import annotations

import hashlib
import sqlite3
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from stock_api import db
from stock_api.app import create_app


def file_digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.mark.parametrize(
    "sql",
    [
        "UPDATE item SET quantity = 999 WHERE code = 'STK-0001'",
        "INSERT INTO item VALUES ('STK-0099', 'x', 'timber', 'each', 1, 1, 1, '')",
        "DELETE FROM item",
        "CREATE TABLE extra (id INTEGER)",
        "DROP TABLE item",
    ],
)
def test_write_through_the_services_own_connection_fails(app, db_path, sql):
    before = file_digest(db_path)
    conn = app.state.open_connection()
    try:
        with pytest.raises(sqlite3.OperationalError, match="readonly|read-only|query_only"):
            conn.execute(sql)
        # Turning off query_only still leaves the file opened read-only.
        conn.execute("PRAGMA query_only = OFF")
        with pytest.raises(sqlite3.OperationalError, match="readonly|read-only"):
            conn.execute(sql)
    finally:
        conn.close()
    assert file_digest(db_path) == before


@pytest.mark.parametrize("method", ["POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"])
@pytest.mark.parametrize("path", ["/items", "/items/STK-0001", "/low-stock", "/health", "/openapi.json"])
def test_other_methods_are_refused(client, db_path, method, path):
    before = file_digest(db_path)
    response = client.request(method, path, json={"quantity": 999})
    assert response.status_code == 405
    assert response.headers["allow"] == "GET"
    if method != "HEAD":
        assert response.json() == {"detail": "Method Not Allowed"}
    assert file_digest(db_path) == before


def test_requests_leave_the_database_file_unchanged(client, db_path):
    before = file_digest(db_path)
    names_before = sorted(p.name for p in db_path.parent.iterdir())
    for url in ("/health", "/items?limit=50", "/items/STK-0001", "/low-stock", "/items/STK-9999"):
        client.get(url)
    assert file_digest(db_path) == before
    # No journal or other side files were left behind.
    assert sorted(p.name for p in db_path.parent.iterdir()) == names_before


def test_missing_database_is_refused_and_not_created(tmp_path):
    missing = tmp_path / "missing.db"
    with pytest.raises(db.DatabaseNotReady, match="Database not found"):
        create_app(missing)
    assert list(tmp_path.iterdir()) == []


def test_read_only_connection_never_creates_a_file(tmp_path):
    with pytest.raises(sqlite3.OperationalError):
        db.connect_read_only(tmp_path / "nothing.db")
    assert list(tmp_path.iterdir()) == []


def test_file_that_is_not_a_stock_database_is_refused(tmp_path):
    other = tmp_path / "other.db"
    conn = sqlite3.connect(other)
    conn.execute("CREATE TABLE unrelated (id INTEGER)")
    conn.close()
    before = file_digest(other)
    with pytest.raises(db.DatabaseNotReady, match="not a stock database"):
        create_app(other)
    assert file_digest(other) == before


def test_database_removed_after_start_gives_503_and_is_not_recreated(db_path):
    app = create_app(db_path)
    with TestClient(app) as client:
        db_path.unlink()
        response = client.get("/items")
    assert response.status_code == 503
    assert response.json() == {"detail": "Database unavailable"}
    assert not db_path.exists()
