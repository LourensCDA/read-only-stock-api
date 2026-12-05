"""What each route returns for the sample data."""

from __future__ import annotations


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_item_detail(client):
    response = client.get("/items/STK-0010")
    assert response.status_code == 200
    assert response.json() == {
        "code": "STK-0010",
        "name": "Masking tape 24 mm",
        "category": "finishing",
        "unit": "roll",
        "quantity": 0,
        "reorder_level": 6,
        "low_stock": True,
    }


def test_unknown_item_is_a_clean_404(client):
    response = client.get("/items/STK-9999")
    assert response.status_code == 404
    assert response.json() == {"detail": "Item not found"}


def test_unknown_path_is_404(client):
    assert client.get("/stock").status_code == 404


def test_low_stock_order_and_shortfall(client, expected):
    response = client.get("/low-stock")
    assert response.status_code == 200
    items = response.json()["items"]
    assert [item["code"] for item in items] == expected["low_stock_order"]
    for item in items:
        assert item["low_stock"] is True
        assert item["shortfall"] == item["reorder_level"] - item["quantity"] >= 0
    # At the reorder level counts as low, with a shortfall of 0.
    assert items[-1]["code"] == "STK-0006" and items[-1]["shortfall"] == 0


def test_category_filter(client, expected):
    for category, count in expected["categories"].items():
        body = client.get("/items", params={"category": category, "limit": 50}).json()
        assert len(body["items"]) == count
        assert {item["category"] for item in body["items"]} == {category}


def test_security_headers_on_success_and_error(client):
    for path in ("/items", "/items/STK-9999", "/items?limit=0"):
        headers = client.get(path).headers
        assert headers["x-content-type-options"] == "nosniff"
        assert headers["cache-control"] == "no-store"
        assert "default-src 'none'" in headers["content-security-policy"]


def test_interactive_docs_are_off_but_the_contract_is_published(client):
    assert client.get("/docs").status_code == 404
    assert client.get("/redoc").status_code == 404
    spec = client.get("/openapi.json").json()
    assert set(spec["paths"]) == {"/health", "/items", "/items/{code}", "/low-stock"}
    assert all(set(methods) == {"get"} for methods in spec["paths"].values())
