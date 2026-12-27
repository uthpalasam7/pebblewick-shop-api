"""Demo mode: python -m app.demo. Made-up products and orders, wiped each time it starts."""
import secrets
import tempfile
from pathlib import Path

import uvicorn
from fastapi.staticfiles import StaticFiles

from .config import Settings
from .main import create_app
from .models import Base
from .schemas import OrderIn, ProductIn
from .service import add_product, change_status, place_order

PRODUCTS = [("LAMP-DESK", "Brass desk lamp", "lighting", 8900, 6), ("MUG-BLUE", "Blue stoneware mug", "kitchen", 1800, 40), ("VASE-TALL", "Tall clay vase", "home", 4600, 9),
            ("CANDLE-FIG", "Fig candle", "home", 2400, 44), ("THROW-WOOL", "Wool throw", "home", 7800, 8), ("BOWL-OAT", "Oat glaze bowl", "kitchen", 2200, 30),
            ("BOARD-OAK", "Oak chopping board", "kitchen", 3900, 14), ("LANTERN-S", "Small lantern", "lighting", 3200, 16)]
ORDERS = [("Noah Weiss", [(4, 6), (2, 4)], "shipped"), ("Ines Costa", [(6, 4)], "shipped"), ("Lucas Martin", [(5, 2)], "cancelled"), ("Priya Nair", [(1, 1), (8, 2)], "shipped"),
          ("Emma Clarke", [(3, 1), (4, 2)], "packed"), ("Tom Becker", [(7, 1), (6, 2)], "packed"), ("Aisha Khan", [(5, 2), (2, 1)], "new"), ("Kenji Sato", [(1, 1)], "new"), ("Olivia Brown", [(2, 2), (4, 1)], "new")]


def build():
    folder = Path(tempfile.mkdtemp(prefix="pebblewick-"))
    app = create_app(Settings(f"sqlite:///{folder / 'demo.db'}", secrets.token_hex(32), "staff@pebblewick.example", "demo-password"))
    with app.state.sessions() as db:
        Base.metadata.create_all(db.get_bind())
        for sku, name, category, price, stock in PRODUCTS:
            add_product(db, ProductIn(sku=sku, name=name, category=category, price_cents=price, stock=stock))
        for name, items, status in ORDERS:
            order, _ = place_order(db, OrderIn(customer_name=name, customer_email=name.split()[0].lower() + "@example.com", items=[{"product_id": p, "quantity": q} for p, q in items]), secrets.token_hex(8))
            for step in {"shipped": ["packed", "shipped"], "new": []}.get(status, [status]):
                change_status(db, order.id, step)
    # A small sample shop and staff page, to see the API working. They only use the public API.
    app.mount("/sample", StaticFiles(directory=Path(__file__).parent / "sample", html=True))
    return app


if __name__ == "__main__":
    print("API docs:    http://localhost:8000/docs\nSample shop: http://localhost:8000/sample/\nStaff page:  http://localhost:8000/sample/staff.html   (staff@pebblewick.example / demo-password)")
    uvicorn.run(build(), host="127.0.0.1", port=8000, log_level="warning")
