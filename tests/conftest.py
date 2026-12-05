from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from stock_api import db
from stock_api.app import create_app

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def db_path(tmp_path: Path) -> Path:
    path = tmp_path / "stock.db"
    db.create_database(path)
    return path


@pytest.fixture
def app(db_path: Path):
    return create_app(db_path)


@pytest.fixture
def client(app):
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def expected() -> dict:
    return json.loads((ROOT / "expected" / "seed_summary.json").read_text(encoding="utf-8"))
