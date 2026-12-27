# Pebblewick Shop API (demo project)

![The app on its devices](docs/cover.jpg)

The backend of a small online shop: products, stock and orders. Pebblewick is made up.

## Try it (needs Python 3.11 or newer)

    python3 -m venv .venv
    source .venv/bin/activate
    pip install -r requirements.txt
    python -m app.demo

Then open:

- http://localhost:8000/sample/ the sample shop
- http://localhost:8000/sample/staff.html the staff dashboard
- http://localhost:8000/docs the API docs (press Authorize for the staff part)

Staff sign-in: `staff@pebblewick.example` / `demo-password`.
Demo data is made new each time it starts.

## Run it for real

Set these, then run `uvicorn --factory app.main:create_app`:

| Setting | What it is |
|---|---|
| `SECRET_KEY` | At least 32 random characters |
| `STAFF_PASSWORD` | At least 10 characters |
| `STAFF_EMAIL` | The staff sign-in email |
| `DATABASE_URL` | SQLite by default. PostgreSQL: `postgresql+psycopg://user:password@host/shop` |

## How it works

- **No overselling.** Checking and taking stock is one database step (`move_stock` in `app/service.py`), so two buyers can't both get the last item.
- **No double orders.** Each order has an `Idempotency-Key`. Sending the same one again returns the first order.
- **All or nothing.** If one item is short, the whole order is undone and no stock is taken.
- **A history of every stock change**, with the reason.

## Where things are

`app/service.py` the shop's rules, `app/main.py` the web part, `app/models.py` the tables, `app/schemas.py` input checks, `app/sample/` a small shop and staff dashboard that show the API working.

## Tests

    python -m pytest

30 tests. Set `TEST_DATABASE_URL` to run them on PostgreSQL too.

## Not included

Card payments, emails and database migrations. One staff account.

Built with Python, FastAPI, SQLAlchemy, and SQLite or PostgreSQL.
