import os

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.models import Base


@pytest.fixture
def client(tmp_path):
    # Set TEST_DATABASE_URL to run the same tests on PostgreSQL.
    url = os.getenv("TEST_DATABASE_URL") or f"sqlite:///{tmp_path / 'test.db'}"
    app = create_app(Settings(url, "t" * 40, "staff@pebblewick.example", "test-password"))
    with TestClient(app) as c:
        yield c
        with app.state.sessions() as db:
            db.rollback()
            Base.metadata.drop_all(db.get_bind())


@pytest.fixture
def staff(client):
    r = client.post("/auth/token", data={"username": "staff@pebblewick.example", "password": "test-password"})
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture
def add(client, staff):
    def _add(sku="MUG-BLUE", stock=5, price=1800, **more):
        r = client.post("/products", headers=staff, json={"sku": sku, "name": sku.title(), "category": "kitchen", "price_cents": price, "stock": stock, **more})
        assert r.status_code == 201, r.text
        return r.json()["id"]
    return _add


@pytest.fixture
def order(client):
    count = iter(range(10_000))

    def _order(*items, key=None, **more):
        body = {"customer_name": "Olivia Brown", "customer_email": "olivia@example.com", "items": [{"product_id": p, "quantity": q} for p, q in items], **more}
        return client.post("/orders", json=body, headers={"Idempotency-Key": key or f"test-key-{next(count)}"})
    return _order
