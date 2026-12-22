from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.api.deps import require_admin
from app.db import get_db
from app.schemas import CategoryOut, ProductIn, ProductOut, ProductPage, ProductSort, ProductUpdate
from app.services import catalog

router = APIRouter(prefix="/api", tags=["catalog"])


@router.get("/categories", response_model=list[CategoryOut])
def categories(db: Session = Depends(get_db)):
    return catalog.list_categories(db)


@router.get("/products", response_model=ProductPage)
def products(
    q: str | None = Query(default=None, max_length=100),
    category_id: int | None = None,
    min_price: int | None = Query(default=None, ge=0),
    max_price: int | None = Query(default=None, ge=0),
    in_stock: bool = False,
    sort: ProductSort = "newest",
    page: int = Query(default=1, ge=1),
    size: int = Query(default=12, ge=1, le=50),
    db: Session = Depends(get_db),
):
    items, total = catalog.search_products(
        db,
        q=q,
        category_id=category_id,
        min_price=min_price,
        max_price=max_price,
        in_stock=in_stock,
        sort=sort,
        page=page,
        size=size,
    )
    return ProductPage(items=items, total=total, page=page, size=size)


@router.get("/products/{product_id}", response_model=ProductOut)
def product(product_id: int, db: Session = Depends(get_db)):
    return catalog.get_product(db, product_id)


@router.post("/admin/products", response_model=ProductOut, status_code=status.HTTP_201_CREATED, dependencies=[Depends(require_admin)])
def create(data: ProductIn, db: Session = Depends(get_db)):
    return catalog.create_product(db, data)


@router.patch("/admin/products/{product_id}", response_model=ProductOut, dependencies=[Depends(require_admin)])
def update(product_id: int, data: ProductUpdate, db: Session = Depends(get_db)):
    return catalog.update_product(db, product_id, data)


@router.delete("/admin/products/{product_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(require_admin)])
def archive(product_id: int, db: Session = Depends(get_db)):
    catalog.archive_product(db, product_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
