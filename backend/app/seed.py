"""Demo data: `python -m app.seed` (idempotent)."""

from sqlalchemy import select

from app.core.security import hash_password
from app.db import SessionLocal
from app.models import Category, Product, Role, User

USERS = [
    ("admin@shopagent.test", "Quản trị viên", Role.ADMIN),
    ("customer@shopagent.test", "Khách hàng demo", Role.CUSTOMER),
]

CATEGORIES = {"dien-thoai": "Điện thoại", "laptop": "Laptop", "phu-kien": "Phụ kiện"}

PRODUCTS = [
    ("PH-IP15", "iPhone 15 128GB", "dien-thoai", 19_990_000, 12),
    ("PH-S24", "Samsung Galaxy S24", "dien-thoai", 17_490_000, 8),
    ("PH-RN13", "Xiaomi Redmi Note 13", "dien-thoai", 4_690_000, 30),
    ("LT-MBA13", "MacBook Air 13 M3", "laptop", 27_990_000, 5),
    ("LT-TUF15", "ASUS TUF Gaming F15", "laptop", 21_490_000, 0),
    ("LT-IDP5", "Lenovo IdeaPad Slim 5", "laptop", 15_990_000, 9),
    ("AC-APP2", "AirPods Pro 2", "phu-kien", 5_490_000, 20),
    ("AC-CHG65", "Sạc nhanh GaN 65W", "phu-kien", 690_000, 50),
    ("AC-MX3S", "Chuột Logitech MX Master 3S", "phu-kien", 2_290_000, 3),
]


def seed() -> None:
    with SessionLocal() as db:
        for email, name, role in USERS:
            if not db.scalar(select(User.id).where(User.email == email)):
                db.add(User(email=email, full_name=name, role=role.value, password_hash=hash_password("password123")))
        categories = {}
        for slug, name in CATEGORIES.items():
            category = db.scalar(select(Category).where(Category.slug == slug))
            if category is None:
                category = Category(slug=slug, name=name)
                db.add(category)
                db.flush()
            categories[slug] = category
        for sku, name, slug, price, stock in PRODUCTS:
            if not db.scalar(select(Product.id).where(Product.sku == sku)):
                db.add(Product(sku=sku, name=name, category_id=categories[slug].id, price=price, stock=stock))
        db.commit()


if __name__ == "__main__":
    seed()
    print("Seeded demo data.")
