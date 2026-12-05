"""Command line: create the sample database and run the local API server."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from stock_api import db

DEFAULT_DB = Path("data") / "stock.db"


def _default_db() -> Path:
    return Path(os.environ.get("STOCK_API_DB", DEFAULT_DB))


def main(argv: list[str] | None = None) -> int:
    """Run the stockapi command.

    Returns:
        0 on success, 1 when the database is missing, unreadable or already exists, 2 for bad arguments.
    """
    parser = argparse.ArgumentParser(prog="stockapi", description="Read-only workshop stock API (demo).")
    sub = parser.add_subparsers(dest="command", required=True)
    seed = sub.add_parser("seed", help="create the database with the made-up sample stock")
    seed.add_argument("--db", type=Path, default=None, help=f"database file (default {DEFAULT_DB})")
    seed.add_argument("--reset", action="store_true", help="replace an existing database")
    serve = sub.add_parser("serve", help="run the read-only API on this computer")
    serve.add_argument("--db", type=Path, default=None, help=f"database file (default {DEFAULT_DB})")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8000)
    args = parser.parse_args(argv)
    path = args.db or _default_db()

    if args.command == "seed":
        try:
            db.create_database(path, reset=args.reset)
        except PermissionError:
            print(f"{path} is in use. Stop the API server, then run seed again.", file=sys.stderr)
            return 1
        except FileExistsError:
            print(
                f"{path} already exists. Use --reset to replace it with fresh sample data.", file=sys.stderr
            )
            return 1
        print(f"Created {path} with the sample stock.")
        return 0

    import uvicorn

    from stock_api.app import create_app

    try:
        app = create_app(path)
    except db.DatabaseNotReady as exc:
        print(exc, file=sys.stderr)
        return 1
    print(f"Serving {path} read-only at http://{args.host}:{args.port}/items (Ctrl+C to stop).")
    uvicorn.run(app, host=args.host, port=args.port, log_level="info")
    return 0
