"""The HTTP API: four GET routes over a read-only database connection."""

# No "from __future__ import annotations" here: FastAPI must resolve the Annotated
# aliases defined inside create_app at runtime.
import logging
import sqlite3
from collections.abc import Iterator
from pathlib import Path
from typing import Annotated, Literal
from urllib.parse import urlencode

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi import Path as PathParam
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from stock_api import db, queries

log = logging.getLogger("stock_api")

MAX_PAGE_SIZE = 50
DEFAULT_PAGE_SIZE = 20
CODE_PATTERN = r"^STK-[0-9]{4}$"
Category = Literal["electrical", "finishing", "fixings", "safety", "timber"]

_SECURITY_HEADERS = {
    "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff",
    "Cache-Control": "no-store",
}


class ItemQuery(BaseModel):
    """Query parameters for GET /items. Any other parameter (for example `sort`) is refused."""

    model_config = ConfigDict(extra="forbid")

    limit: int = Field(DEFAULT_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE)
    after: str | None = Field(None, pattern=CODE_PATTERN)
    category: Category | None = None


class NoQuery(BaseModel):
    """Routes that take no query parameters refuse any that are sent."""

    model_config = ConfigDict(extra="forbid")


class Item(BaseModel):
    code: str
    name: str
    category: Category
    unit: str
    quantity: int
    reorder_level: int
    low_stock: bool


class LowStockItem(Item):
    shortfall: int


class ItemPage(BaseModel):
    items: list[Item]
    limit: int
    next: str | None = Field(description="Path of the next page, or null when this is the last page.")


class LowStockList(BaseModel):
    items: list[LowStockItem]


class Health(BaseModel):
    status: Literal["ok"]


def create_app(db_path: Path | str) -> FastAPI:
    """Build the API for an existing database made by `stockapi seed`.

    Raises:
        db.DatabaseNotReady: If the database is missing or unreadable; the API never creates one.
    """
    db_path = Path(db_path)
    db.check_database(db_path)

    app = FastAPI(
        title="Workshop stock (read-only)",
        version="0.1.0",
        docs_url=None,
        redoc_url=None,
        # FastAPI's built-in contract route accepts any query parameter and HEAD; it is replaced
        # below by a plain GET route with the same rules as the others.
        openapi_url=None,
    )
    # Tests use this to prove that the service's own connection cannot write.
    app.state.open_connection = lambda: db.connect_read_only(db_path)

    def get_db() -> Iterator[sqlite3.Connection]:
        conn = app.state.open_connection()
        try:
            yield conn
        finally:
            conn.close()

    Conn = Annotated[sqlite3.Connection, Depends(get_db)]

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers.update(_SECURITY_HEADERS)
        return response

    @app.exception_handler(sqlite3.Error)
    async def database_error(request: Request, exc: sqlite3.Error) -> JSONResponse:
        log.error("Database error on %s %s: %s", request.method, request.url.path, exc)
        return JSONResponse({"detail": "Database unavailable"}, status_code=503, headers=_SECURITY_HEADERS)

    @app.get("/health", response_model=Health)
    def health(conn: Conn, _: Annotated[NoQuery, Query()]) -> dict:
        conn.execute("SELECT 1 FROM item LIMIT 1").fetchall()
        return {"status": "ok"}

    @app.get("/items", response_model=ItemPage)
    def list_items(conn: Conn, params: Annotated[ItemQuery, Query()]) -> dict:
        items, more = queries.item_page(
            conn, limit=params.limit, after=params.after, category=params.category
        )
        next_link = None
        if more:
            next_params = {"limit": params.limit, "after": items[-1]["code"]}
            if params.category is not None:
                next_params["category"] = params.category
            next_link = "/items?" + urlencode(next_params)
        return {"items": items, "limit": params.limit, "next": next_link}

    @app.get("/items/{code}", response_model=Item, responses={404: {"description": "Item not found"}})
    def get_item(
        conn: Conn,
        code: Annotated[str, PathParam(pattern=CODE_PATTERN)],
        _: Annotated[NoQuery, Query()],
    ) -> dict:
        item = queries.item_by_code(conn, code)
        if item is None:
            raise HTTPException(status_code=404, detail="Item not found")
        return item

    @app.get("/low-stock", response_model=LowStockList)
    def list_low_stock(conn: Conn, _: Annotated[NoQuery, Query()]) -> dict:
        return {"items": queries.low_stock(conn)}

    @app.get("/openapi.json", include_in_schema=False)
    def openapi_contract(_: Annotated[NoQuery, Query()]) -> dict:
        return app.openapi()

    return app
