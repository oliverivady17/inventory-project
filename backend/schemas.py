"""Pydantic request és response sémák validációhoz."""

from datetime import datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field


class ProductBase(BaseModel):
    sku: str = Field(..., min_length=2, max_length=50)
    name: str = Field(..., min_length=2, max_length=120)
    category: str = Field(..., min_length=2, max_length=60)
    quantity: int = Field(..., ge=0)
    daily_usage: float = Field(..., ge=0.0)
    lead_time_days: int = Field(..., ge=0)
    safety_stock: int = Field(..., ge=0)
    unit_price: float = Field(..., ge=0.0)


class ProductCreate(ProductBase):
    pass


class ProductUpdate(BaseModel):
    quantity: int | None = Field(default=None, ge=0)
    daily_usage: float | None = Field(default=None, ge=0.0)
    lead_time_days: int | None = Field(default=None, ge=0)
    safety_stock: int | None = Field(default=None, ge=0)
    unit_price: float | None = Field(default=None, ge=0.0)


class ReplenishmentEvaluation(BaseModel):
    reorder_point: int
    days_of_supply: float | None
    recommended_order_qty: int
    status: Literal["CRITICAL", "REORDER", "OK"]
    estimated_order_cost: float


class ProductResponse(ProductBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    updated_at: datetime
    evaluation: ReplenishmentEvaluation


class SummaryResponse(BaseModel):
    total_products: int
    total_inventory_value: float
    critical_count: int
    reorder_count: int
    ok_count: int
    total_recommended_order_cost: float