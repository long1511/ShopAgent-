import secrets
import string
from collections import defaultdict
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.errors import BusinessError, NotFoundError
from app.models import ORDER_TRANSITIONS, Order, OrderItem, OrderStatus, Product, Role, User
from app.schemas import OrderItemIn

CODE_ALPHABET = string.ascii_uppercase + string.digits


def _new_code() -> str:
    return "SA" + datetime.now(timezone.utc).strftime("%y%m%d") + "-" + "".join(secrets.choice(CODE_ALPHABET) for _ in range(6))


def _lock_products(db: Session, ids: list[int]) -> dict[int, Product]:
    """SELECT ... FOR UPDATE, always in id order so two checkouts cannot deadlock."""
    stmt = select(Product).where(Product.id.in_(ids)).order_by(Product.id).with_for_update()
    return {p.id: p for p in db.scalars(stmt)}


def place_order(db: Session, user: User, items: list[OrderItemIn]) -> Order:
    quantities: dict[int, int] = defaultdict(int)
    for item in items:
        quantities[item.product_id] += item.quantity

    try:
        products = _lock_products(db, sorted(quantities))
        order = Order(code=_new_code(), user_id=user.id, status=OrderStatus.PENDING.value, total=0)
        for product_id, qty in sorted(quantities.items()):
            product = products.get(product_id)
            if product is None or not product.is_active:
                raise BusinessError(f"Sản phẩm #{product_id} không còn bán")
            if product.stock < qty:
                raise BusinessError(f"Không đủ hàng: {product.name} (còn {product.stock})")
            product.stock -= qty
            line_total = product.price * qty
            order.total += line_total
            order.items.append(
                OrderItem(
                    product_id=product.id,
                    product_name=product.name,
                    sku=product.sku,
                    unit_price=product.price,
                    quantity=qty,
                    line_total=line_total,
                )
            )
        db.add(order)
        db.commit()
    except Exception:
        db.rollback()
        raise
    return get_order(db, user, order.code)


def _base_query():
    return select(Order).options(selectinload(Order.items))


def get_order(db: Session, user: User, code: str) -> Order:
    stmt = _base_query().where(Order.code == code)
    if user.role != Role.ADMIN.value:
        # Someone else's order looks exactly like a missing one: no way to probe codes.
        stmt = stmt.where(Order.user_id == user.id)
    order = db.scalar(stmt)
    if order is None:
        raise NotFoundError("Không tìm thấy đơn hàng")
    return order


def list_orders(db: Session, user: User, limit: int = 50) -> list[Order]:
    stmt = _base_query().order_by(Order.created_at.desc(), Order.id.desc()).limit(limit)
    if user.role != Role.ADMIN.value:
        stmt = stmt.where(Order.user_id == user.id)
    return list(db.scalars(stmt))


def change_status(db: Session, user: User, code: str, new_status: OrderStatus) -> Order:
    order = get_order(db, user, code)
    current = OrderStatus(order.status)
    if new_status not in ORDER_TRANSITIONS[current]:
        raise BusinessError(f"Không thể chuyển đơn từ '{current.value}' sang '{new_status.value}'")
    try:
        if new_status is OrderStatus.CANCELLED:
            products = _lock_products(db, sorted({i.product_id for i in order.items}))
            for item in order.items:
                products[item.product_id].stock += item.quantity
        order.status = new_status.value
        db.commit()
    except Exception:
        db.rollback()
        raise
    return get_order(db, user, code)


def cancel_order(db: Session, user: User, code: str) -> Order:
    order = get_order(db, user, code)
    if user.role != Role.ADMIN.value and order.status != OrderStatus.PENDING.value:
        raise BusinessError("Chỉ huỷ được đơn đang chờ xử lý")
    return change_status(db, user, code, OrderStatus.CANCELLED)
