"""Cost price and supplier notes never leave the service."""

from __future__ import annotations

from stock_api import seed_data


def test_public_fields_are_exactly_the_named_list(client, expected):
    public = set(expected["public_fields"])
    body = client.get("/items", params={"limit": 50}).json()
    assert all(set(item) == public for item in body["items"])
    assert set(client.get("/items/STK-0001").json()) == public
    low = client.get("/low-stock").json()["items"]
    assert all(set(item) == public | {"shortfall"} for item in low)


def test_hidden_values_appear_on_no_route(client, expected):
    notes = [row[7] for row in seed_data.ITEMS if row[7]]
    urls = ["/health", "/items?limit=50", "/low-stock", "/openapi.json"]
    urls += [f"/items/{row[0]}" for row in seed_data.ITEMS]
    for url in urls:
        text = client.get(url).text
        for name in expected["hidden_fields"]:
            assert name not in text, f"{name} leaked on {url}"
        for note in notes:
            assert note not in text, f"supplier note leaked on {url}"


def test_cost_price_values_are_not_returned(client):
    # Cost prices are in cents and differ from every public number, so none should be in the output.
    costs = {row[6] for row in seed_data.ITEMS}
    for item in client.get("/items", params={"limit": 50}).json()["items"]:
        assert not costs & {item["quantity"], item["reorder_level"]}
