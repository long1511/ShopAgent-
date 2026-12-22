from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_admin
from app.db import get_db
from app.models import OrderStatus, User
from app.schemas import OrderIn, OrderOut, OrderStatusIn
from app.services import orders

router = APIRouter(prefix="/api", tags=["orders"])


@router.post("/orders", response_model=OrderOut, status_code=status.HTTP_201_CREATED)
def place(data: OrderIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return orders.place_order(db, user, data.items)


@router.get("/orders", response_model=list[OrderOut])
def my_orders(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return orders.list_orders(db, user)


@router.get("/orders/{code}", response_model=OrderOut)
def detail(code: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return orders.get_order(db, user, code)


@router.post("/orders/{code}/cancel", response_model=OrderOut)
def cancel(code: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return orders.cancel_order(db, user, code)


@router.patch("/admin/orders/{code}/status", response_model=OrderOut)
def set_status(code: str, data: OrderStatusIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    return orders.change_status(db, admin, code, OrderStatus(data.status))
