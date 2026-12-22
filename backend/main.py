"""FastAPI backend végpontok."""

import logging
from contextlib import asynccontextmanager
from fastapi import Depends, FastAPI, HTTPException, Query, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.database import Base, engine, get_db
from backend.schemas import (
    ProductCreate,
    ProductResponse,
    ProductUpdate,
    SummaryResponse,
)
from backend.services import InventoryService

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    logger.info("Adatbázis sémák inicializálva.")
    yield


app = FastAPI(
    title="Smart Inventory & Replenishment API",
    version="1.0.0",
    lifespan=lifespan,
)


@app.get("/health", tags=["Infrastructure"])
def health_check() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/products", response_model=list[ProductResponse], tags=["Products"])
def list_products(
    category: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
) -> list[ProductResponse]:
    service = InventoryService(db)
    return service.list_products(category=category, status=status_filter)


@app.get("/api/products/{product_id}", response_model=ProductResponse, tags=["Products"])
def get_product(
    product_id: int, db: Session = Depends(get_db)
) -> ProductResponse:
    service = InventoryService(db)
    product = service.get_product(product_id)
    if not product:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Nem található termék ezzel az ID-val: {product_id}",
        )
    return product


@app.post(
    "/api/products",
    response_model=ProductResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Products"],
)
def create_product(
    payload: ProductCreate, db: Session = Depends(get_db)
) -> ProductResponse:
    service = InventoryService(db)
    try:
        return service.create_product(payload)
    except IntegrityError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Már létezik termék ezzel az SKU-val: {payload.sku}",
        )


@app.patch(
    "/api/products/{product_id}",
    response_model=ProductResponse,
    tags=["Products"],
)
def update_product(
    product_id: int, payload: ProductUpdate, db: Session = Depends(get_db)
) -> ProductResponse:
    service = InventoryService(db)
    updated = service.update_product(product_id, payload)
    if not updated:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Nem található termék ezzel az ID-val: {product_id}",
        )
    return updated


@app.delete(
    "/api/products/{product_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["Products"],
)
def delete_product(product_id: int, db: Session = Depends(get_db)) -> None:
    service = InventoryService(db)
    if not service.delete_product(product_id):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Nem található termék ezzel az ID-val: {product_id}",
        )


@app.get("/api/summary", response_model=SummaryResponse, tags=["Analytics"])
def get_summary(db: Session = Depends(get_db)) -> SummaryResponse:
    service = InventoryService(db)
    return service.get_summary()