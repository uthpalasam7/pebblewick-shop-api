import time
from collections import defaultdict
from contextlib import asynccontextmanager
from datetime import timedelta
from math import ceil
from typing import Annotated

import jwt
from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request, Response
from fastapi.responses import JSONResponse
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from pwdlib import PasswordHash
from sqlalchemy import select, text
from sqlalchemy.orm import Session, sessionmaker

from . import config, schemas as s, service
from .models import Base, Order, Product, StockMove, make_engine, now

ABOUT = "Demo project: products, stock and orders for a small online shop. Pebblewick is made up."


def create_app(settings: config.Settings | None = None) -> FastAPI:
    settings = settings or config.load()
    engine = make_engine(settings.database_url)
    sessions = sessionmaker(engine, expire_on_commit=False)
    passwords = PasswordHash.recommended()
    staff_hash = passwords.hash(settings.staff_password)
    failed: dict[str, list[float]] = defaultdict(list)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        Base.metadata.create_all(engine)
        yield
        engine.dispose()

    app = FastAPI(title="Pebblewick Shop API", version="1.0.0", description=ABOUT, lifespan=lifespan,
                  swagger_ui_parameters={"defaultModelsExpandDepth": -1})

    def database():
        with sessions() as db:  # leaving this block without commit() undoes everything
            yield db

    Db = Annotated[Session, Depends(database)]
    login = OAuth2PasswordBearer(tokenUrl="auth/token")

    def staff_only(token: Annotated[str, Depends(login)]) -> str:
        try:
            return jwt.decode(token, settings.secret_key, algorithms=["HS256"], options={"require": ["exp", "sub"]})["sub"]
        except jwt.InvalidTokenError:
            raise HTTPException(401, "Sign in again.", headers={"WWW-Authenticate": "Bearer"}) from None

    staff = [Depends(staff_only)]

    def errors(*codes: int) -> dict:
        return {c: {"model": s.Problem} for c in codes}

    @app.exception_handler(service.ShopError)
    async def shop_error(_request: Request, error: service.ShopError):
        return JSONResponse({"detail": error.message}, error.status)

    # ---- shop ----
    @app.get("/products", tags=["Shop"], summary="Search products", response_model=s.ProductPage)
    def products(db: Db, search: Annotated[str, Query(max_length=60)] = "", category: Annotated[str, Query(max_length=40)] = "",
                 in_stock: bool = False, page: Annotated[int, Query(ge=1, le=10_000)] = 1, size: Annotated[int, Query(ge=1, le=100)] = 20):
        items, total = service.list_products(db, search.strip(), category.strip(), in_stock, page, size)
        return {"items": items, "total": total, "page": page, "pages": max(1, ceil(total / size))}

    @app.get("/products/{product_id}", tags=["Shop"], summary="See one product", response_model=s.ProductOut, responses=errors(404))
    def product(product_id: int, db: Db):
        return service.get_product(db, product_id)

    @app.post("/orders", tags=["Shop"], summary="Place an order", response_model=s.OrderOut, status_code=201, responses=errors(404, 409))
    def place_order(data: s.OrderIn, db: Db, response: Response,
                    idempotency_key: Annotated[str, Header(min_length=8, max_length=80, description="A new random value for each order. Sending it again never makes a second order.")]):
        order, is_new = service.place_order(db, data, idempotency_key)
        if not is_new:
            response.status_code = 200
        return order

    @app.get("/orders/{code}", tags=["Shop"], summary="Track an order", response_model=s.OrderOut, responses=errors(404))
    def track(code: str, db: Db):
        return service.find_order(db, code)

    # ---- staff ----
    @app.post("/auth/token", tags=["Staff"], summary="Sign in", response_model=s.Token, responses=errors(401, 429))
    def sign_in(form: Annotated[OAuth2PasswordRequestForm, Depends()], request: Request):
        who = request.client.host if request.client else ""
        failed[who] = [t for t in failed[who] if t > time.monotonic() - 600]
        if len(failed[who]) >= 5:
            raise HTTPException(429, "Too many wrong passwords. Wait 10 minutes.")
        right_password = passwords.verify(form.password, staff_hash)
        if form.username.strip().lower() != settings.staff_email.lower() or not right_password:
            failed[who].append(time.monotonic())
            raise HTTPException(401, "Wrong email or password.", headers={"WWW-Authenticate": "Bearer"})
        failed.pop(who, None)
        return {"access_token": jwt.encode({"sub": settings.staff_email, "exp": now() + timedelta(minutes=settings.token_minutes)}, settings.secret_key, "HS256")}

    @app.post("/products", tags=["Staff"], summary="Add a product", response_model=s.ProductOut, status_code=201, dependencies=staff, responses=errors(401, 409))
    def add_product(data: s.ProductIn, db: Db):
        return service.add_product(db, data)

    @app.patch("/products/{product_id}", tags=["Staff"], summary="Change a product", response_model=s.ProductOut, dependencies=staff, responses=errors(401, 404))
    def edit_product(product_id: int, data: s.ProductPatch, db: Db):
        return service.edit_product(db, product_id, data)

    @app.post("/products/{product_id}/stock", tags=["Staff"], summary="Add or remove stock", response_model=s.ProductOut, dependencies=staff, responses=errors(400, 401, 404, 409))
    def adjust_stock(product_id: int, data: s.StockChange, db: Db):
        return service.adjust_stock(db, product_id, data.change, data.reason)

    @app.get("/products/{product_id}/stock", tags=["Staff"], summary="See stock history", response_model=list[s.StockMoveOut], dependencies=staff, responses=errors(401, 404))
    def stock_history(product_id: int, db: Db):
        service.get_product(db, product_id, staff=True)
        return db.scalars(select(StockMove).where(StockMove.product_id == product_id).order_by(StockMove.id.desc()).limit(100)).all()

    @app.get("/staff/low-stock", tags=["Staff"], summary="What to reorder", response_model=list[s.ProductOut], dependencies=staff, responses=errors(401))
    def low_stock(db: Db):
        return db.scalars(select(Product).where(Product.active, Product.stock <= Product.low_stock_at).order_by(Product.stock, Product.name)).all()

    @app.get("/staff/orders", tags=["Staff"], summary="List orders", response_model=list[s.StaffOrderOut], dependencies=staff, responses=errors(401))
    def orders(db: Db, status: s.Status | None = None, page: Annotated[int, Query(ge=1, le=10_000)] = 1):
        query = select(Order).order_by(Order.id.desc()).offset((page - 1) * 50).limit(50)
        return db.scalars(query.where(Order.status == status) if status else query).all()

    @app.post("/staff/orders/{order_id}/status", tags=["Staff"], summary="Pack, ship or cancel", response_model=s.StaffOrderOut, dependencies=staff, responses=errors(401, 404, 409))
    def change_status(order_id: int, data: s.StatusChange, db: Db):
        return service.change_status(db, order_id, data.status)

    @app.get("/staff/sales", tags=["Staff"], summary="Sales and best sellers", response_model=s.Sales, dependencies=staff, responses=errors(401))
    def sales(db: Db, days: Annotated[int, Query(ge=1, le=366)] = 30):
        return service.sales(db, days)

    @app.get("/health", include_in_schema=False)
    def health(db: Db):
        db.execute(text("SELECT 1"))
        return {"ok": True}

    app.state.sessions = sessions
    return app
