from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.core.errors import BusinessError, NotFoundError
from app.models import Category, Product
from app.schemas import ProductIn, ProductSort, ProductUpdate

SORTS = {
    "newest": Product.id.desc(),
    "price_asc": Product.price.asc(),
    "price_desc": Product.price.desc(),
    "name": Product.name.asc(),
}


def list_categories(db: Session) -> list[Category]:
    return list(db.scalars(select(Category).order_by(Category.name)))


def search_products(
    db: Session,
    *,
    q: str | None = None,
    category_id: int | None = None,
    min_price: int | None = None,
    max_price: int | None = None,
    in_stock: bool = False,
    sort: ProductSort = "newest",
    page: int = 1,
    size: int = 20,
    include_inactive: bool = False,
) -> tuple[list[Product], int]:
    conditions = []
    if not include_inactive:
        conditions.append(Product.is_active.is_(True))
    if q:
        like = f"%{q.strip()}%"
        conditions.append(
            or_(
                Product.name.ilike(like),
                Product.sku.ilike(like),
                Product.description.ilike(like),
                Product.category_id.in_(select(Category.id).where(Category.name.ilike(like))),
            )
        )
    if category_id is not None:
        conditions.append(Product.category_id == category_id)
    if min_price is not None:
        conditions.append(Product.price >= min_price)
    if max_price is not None:
        conditions.append(Product.price <= max_price)
    if in_stock:
        conditions.append(Product.stock > 0)

    total = db.scalar(select(func.count()).select_from(Product).where(*conditions)) or 0
    stmt = (
        select(Product)
        .options(joinedload(Product.category))
        .where(*conditions)
        .order_by(SORTS[sort], Product.id)
        .offset((page - 1) * size)
        .limit(size)
    )
    return list(db.scalars(stmt)), total


def get_product(db: Session, product_id: int, include_inactive: bool = False) -> Product:
    product = db.get(Product, product_id, options=[joinedload(Product.category)])
    if product is None or (not product.is_active and not include_inactive):
        raise NotFoundError("Không tìm thấy sản phẩm")
    return product


def _ensure_category(db: Session, category_id: int) -> None:
    if db.get(Category, category_id) is None:
        raise BusinessError("Danh mục không tồn tại")


def create_product(db: Session, data: ProductIn) -> Product:
    _ensure_category(db, data.category_id)
    if db.scalar(select(Product.id).where(Product.sku == data.sku)):
        raise BusinessError("SKU đã tồn tại", 409)
    product = Product(**data.model_dump())
    db.add(product)
    db.commit()
    return get_product(db, product.id, include_inactive=True)


def update_product(db: Session, product_id: int, data: ProductUpdate) -> Product:
    product = get_product(db, product_id, include_inactive=True)
    changes = data.model_dump(exclude_unset=True)
    if "category_id" in changes and changes["category_id"] is not None:
        _ensure_category(db, changes["category_id"])
    for field, value in changes.items():
        setattr(product, field, value)
    db.commit()
    return get_product(db, product.id, include_inactive=True)


def archive_product(db: Session, product_id: int) -> None:
    """Products are archived, not deleted: past orders still point at them."""
    product = get_product(db, product_id, include_inactive=True)
    product.is_active = False
    db.commit()
