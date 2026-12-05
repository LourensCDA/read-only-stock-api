"""The seed and serve commands, including the controlled failures."""

from __future__ import annotations

import hashlib
import sqlite3

import pytest

from stock_api import cli, db


def test_seed_creates_the_sample_database(tmp_path, expected, capsys):
    path = tmp_path / "data" / "stock.db"
    assert cli.main(["seed", "--db", str(path)]) == 0
    assert db.check_database(path) == expected["items"]
    assert "Created" in capsys.readouterr().out


def test_seed_refuses_to_overwrite_without_reset(db_path, capsys):
    before = hashlib.sha256(db_path.read_bytes()).hexdigest()
    assert cli.main(["seed", "--db", str(db_path)]) == 1
    assert "already exists" in capsys.readouterr().err
    assert hashlib.sha256(db_path.read_bytes()).hexdigest() == before


def test_seed_reset_restores_the_sample_data(db_path):
    conn = sqlite3.connect(db_path)
    conn.execute("DELETE FROM item")
    conn.commit()
    conn.close()
    assert cli.main(["seed", "--db", str(db_path), "--reset"]) == 0
    assert db.check_database(db_path) == 23


def test_seed_uses_the_environment_variable(tmp_path, monkeypatch):
    path = tmp_path / "from-env.db"
    monkeypatch.setenv("STOCK_API_DB", str(path))
    assert cli.main(["seed"]) == 0
    assert path.is_file()


def test_serve_refuses_a_missing_database_and_creates_nothing(tmp_path, capsys):
    missing = tmp_path / "missing.db"
    assert cli.main(["serve", "--db", str(missing)]) == 1
    assert "Database not found" in capsys.readouterr().err
    assert list(tmp_path.iterdir()) == []


def test_failed_build_keeps_the_existing_database(db_path, monkeypatch):
    before = hashlib.sha256(db_path.read_bytes()).hexdigest()

    def broken_build(path):
        path.write_bytes(b"half-built")
        raise sqlite3.OperationalError("disk full (simulated)")

    monkeypatch.setattr(db, "_build", broken_build)
    with pytest.raises(sqlite3.OperationalError):
        db.create_database(db_path, reset=True)
    assert hashlib.sha256(db_path.read_bytes()).hexdigest() == before
    assert [p.name for p in db_path.parent.iterdir()] == [db_path.name]
