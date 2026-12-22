from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

EMAIL_PATTERN = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# --- Auth -------------------------------------------------------------------
class RegisterIn(BaseModel):
    email: str = Field(pattern=EMAIL_PATTERN, max_length=255)
    # bcrypt only uses the first 72 bytes, so longer passwords are rejected.
    password: str = Field(min_length=8, max_length=72)
    full_name: str = Field(min_length=1, max_length=120)


class LoginIn(BaseModel):
    email: str
    password: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserOut(ORMModel):
    id: int
    email: str
    full_name: str
    role: str


# --- Catalog ----------------------------------------------------------------
class CategoryOut(ORMModel):
    id: int
    name: str
    slug: str


class ProductIn(BaseModel):
    sku: str = Field(pattern=r"^[A-Z0-9-]{3,64}$")
    name: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=5000)
    image_url: str | None = Field(default=None, max_length=500)
    image_alt: str | None = Field(default=None, max_length=200)
    price: int = Field(ge=0)
    stock: int = Field(ge=0)
    category_id: int


class ProductUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=5000)
    image_url: str | None = Field(default=None, max_length=500)
    image_alt: str | None = Field(default=None, max_length=200)
    price: int | None = Field(default=None, ge=0)
    stock: int | None = Field(default=None, ge=0)
    category_id: int | None = None
    is_active: bool | None = None


class ProductOut(ORMModel):
    id: int
    sku: str
    name: str
    description: str
    image_url: str | None
    image_alt: str | None
    price: int
    stock: int
    is_active: bool
    category: CategoryOut


class ProductPage(BaseModel):
    items: list[ProductOut]
    total: int
    page: int
    size: int


ProductSort = Literal["newest", "price_asc", "price_desc", "name"]


# --- Orders -----------------------------------------------------------------
class OrderItemIn(BaseModel):
    product_id: int
    quantity: int = Field(ge=1, le=100)


class OrderIn(BaseModel):
    items: list[OrderItemIn] = Field(min_length=1, max_length=50)


class OrderItemOut(ORMModel):
    product_id: int
    product_name: str
    sku: str
    unit_price: int
    quantity: int
    line_total: int


class OrderOut(ORMModel):
    code: str
    status: str
    total: int
    created_at: datetime
    items: list[OrderItemOut]


class OrderStatusIn(BaseModel):
    status: Literal["pending", "paid", "shipped", "cancelled"]


# --- AI ---------------------------------------------------------------------
class ChatTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=2000)


class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=1000)
    history: list[ChatTurn] = Field(default_factory=list, max_length=10)


class ToolCallOut(BaseModel):
    name: str
    arguments: dict
    ok: bool


class ChatOut(BaseModel):
    answer: str
    tool_calls: list[ToolCallOut]
    steps: int


class ProductContentOut(BaseModel):
    description: str
    image_alt: str
    applied: bool


class AgentRunOut(ORMModel):
    id: int
    user_id: int
    question: str
    answer: str
    tool_calls: str
    steps: int
    provider: str
    created_at: datetime
