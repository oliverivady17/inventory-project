"""SQLAlchemy ORM adatbázis modellek."""

from datetime import datetime, timezone
from sqlalchemy import Column, DateTime, Float, Integer, String
from backend.database import Base


class Product(Base):
    """Készleten lévő termék ORM modellje."""

    __tablename__ = "products"

    id = Column(Integer, primary_key=True, index=True)
    sku = Column(String(50), unique=True, index=True, nullable=False)
    name = Column(String(120), nullable=False)
    category = Column(String(60), nullable=False, index=True)
    quantity = Column(Integer, nullable=False, default=0)
    daily_usage = Column(Float, nullable=False, default=0.0)
    lead_time_days = Column(Integer, nullable=False, default=1)
    safety_stock = Column(Integer, nullable=False, default=0)
    unit_price = Column(Float, nullable=False, default=0.0)
    updated_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )