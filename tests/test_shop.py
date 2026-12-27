from concurrent.futures import ThreadPoolExecutor

import pytest

from app import config


def together(n, job):
    with ThreadPoolExecutor(n) as pool:
        return list(pool.map(job, range(n)))


def stock(client, product):
    return client.get(f"/products/{product}").json()["stock"]


def test_an_order_takes_stock_and_works_out_the_total(client, add, order):
    mug, bowl = add("MUG", 5, 1800), add("BOWL", 5, 2200)
    r = order((mug, 2), (bowl, 1))
    assert r.status_code == 201 and r.json()["total_cents"] == 5800
    assert (stock(client, mug), stock(client, bowl)) == (3, 4)


def test_the_last_item_is_sold_only_once(client, add, order):
    lamp = add("LAMP", 1)
    codes = sorted(r.status_code for r in together(20, lambda _: order((lamp, 1))))
    assert codes == [201] + [409] * 19 and stock(client, lamp) == 0


def test_big_orders_at_the_same_moment_never_oversell(client, add, order):
    a, b = add("AAA", 10), add("BBB", 10)
    results = together(16, lambda i: order((a, 3), (b, 1)) if i % 2 else order((b, 1), (a, 3)))
    assert {r.status_code for r in results} == {201, 409}
    assert sum(r.status_code == 201 for r in results) == 3 and (stock(client, a), stock(client, b)) == (1, 7)


def test_sending_the_same_order_twice_makes_one(client, add, order):
    mug = add(stock=5)
    results = together(8, lambda _: order((mug, 2), key="same-key-123"))
    assert len({r.json()["code"] for r in results}) == 1 and sorted(r.status_code for r in results) == [200] * 7 + [201]
    assert stock(client, mug) == 3
    assert order((mug, 1), key="same-key-123").status_code == 422


def test_if_one_item_is_short_nothing_is_taken(client, add, order):
    mug, lamp = add("MUG", 5), add("LAMP", 1)
    r = order((mug, 2), (lamp, 2))
    assert r.status_code == 409 and r.json()["detail"] == "Only 1 of Lamp left."
    assert (stock(client, mug), stock(client, lamp)) == (5, 1)


@pytest.mark.parametrize("bad", [{"items": []}, {"customer_email": "nope"}, {"customer_name": " "}, {"total_cents": 1}, {"items": [{"product_id": 1, "quantity": -2}]}, {"items": [{"product_id": 1, "quantity": 1}] * 2}])
def test_bad_orders_are_refused(add, order, bad):
    add()
    assert order((1, 1), **bad).status_code == 422


def test_an_order_needs_a_key_and_a_real_product(client, add, order):
    add()
    assert client.post("/orders", json={"customer_name": "Olivia", "customer_email": "o@example.com", "items": [{"product_id": 1, "quantity": 1}]}).status_code == 422
    assert order((999, 1)).status_code == 404


def test_tracking_does_not_show_personal_details(client, add, order):
    code = order((add(), 1)).json()["code"]
    seen = client.get(f"/orders/{code.lower()}").json()
    assert seen["status"] == "new" and "customer_email" not in seen and client.get("/orders/NOPE").status_code == 404


def test_cancelling_puts_stock_back_once(client, add, order, staff):
    mug = add(stock=5)
    order((mug, 3))
    results = together(6, lambda _: client.post("/staff/orders/1/status", headers=staff, json={"status": "cancelled"}))
    assert sorted(r.status_code for r in results) == [200] + [409] * 5 and stock(client, mug) == 5


def test_orders_move_step_by_step(client, add, order, staff):
    order((add(), 1))
    move = lambda to: client.post("/staff/orders/1/status", headers=staff, json={"status": to}).status_code
    assert [move("shipped"), move("packed"), move("shipped"), move("cancelled")] == [409, 200, 200, 409]


def test_old_orders_keep_their_price(client, add, order, staff):
    mug = add(price=1800)
    code = order((mug, 1)).json()["code"]
    assert client.patch(f"/products/{mug}", headers=staff, json={"price_cents": 2500}).json()["price_cents"] == 2500
    assert client.get(f"/orders/{code}").json()["total_cents"] == 1800


def test_stock_history_explains_every_change(client, add, order, staff):
    mug = add(stock=5)
    code = order((mug, 2)).json()["code"]
    change = lambda n: client.post(f"/products/{mug}/stock", headers=staff, json={"change": n, "reason": "Stock count"})
    assert change(-9).status_code == 409 and change(0).status_code == 400 and change(4).json()["stock"] == 7
    history = client.get(f"/products/{mug}/stock", headers=staff).json()
    assert [(m["change"], m["stock_after"], m["reason"]) for m in history] == [(4, 7, "Stock count"), (-2, 3, f"Order {code}"), (5, 5, "Opening stock")]


def test_search_filters_and_pages(client, add, staff):
    for sku, n in (("MUG-A", 1), ("MUG-B", 0), ("VASE", 3)):
        add(sku, n)
    names = lambda **q: [p["name"] for p in client.get("/products", params=q).json()["items"]]
    assert names(search="mug") == ["Mug-A", "Mug-B"] and names(search="mug", in_stock=True) == ["Mug-A"] and names(search="%") == [] and names(category="home") == []
    assert client.get("/products", params={"size": 2, "page": 2}).json() | {"items": 0} == {"items": 0, "total": 3, "page": 2, "pages": 2}
    client.patch("/products/3", headers=staff, json={"active": False})
    assert names(search="vase") == [] and client.get("/products/3").status_code == 404


def test_the_same_sku_cannot_be_added_twice(client, add, staff):
    add("MUG")
    assert client.post("/products", headers=staff, json={"sku": "MUG", "name": "Other", "category": "home", "price_cents": 100}).status_code == 409


def test_low_stock_and_sales(client, add, order, staff):
    mug, vase = add("MUG", 6, 1000), add("VASE", 50, 2000)
    order((mug, 2)), order((vase, 1)), order((vase, 9))
    client.post("/staff/orders/3/status", headers=staff, json={"status": "cancelled"})
    assert [p["sku"] for p in client.get("/staff/low-stock", headers=staff).json()] == ["MUG"]
    assert client.get("/staff/sales", headers=staff).json() == {"days": 30, "orders": 2, "revenue_cents": 4000, "best_sellers": [{"name": "Mug", "sold": 2}, {"name": "Vase", "sold": 1}]}
    assert len(client.get("/staff/orders", params={"status": "new"}, headers=staff).json()) == 2


@pytest.mark.parametrize("method,path", [("POST", "/products"), ("PATCH", "/products/1"), ("POST", "/products/1/stock"), ("GET", "/products/1/stock"), ("GET", "/staff/low-stock"), ("GET", "/staff/orders"), ("POST", "/staff/orders/1/status"), ("GET", "/staff/sales")])
def test_staff_pages_need_sign_in(client, method, path):
    assert client.request(method, path).status_code == 401
    assert client.request(method, path, headers={"Authorization": "Bearer wrong"}).status_code == 401


def test_five_wrong_passwords_lock_sign_in(client):
    attempt = lambda p: client.post("/auth/token", data={"username": "staff@pebblewick.example", "password": p}).status_code
    assert [attempt("nope") for _ in range(5)] == [401] * 5 and attempt("test-password") == 429


def test_it_will_not_start_with_weak_secrets(monkeypatch):
    monkeypatch.setenv("SECRET_KEY", "short")
    with pytest.raises(RuntimeError):
        config.load()
