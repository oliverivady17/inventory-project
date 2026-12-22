"""Adatbázis backup és visszaállítás SQLAlchemy segítségével."""

import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.database import Base
from backend.models import Product
from backend.rules import evaluate_replenishment

logger = logging.getLogger(__name__)


def _serialize_product(p: Product) -> dict[str, Any]:
    return {
        "id": p.id,
        "sku": p.sku,
        "name": p.name,
        "category": p.category,
        "quantity": p.quantity,
        "daily_usage": p.daily_usage,
        "lead_time_days": p.lead_time_days,
        "safety_stock": p.safety_stock,
        "unit_price": p.unit_price,
        "updated_at": p.updated_at.isoformat() if p.updated_at else None,
    }


def create_backup(db_url: str, output_dir: str = "backups", source_id: str = "local") -> Path:
    """Exportálja a teljes terméklistát egy időbélyegzett JSON fájlba."""
    connect_args = {"check_same_thread": False} if db_url.startswith("sqlite") else {}
    engine = create_engine(db_url, connect_args=connect_args)
    SessionLocal = sessionmaker(bind=engine)

    backup_dir = Path(output_dir)
    backup_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    backup_path = backup_dir / f"backup_{source_id}_{timestamp}.json"

    try:
        with SessionLocal() as session:
            products = session.query(Product).order_by(Product.id.asc()).all()
            payload = {
                "source_id": source_id,
                "created_at": datetime.now(timezone.utc).isoformat(),
                "record_count": len(products),
                "products": [_serialize_product(p) for p in products],
            }
    finally:
        engine.dispose()

    backup_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    logger.info("Backup elkészült: %s (%d rekord)", backup_path, payload["record_count"])
    return backup_path


def restore_and_verify(backup_path: str | Path, target_db_url: str) -> dict[str, Any]:
    """Visszaállítja a backupot egy üres céladatbázisba és ellenőrzi az adatokat."""
    path = Path(backup_path)
    if not path.exists():
        raise FileNotFoundError(f"A backup fájl nem található: {path}")

    data = json.loads(path.read_text(encoding="utf-8"))
    if "products" not in data or not isinstance(data["products"], list):
        raise ValueError("Érvénytelen backup formátum: hiányzik a 'products' lista.")

    connect_args = {"check_same_thread": False} if target_db_url.startswith("sqlite") else {}
    engine = create_engine(target_db_url, connect_args=connect_args)
    SessionLocal = sessionmaker(bind=engine)

    try:
        Base.metadata.create_all(bind=engine)
        with SessionLocal() as session:
            for item in data["products"]:
                updated_at = (
                    datetime.fromisoformat(item["updated_at"])
                    if item.get("updated_at")
                    else datetime.now(timezone.utc)
                )
                product = Product(
                    id=item["id"],
                    sku=item["sku"],
                    name=item["name"],
                    category=item["category"],
                    quantity=item["quantity"],
                    daily_usage=item["daily_usage"],
                    lead_time_days=item["lead_time_days"],
                    safety_stock=item["safety_stock"],
                    unit_price=item["unit_price"],
                    updated_at=updated_at,
                )
                session.merge(product)
            session.commit()

            # Ellenőrzés: rekordszám és az üzleti szabály lefuttatása
            restored = session.query(Product).order_by(Product.id.asc()).all()
            if len(restored) != len(data["products"]):
                raise RuntimeError("Hiba a visszaállításnál: nem egyezik a rekordszám.")

            for p in restored:
                evaluate_replenishment(
                    quantity=p.quantity,
                    daily_usage=p.daily_usage,
                    lead_time_days=p.lead_time_days,
                    safety_stock=p.safety_stock,
                    unit_price=p.unit_price,
                )
    finally:
        engine.dispose()

    logger.info("Backup sikeresen visszaállítva és ellenőrizve: %d rekord", len(data["products"]))
    return {"restored_count": len(data["products"]), "backup_file": str(path)}