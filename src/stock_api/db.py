"""SQLite access: the seed command builds the database; the API only ever opens it read-only."""

from __future__ import annotations

import os
import sqlite3
from importlib import resources
from pathlib import Path

from stock_api import seed_data


class DatabaseNotReady(Exception):
    """The database file is missing or is not a stock database made by the seed command."""


def connect_read_only(path: Path) -> sqlite3.Connection:
    """Open an existing database so that no statement on this connection can change it.

    ``mode=ro`` makes SQLite refuse writes and never create a missing file; ``query_only`` is a
    second guard on the same connection. check_same_thread is off because FastAPI may open the
    connection in one worker thread and use it in another; each request uses its own connection.

    Raises:
        sqlite3.OperationalError: If the file does not exist or cannot be opened.
    """
    uri = Path(path).resolve().as_uri() + "?mode=ro"
    conn = sqlite3.connect(uri, uri=True, timeout=5, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA query_only = ON")
    return conn


def check_database(path: Path) -> int:
    """Confirm the database exists and holds the item table, without creating or changing anything.

    Returns:
        The number of items.

    Raises:
        DatabaseNotReady: With a message the command line can show as it is.
    """
    path = Path(path)
    if not path.is_file():
        raise DatabaseNotReady(f"Database not found: {path}. Create it with 'stockapi seed'.")
    try:
        conn = connect_read_only(path)
        try:
            return conn.execute("SELECT count(*) FROM item").fetchone()[0]
        finally:
            conn.close()
    except sqlite3.Error as exc:
        raise DatabaseNotReady(
            f"{path} is not a stock database ({exc}). Recreate it with 'stockapi seed --reset'."
        ) from exc


def create_database(path: Path, *, reset: bool = False) -> None:
    """Create a new database with the schema and the made-up sample stock.

    The database is built in a temporary file beside the target and moved into place only when it is
    complete, so a failure part-way through never loses an existing database or leaves a half-built one.

    Raises:
        FileExistsError: If the file exists and reset is False.
        PermissionError: If the existing file is in use (Windows), when reset is True.
    """
    path = Path(path)
    if path.exists() and not reset:
        raise FileExistsError(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(f".{path.name}.{os.getpid()}.building")
    temp.unlink(missing_ok=True)
    try:
        _build(temp)
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def _build(path: Path) -> None:
    schema = resources.files("stock_api").joinpath("schema.sql").read_text(encoding="utf-8")
    conn = sqlite3.connect(path, isolation_level=None)
    try:
        conn.executescript(schema)
        conn.execute("BEGIN")
        conn.executemany("INSERT INTO item VALUES (?, ?, ?, ?, ?, ?, ?, ?)", seed_data.ITEMS)
        conn.execute("COMMIT")
    finally:
        conn.close()
