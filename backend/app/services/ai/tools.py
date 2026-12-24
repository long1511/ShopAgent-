"""Tools the assistant may call. Every tool runs with the caller's permissions."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel, Field, ValidationError
from sqlalchemy.orm import Session

from app.core.errors import BusinessError
from app.models import User
from app.services import catalog, orders
from app.services.ai.knowledge import get_knowledge_base


class SearchArgs(BaseModel):
    query: str = Field(default="", max_length=200)
    max_price: int | None = Field(default=None, ge=0)
    limit: int = Field(default=3, ge=1, le=5)


class ProductArgs(BaseModel):
    product_id: int


class StockArgs(BaseModel):
    query: str = Field(min_length=1, max_length=200)


class KnowledgeArgs(BaseModel):
    query: str = Field(min_length=2, max_length=300)


class OrderArgs(BaseModel):
    order_code: str = Field(min_length=4, max_length=32)


def _product_summary(p) -> dict[str, Any]:
    return {"id": p.id, "name": p.name, "sku": p.sku, "price": p.price, "stock": p.stock, "category": p.category.name}


def _search(db: Session, user: User, args: SearchArgs) -> dict[str, Any]:
    items, _ = catalog.search_products(db, q=args.query or None, max_price=args.max_price, size=args.limit)
    if not items and args.query:
        # Fall back to keyword-by-keyword search so "áo khoác nam" still finds "Áo khoác".
        seen: dict[int, Any] = {}
        for word in args.query.split():
            if len(word) < 3:
                continue
            found, _ = catalog.search_products(db, q=word, max_price=args.max_price, size=args.limit)
            for p in found:
                seen.setdefault(p.id, p)
        items = list(seen.values())[: args.limit]
    return {"products": [_product_summary(p) for p in items]}


def _get_product(db: Session, user: User, args: ProductArgs) -> dict[str, Any]:
    p = catalog.get_product(db, args.product_id)
    return {"products": [_product_summary(p) | {"description": p.description[:500]}]}


def _check_stock(db: Session, user: User, args: StockArgs) -> dict[str, Any]:
    return _search(db, user, SearchArgs(query=args.query, limit=5))


def _order_status(db: Session, user: User, args: OrderArgs) -> dict[str, Any]:
    order = orders.get_order(db, user, args.order_code.strip().upper())
    return {
        "order": {
            "code": order.code,
            "status": order.status,
            "total": order.total,
            "items": [{"name": i.product_name, "quantity": i.quantity} for i in order.items],
        }
    }


def _search_knowledge(db: Session, user: User, args: KnowledgeArgs) -> dict[str, Any]:
    hits = get_knowledge_base().search(args.query, k=3)
    return {"chunks": [{"source": c.source, "title": c.title, "text": c.text, "score": s} for c, s in hits]}


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    args_model: type[BaseModel]
    handler: Callable[[Session, User, Any], dict[str, Any]]

    def spec(self) -> dict[str, Any]:
        schema = self.args_model.model_json_schema()
        schema.pop("title", None)
        return {"type": "function", "function": {"name": self.name, "description": self.description, "parameters": schema}}


TOOLS: dict[str, Tool] = {
    t.name: t
    for t in [
        Tool("search_products", "Tìm sản phẩm đang bán theo từ khoá, có thể giới hạn giá tối đa (VND).", SearchArgs, _search),
        Tool("get_product", "Xem chi tiết một sản phẩm theo id.", ProductArgs, _get_product),
        Tool("check_stock", "Kiểm tra tồn kho các sản phẩm khớp từ khoá.", StockArgs, _check_stock),
        Tool(
            "search_knowledge",
            "Tìm trong tài liệu chính sách cửa hàng (đổi trả, bảo hành, giao hàng, thanh toán). Trả về đoạn văn kèm nguồn.",
            KnowledgeArgs,
            _search_knowledge,
        ),
        Tool("get_order_status", "Tra trạng thái một đơn hàng của chính người dùng theo mã đơn.", OrderArgs, _order_status),
    ]
}


def run_tool(db: Session, user: User, name: str, arguments: dict[str, Any]) -> tuple[dict[str, Any], bool]:
    """Execute a tool call. Errors are returned to the model as data, never raised."""
    tool = TOOLS.get(name)
    if tool is None:
        return {"error": f"Công cụ '{name}' không tồn tại"}, False
    try:
        args = tool.args_model.model_validate(arguments)
        return tool.handler(db, user, args), True
    except ValidationError as exc:
        return {"error": f"Tham số không hợp lệ: {exc.errors()[0]['msg']}"}, False
    except BusinessError as exc:
        return {"error": exc.message}, False
