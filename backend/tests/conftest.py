import os
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.api import ai as ai_api
from app.core.security import create_access_token, hash_password
from app.db import Base, get_db
from app.main import app
from app.models import Category, Product, Role, User
from app.services.ai.llm import FakeLLM
from app.services.rate_limit import SlidingWindowLimiter

# CI also runs the suite against PostgreSQL by setting TEST_DATABASE_URL.
TEST_DATABASE_URL = os.getenv("TEST_DATABASE_URL", "sqlite://")


@pytest.fixture(scope="session")
def engine():
    if TEST_DATABASE_URL.startswith("sqlite"):
        eng = create_engine(TEST_DATABASE_URL, connect_args={"check_same_thread": False}, poolclass=StaticPool)
    else:
        eng = create_engine(TEST_DATABASE_URL)
    yield eng
    eng.dispose()


@pytest.fixture()
def db(engine) -> Iterator[Session]:
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(engine)


@pytest.fixture()
def client(db: Session) -> Iterator[TestClient]:
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[ai_api.get_llm] = lambda: FakeLLM()
    ai_api.chat_limiter = SlidingWindowLimiter(1000)
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def make_user(db: Session, email: str, role: Role = Role.CUSTOMER) -> User:
    user = User(email=email, full_name=email.split("@")[0], role=role.value, password_hash=hash_password("password123"))
    db.add(user)
    db.commit()
    return user


def auth(user: User) -> dict[str, str]:
    return {"Authorization": f"Bearer {create_access_token(user.id, user.role)}"}


@pytest.fixture()
def admin(db) -> User:
    return make_user(db, "admin@test.dev", Role.ADMIN)


@pytest.fixture()
def customer(db) -> User:
    return make_user(db, "an@test.dev")


@pytest.fixture()
def catalog(db) -> dict[str, Product]:
    phones = Category(name="Điện thoại", slug="dien-thoai")
    laptops = Category(name="Laptop", slug="laptop")
    db.add_all([phones, laptops])
    db.flush()
    items = {
        "iphone": Product(sku="PH-IP15", name="iPhone 15", category_id=phones.id, price=19_990_000, stock=5),
        "redmi": Product(sku="PH-RN13", name="Redmi Note 13", category_id=phones.id, price=4_690_000, stock=10),
        "macbook": Product(sku="LT-MBA", name="MacBook Air M3", category_id=laptops.id, price=27_990_000, stock=1),
        "old": Product(sku="PH-OLD", name="Điện thoại cũ", category_id=phones.id, price=1_000_000, stock=3, is_active=False),
    }
    db.add_all(items.values())
    db.commit()
    return items
