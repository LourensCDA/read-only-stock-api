# Spec: read-only stock API (version 1)

One page. The README explains how to use it; this file states the rules the code and tests follow.

## Inputs and outputs

- **Input:** a SQLite database made by `stockapi seed` with the made-up workshop stock, and HTTP GET requests.
- **Output:** JSON. Nothing else: the service writes no files, rows or logs to the database folder.
- The seed command is the only code that writes the database. The service opens it with SQLite's `mode=ro` and `PRAGMA query_only = ON`, never creates it, and refuses to start if it is missing or has no `item` table.

## What identifies a record

| Record | Identity | Unique |
|---|---|---|
| Stock item | code `STK-` + four ASCII digits, upper case exactly | yes, primary key |

An item has no states in version 1: the service only reads it. It is **low stock** when its quantity is at or below its reorder level.

## Fields

| Field | Returned | Notes |
|---|---|---|
| `code`, `name`, `category`, `unit`, `quantity`, `reorder_level` | yes | every item route |
| `low_stock` | yes | worked out: `quantity <= reorder_level` |
| `shortfall` | `/low-stock` only | `reorder_level - quantity`, 0 when exactly at the level |
| `cost_price_cents`, `supplier_note` | **never** | internal; no query selects them and no response model has them |

Every query names its columns. Whole rows are never returned.

## Routes

| Route | Query parameters | Returns |
|---|---|---|
| `GET /health` | none | `{"status": "ok"}` after a read from the database |
| `GET /items` | `limit` (1–50, default 20), `after` (an item code), `category` | `{"items": [...], "limit": n, "next": path or null}` |
| `GET /items/{code}` | none | one item |
| `GET /low-stock` | none | `{"items": [...]}`, largest shortfall first, then by code |
| `GET /openapi.json` | none | the machine-readable contract (the interactive `/docs` pages are off) |

Categories: `electrical`, `finishing`, `fixings`, `safety`, `timber`.

## Paging

- Items are always sorted by `code` ascending, the unique key. There is no sort parameter.
- A page holds the first `limit` items whose code is greater than `after` (and match `category`, if given). `after` does not have to be an existing code.
- **Next-page rule:** `next` is the path of the following page, `/items?limit=n&after=<last code on this page>` (plus `category` when filtering), and is present only when at least one more item follows. The last page has `next: null`. Asking for the page after the last item gives `items: []` and `next: null`.
- The sample data does not change while the service runs, so following `next` returns every item exactly once.

## Errors

All errors are JSON with a `detail` field.

| Situation | Result |
|---|---|
| Unknown item code (valid format) | 404 `{"detail": "Item not found"}` |
| Unknown path | 404 `{"detail": "Not Found"}` |
| POST, PUT, PATCH, DELETE, HEAD, OPTIONS on any route | 405 `{"detail": "Method Not Allowed"}`, header `Allow: GET` |
| `limit` not a whole number from 1 to 50; `after` or the path code not in `STK-0000` form; unknown `category`; any query parameter a route does not list (for example `sort`, `offset`, `fields`) | 422, FastAPI's standard validation error: `detail` is a list of `{type, loc, msg, input}` |
| Database missing or unreadable after start | 503 `{"detail": "Database unavailable"}`; the detail goes to the server log |
| Database missing or not a stock database at start | the service does not start: message and exit code 1 |

Every response carries `X-Content-Type-Options: nosniff`, `Cache-Control: no-store` and `Content-Security-Policy: default-src 'none'; frame-ancestors 'none'`.

## Leave out (version 1)

Write access of any kind, user accounts or API keys, public hosting, HTTPS, rate limiting, data that changes during paging, sorting by other fields, searching by name.
