"""Bad input gets the framework's standard 422 validation error and never reaches the database."""

from __future__ import annotations

import pytest

from stock_api.app import MAX_PAGE_SIZE

# Non-ASCII digits that a loose \d pattern would accept.
ARABIC_INDIC_DIGITS = "".join(chr(0x661 + i) for i in range(4))


def assert_422(response, location: list[str]) -> None:
    assert response.status_code == 422
    errors = response.json()["detail"]
    assert any(error["loc"] == location for error in errors), errors


@pytest.mark.parametrize("limit", ["0", "-1", "-50", str(MAX_PAGE_SIZE + 1), "1000000", "abc", "1.5", ""])
def test_bad_page_sizes(client, limit):
    assert_422(client.get("/items", params={"limit": limit}), ["query", "limit"])


def test_largest_page_size_is_allowed(client):
    assert client.get("/items", params={"limit": MAX_PAGE_SIZE}).status_code == 200


@pytest.mark.parametrize(
    "after", ["", "stk-0001", "STK-1", "STK-00001", "1 OR 1=1", "STK-0001\n", "STK-" + ARABIC_INDIC_DIGITS]
)
def test_bad_after_cursor(client, after):
    assert_422(client.get("/items", params={"after": after}), ["query", "after"])


@pytest.mark.parametrize("category", ["", "Fixings", "tools", "fixings,timber"])
def test_unknown_category(client, category):
    assert_422(client.get("/items", params={"category": category}), ["query", "category"])


@pytest.mark.parametrize(
    "path, name",
    [
        ("/items?sort=name", "sort"),
        ("/items?order=desc", "order"),
        ("/items?offset=5", "offset"),
        ("/items?fields=cost_price_cents", "fields"),
        ("/items/STK-0001?fields=supplier_note", "fields"),
        ("/low-stock?category=timber", "category"),
        ("/health?verbose=1", "verbose"),
        ("/openapi.json?fields=cost_price_cents", "fields"),
    ],
)
def test_unknown_query_parameters_are_refused(client, path, name):
    assert_422(client.get(path), ["query", name])


@pytest.mark.parametrize("code", ["stk-0001", "STK-1", "STK-00010", "0001", "STK-0001 "])
def test_bad_item_code(client, code):
    assert_422(client.get(f"/items/{code}"), ["path", "code"])
