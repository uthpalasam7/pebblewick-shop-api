"""The shop's rules. No web code here, so they are easy to read and test."""
import hashlib
import secrets
from datetime import timedelta

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .models import Order, OrderItem, Product, StockMove, now
from .schemas import OrderIn, ProductIn, ProductPatch

MOVES = {"new": {"packed", "cancelled"}, "packed": {"shipped", "cancelled"}, "shipped": set(), "cancelled": set()}


class ShopError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status, self.message = status, message


def get_product(db: Session, product_id: int, staff: bool = False) -> Product:
    product = db.get(Product, product_id)
    if not product or not (product.active or staff):
        raise ShopError(404, "We can't find that product.")
    return product


def list_products(db: Session, search: str, category: str, in_stock: bool, page: int, size: int):
    query = select(Product).where(Product.active)
    if search:
        query = query.where(Product.name.icontains(search, autoescape=True))
    if category:
        query = query.where(Product.category == category)
    if in_stock:
        query = query.where(Product.stock > 0)
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    items = db.scalars(query.order_by(Product.name, Product.id).offset((page - 1) * size).limit(size)).all()
    return items, total


def add_product(db: Session, data: ProductIn) -> Product:
    product = Product(**data.model_dump())
    db.add(product)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise ShopError(409, f"SKU {data.sku} is already used.") from None
    if product.stock:
        db.add(StockMove(product_id=product.id, change=product.stock, stock_after=product.stock, reason="Opening stock"))
    db.commit()
    return product


def edit_product(db: Session, product_id: int, data: ProductPatch) -> Product:
    product = get_product(db, product_id, staff=True)
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(product, field, value)
    db.commit()
    return product


def move_stock(db: Session, product_id: int, change: int, reason: str) -> int | None:
    """Change stock in one database step. Returns the new amount, or None if there isn't enough.

    "Check, then change" in two steps is how shops sell the last item twice.
    Here the check and the change are the same statement.
    """
    after = db.scalar(update(Product).where(Product.id == product_id, Product.stock + change >= 0)
                      .values(stock=Product.stock + change).returning(Product.stock).execution_options(synchronize_session=False))
    if after is not None:
        db.add(StockMove(product_id=product_id, change=change, stock_after=after, reason=reason))
    return after


def adjust_stock(db: Session, product_id: int, change: int, reason: str) -> Product:
    if change == 0:
        raise ShopError(400, "The change can't be zero.")
    product = get_product(db, product_id, staff=True)
    if move_stock(db, product_id, change, reason) is None:
        raise ShopError(409, f"Only {product.stock} left, so {-change} can't be removed.")
    db.commit()
    db.refresh(product)
    return product


def place_order(db: Session, data: OrderIn, key: str) -> tuple[Order, bool]:
    """Returns the order, and whether it is new. The same key always gives the same order."""
    digest = hashlib.sha256(data.model_dump_json().encode()).hexdigest()

    def earlier() -> Order | None:
        order = db.scalar(select(Order).where(Order.idempotency_key == key))
        if order and order.request_hash != digest:
            raise ShopError(422, "This Idempotency-Key was used for a different order.")
        return order

    if order := earlier():
        return order, False

    order = Order(code=secrets.token_hex(5).upper(), idempotency_key=key, request_hash=digest,
                  customer_name=data.customer_name, customer_email=data.customer_email, total_cents=0)
    db.add(order)
    try:
        db.flush()
    except IntegrityError:  # the same request arrived twice at the same moment
        db.rollback()
        if order := earlier():
            return order, False
        raise

    # Always in the same order, so two big orders can't block each other.
    for line in sorted(data.items, key=lambda i: i.product_id):
        product = get_product(db, line.product_id)
        name, price = product.name, product.price_cents
        if move_stock(db, line.product_id, -line.quantity, f"Order {order.code}") is None:
            left = db.scalar(select(Product.stock).where(Product.id == line.product_id))
            raise ShopError(409, f"{name} is sold out." if not left else f"Only {left} of {name} left.")
        db.add(OrderItem(order_id=order.id, product_id=line.product_id, name=name, quantity=line.quantity, price_cents=price))
        order.total_cents += price * line.quantity
    db.commit()
    db.refresh(order)
    return order, True


def find_order(db: Session, code: str) -> Order:
    order = db.scalar(select(Order).where(Order.code == code.strip().upper()))
    if not order:
        raise ShopError(404, "We can't find that order.")
    return order


def change_status(db: Session, order_id: int, status: str) -> Order:
    order = db.get(Order, order_id)
    if not order:
        raise ShopError(404, "We can't find that order.")
    before = order.status
    if status not in MOVES[before]:
        raise ShopError(409, f"An order that is {before} can't become {status}.")
    changed = db.execute(update(Order).where(Order.id == order_id, Order.status == before).values(status=status).execution_options(synchronize_session=False))
    if changed.rowcount == 0:
        raise ShopError(409, "Someone else just changed this order.")
    if status == "cancelled":
        for item in sorted(order.items, key=lambda i: i.product_id):
            move_stock(db, item.product_id, item.quantity, f"Order {order.code} cancelled")
    db.commit()
    db.refresh(order)
    return order


def sales(db: Session, days: int) -> dict:
    recent = (Order.created_at >= now() - timedelta(days=days), Order.status != "cancelled")
    count, revenue = db.execute(select(func.count(Order.id), func.coalesce(func.sum(Order.total_cents), 0)).where(*recent)).one()
    sold = func.sum(OrderItem.quantity)
    best = db.execute(select(Product.name, sold).join(OrderItem, OrderItem.product_id == Product.id).join(Order).where(*recent)
                      .group_by(Product.id, Product.name).order_by(sold.desc(), Product.name).limit(5)).all()
    return {"days": days, "orders": count, "revenue_cents": revenue, "best_sellers": [{"name": n, "sold": s} for n, s in best]}
