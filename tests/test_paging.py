"""Paging: fixed code order, a next link only when more items follow, and a hard maximum."""

from __future__ import annotations

from urllib.parse import parse_qs, urlsplit

from stock_api.app import MAX_PAGE_SIZE


def walk(client, first: str) -> list[dict]:
    """Follow next links from the first page, returning every page body."""
    pages, url = [], first
    while url is not None:
        response = client.get(url)
        assert response.status_code == 200
        pages.append(response.json())
        url = pages[-1]["next"]
        assert len(pages) <= 100, "paging did not end"
    return pages


def test_every_item_exactly_once_at_each_page_size(client, expected):
    for limit in (1, 2, 3, 7, 10, 22, 23, 24, MAX_PAGE_SIZE):
        pages = walk(client, f"/items?limit={limit}")
        codes = [item["code"] for page in pages for item in page["items"]]
        assert len(codes) == expected["items"]
        assert codes == sorted(set(codes)), f"duplicate or out of order at limit {limit}"
        assert all(len(page["items"]) == limit for page in pages[:-1])
        assert 1 <= len(pages[-1]["items"]) <= limit


def test_page_boundaries_and_last_page(client, expected):
    pages = walk(client, "/items?limit=10")
    assert [[p["items"][0]["code"], p["items"][-1]["code"]] for p in pages] == expected["pages_at_limit_10"]
    assert pages[0]["next"] == "/items?limit=10&after=STK-0010"
    assert pages[-1]["next"] is None


def test_page_after_the_last_item_is_empty(client):
    body = client.get("/items", params={"after": "STK-0023"}).json()
    assert body == {"items": [], "limit": 20, "next": None}


def test_after_need_not_be_an_existing_code(client):
    body = client.get("/items", params={"after": "STK-0000", "limit": 1}).json()
    assert [item["code"] for item in body["items"]] == ["STK-0001"]


def test_default_page_size(client):
    body = client.get("/items").json()
    assert body["limit"] == 20 and len(body["items"]) == 20
    assert body["next"] == "/items?limit=20&after=STK-0020"


def test_next_link_keeps_the_category_filter(client):
    pages = walk(client, "/items?category=fixings&limit=2")
    assert parse_qs(urlsplit(pages[0]["next"]).query) == {
        "limit": ["2"],
        "after": ["STK-0002"],
        "category": ["fixings"],
    }
    assert [i["code"] for p in pages for i in p["items"]] == [f"STK-000{n}" for n in range(1, 6)]
