"""OOP szolgáltatásréteg a készletkezelés koordinálására."""

import logging
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.models import Product
from backend.rules import evaluate_replenishment
from backend.schemas import (
    ProductCreate,
    ProductResponse,
    ProductUpdate,
    ReplenishmentEvaluation,
    SummaryResponse,
)

logger = logging.getLogger(__name__)


class InventoryService:
    """Készletkezelési és riportkészítési szolgáltatás."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def _to_response(self, product: Product) -> ProductResponse:
        eval_dict = evaluate_replenishment(
            quantity=product.quantity,
            daily_usage=product.daily_usage,
            lead_time_days=product.lead_time_days,
            safety_stock=product.safety_stock,
            unit_price=product.unit_price,
        )
        return ProductResponse(
            id=product.id,
            sku=product.sku,
            name=product.name,
            category=product.category,
            quantity=product.quantity,
            daily_usage=product.daily_usage,
            lead_time_days=product.lead_time_days,
            safety_stock=product.safety_stock,
            unit_price=product.unit_price,
            updated_at=product.updated_at,
            evaluation=ReplenishmentEvaluation(**eval_dict),
        )

    def list_products(
        self, category: str | None = None, status: str | None = None
    ) -> list[ProductResponse]:
        query = self.db.query(Product)
        if category:
            query = query.filter(Product.category == category)
        products = query.order_by(Product.id.asc()).all()
        responses = [self._to_response(p) for p in products]
        if status:
            responses = [r for r in responses if r.evaluation.status == status.upper()]
        return responses

    def get_product(self, product_id: int) -> ProductResponse | None:
        product = self.db.query(Product).filter(Product.id == product_id).first()
        if not product:
            return None
        return self._to_response(product)

    def create_product(self, payload: ProductCreate) -> ProductResponse:
        product = Product(**payload.model_dump())
        self.db.add(product)
        try:
            self.db.commit()
            self.db.refresh(product)
            logger.info("Új termék létrehozva: SKU=%s", product.sku)
        except IntegrityError:
            self.db.rollback()
            logger.warning("Duplikált SKU kísérlet: %s", payload.sku)
            raise
        return self._to_response(product)

    def update_product(
        self, product_id: int, payload: ProductUpdate
    ) -> ProductResponse | None:
        product = self.db.query(Product).filter(Product.id == product_id).first()
        if not product:
            return None
        for key, value in payload.model_dump(exclude_unset=True).items():
            setattr(product, key, value)
        self.db.commit()
        self.db.refresh(product)
        logger.info("Termék frissítve: ID=%s, SKU=%s", product.id, product.sku)
        return self._to_response(product)

    def delete_product(self, product_id: int) -> bool:
        product = self.db.query(Product).filter(Product.id == product_id).first()
        if not product:
            return False
        self.db.delete(product)
        self.db.commit()
        logger.info("Termék törölve: ID=%s", product_id)
        return True

    def get_summary(self) -> SummaryResponse:
        items = self.list_products()
        return SummaryResponse(
            total_products=len(items),
            total_inventory_value=round(sum(i.quantity * i.unit_price for i in items), 2),
            critical_count=sum(1 for i in items if i.evaluation.status == "CRITICAL"),
            reorder_count=sum(1 for i in items if i.evaluation.status == "REORDER"),
            ok_count=sum(1 for i in items if i.evaluation.status == "OK"),
            total_recommended_order_cost=round(
                sum(i.evaluation.estimated_order_cost for i in items), 2
            ),
        )