"""The only SQL the API runs. Every query names its columns; internal columns are never selected."""

from __future__ import annotations

import sqlite3

# Public columns, in response order. cost_price_cents and supplier_note are deliberately absent.
_ITEM_COLUMNS = "code, name, category, unit, quantity, reorder_level"


def _item(row: sqlite3.Row) -> dict:
    return {
        "code": row["code"],
        "name": row["name"],
        "category": row["category"],
        "unit": row["unit"],
        "quantity": row["quantity"],
        "reorder_level": row["reorder_level"],
        "low_stock": row["quantity"] <= row["reorder_level"],
    }


def item_page(
    conn: sqlite3.Connection, *, limit: int, after: str | None, category: str | None
) -> tuple[list[dict], bool]:
    """Return up to `limit` items with a code greater than `after`, in code order.

    One extra row is read to learn whether another page follows, so the last page has no next link.

    Returns:
        The items, and True when at least one more item comes after them.
    """
    sql = f"SELECT {_ITEM_COLUMNS} FROM item WHERE code > ?"
    params: list[object] = [after or ""]
    if category is not None:
        sql += " AND category = ?"
        params.append(category)
    sql += " ORDER BY code LIMIT ?"
    params.append(limit + 1)
    rows = conn.execute(sql, params).fetchall()
    return [_item(row) for row in rows[:limit]], len(rows) > limit


def item_by_code(conn: sqlite3.Connection, code: str) -> dict | None:
    row = conn.execute(f"SELECT {_ITEM_COLUMNS} FROM item WHERE code = ?", (code,)).fetchone()
    return _item(row) if row else None


def low_stock(conn: sqlite3.Connection) -> list[dict]:
    """Return items at or below their reorder level, furthest below first, then by code."""
    rows = conn.execute(
        f"SELECT {_ITEM_COLUMNS} FROM item WHERE quantity <= reorder_level"
        " ORDER BY reorder_level - quantity DESC, code"
    ).fetchall()
    return [{**_item(row), "shortfall": row["reorder_level"] - row["quantity"]} for row in rows]
