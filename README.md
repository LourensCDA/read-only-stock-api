# read-only-stock-api: look up workshop stock without being able to change it

Another system at a made-up community workshop (a website, a till, a volunteer's spreadsheet) needs to see what consumables are in stock. This small API lets it look up items, page through the list and see what is running low, with no route or connection that can change the data.

## Install, run and test

You need Python 3.11 or newer. No other services are needed.

**Windows (PowerShell)**

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1   # if scripts are blocked: Set-ExecutionPolicy -Scope Process RemoteSigned
python -m pip install -e ".[dev]"
```

**macOS / Linux**

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
```

Then, on any system:

```text
stockapi seed                   # create data/stock.db with the made-up sample stock
stockapi serve                  # http://127.0.0.1:8000/items (Ctrl+C to stop)

python -m pytest                # tests
python -m ruff check .          # lint
python -m ruff format --check .
```

`stockapi seed --reset` replaces the database with fresh sample data. `--db` (or the `STOCK_API_DB` environment variable) points at another file; `serve` also takes `--host` and `--port`. `python -m stock_api <command>` works the same as `stockapi <command>`.

### Failure and recovery

```text
stockapi serve --db data/missing.db   # refuses to start: "Database not found ... Create it with 'stockapi seed'." (exit 1), and creates no file
stockapi seed                         # refuses to overwrite an existing database (exit 1)
stockapi seed --reset                 # starts again from the sample data
```

If the database disappears while the server is running, requests get `503 {"detail": "Database unavailable"}` and the file is not recreated.

## Example

With the server running, in PowerShell:

```powershell
Invoke-RestMethod "http://127.0.0.1:8000/items?limit=2" | ConvertTo-Json -Depth 3
```

or with curl on any system:

```text
curl "http://127.0.0.1:8000/items?limit=2"
```

```json
{
  "items": [
    {"code": "STK-0001", "name": "Wood screws 4x40 mm (box of 200)", "category": "fixings",
     "unit": "box", "quantity": 14, "reorder_level": 5, "low_stock": false},
    {"code": "STK-0002", "name": "Wood screws 4x25 mm (box of 200)", "category": "fixings",
     "unit": "box", "quantity": 3, "reorder_level": 5, "low_stock": true}
  ],
  "limit": 2,
  "next": "/items?limit=2&after=STK-0002"
}
```

Follow `next` until it is `null` to get every item exactly once. Other requests:

| Request | Result |
|---|---|
| `GET /items/STK-0010` | 200, masking tape, quantity 0 |
| `GET /items/STK-9999` | 404 `{"detail": "Item not found"}` |
| `GET /items?category=timber&limit=50` | 200, the four timber items |
| `GET /low-stock` | 200, eight items, sandpaper 240 grit (shortfall 18) first |
| `GET /items?limit=500` or `?sort=price` | 422 validation error |
| `POST /items` | 405, `Allow: GET` |

Each item in the sample database also has a cost price and a supplier note. Neither ever appears in a response; the tests check every route, including `/openapi.json`, for both. The full rules are in [SPEC.md](SPEC.md); the sample totals and page boundaries the tests check are in [`expected/seed_summary.json`](expected/seed_summary.json).

## Design choice: read-only by construction, not by convention

Leaving out POST routes is not enough on its own: a later change, or a bug in a query, could still write. So the database file is opened with SQLite's `mode=ro`, which refuses every write and never creates a missing file, and the connection also sets `query_only`. The only code that writes is the separate `seed` command. The tests run `UPDATE`, `INSERT`, `DELETE` and `DROP` through the service's own connection, with `query_only` switched off as well, and check that the database file's hash is unchanged.

Paging uses the item code as a cursor (`after=STK-0020`) instead of a page number, so the order is fixed by a unique key and the next-page rule is simple to state and to test.

## What it does not do

It has no write access, user accounts, API keys, sorting other than by code, or name search. It is meant to run on your own computer over plain HTTP; it is not set up to be put on the internet (no HTTPS, no rate limit).

All data in this repository is made up: the workshop, the stock, the prices and the supplier notes. Licence: [MIT](LICENSE). The dependencies are installed separately and not included here: FastAPI (MIT) and Uvicorn (BSD).
