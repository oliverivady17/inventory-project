"""Egyesített pytest tesztkészlet: unit és API integrációs tesztek."""

import os
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.database import Base, get_db
from backend.main import app
from backend.rules import (
    calculate_days_of_supply,
    calculate_reorder_point,
    evaluate_replenishment,
)

# Izolált tesztadatbázis beállítása az integrációs teszthez
TEST_DB_URL = "sqlite:///./test_inventory.db"
test_engine = create_engine(TEST_DB_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture()
def client():
    """Tiszta tesztadatbázist és FastAPI TestClientet biztosít minden teszthez."""
    Base.metadata.drop_all(bind=test_engine)
    Base.metadata.create_all(bind=test_engine)
    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=test_engine)
    test_engine.dispose()
    if os.path.exists("test_inventory.db"):
        os.remove("test_inventory.db")


# -------------------------------------------------------------------------
# 1. UNIT TESZT (parametrize) – Normál és határérték esetek
# -------------------------------------------------------------------------
@pytest.mark.parametrize(
    "quantity, daily_usage, lead_time_days, safety_stock, unit_price, expected_status, expected_rop",
    [
        # CRITICAL: quantity <= safety_stock
        (5, 2.0, 5, 10, 100.0, "CRITICAL", 20),
        (10, 2.0, 5, 10, 100.0, "CRITICAL", 20),  # határérték: pontosan safety_stock
        # REORDER: safety_stock < quantity <= reorder_point
        (11, 2.0, 5, 10, 100.0, "REORDER", 20),
        (20, 2.0, 5, 10, 100.0, "REORDER", 20),   # határérték: pontosan ROP
        # OK: quantity > reorder_point
        (21, 2.0, 5, 10, 100.0, "OK", 20),
        # Nulla fogyás eset
        (15, 0.0, 5, 10, 100.0, "OK", 10),
    ],
)
def test_evaluate_replenishment_cases(
    quantity,
    daily_usage,
    lead_time_days,
    safety_stock,
    unit_price,
    expected_status,
    expected_rop,
):
    result = evaluate_replenishment(
        quantity=quantity,
        daily_usage=daily_usage,
        lead_time_days=lead_time_days,
        safety_stock=safety_stock,
        unit_price=unit_price,
    )
    assert result["status"] == expected_status
    assert result["reorder_point"] == expected_rop
    if expected_status == "OK":
        assert result["recommended_order_qty"] == 0
        assert result["estimated_order_cost"] == 0.0


# -------------------------------------------------------------------------
# 2. UNIT TESZT – Hibás (negatív) bemenetek kezelése
# -------------------------------------------------------------------------
def test_rules_reject_negative_inputs():
    with pytest.raises(ValueError):
        calculate_reorder_point(daily_usage=-1.0, lead_time_days=5, safety_stock=10)

    with pytest.raises(ValueError):
        calculate_days_of_supply(quantity=-5, daily_usage=2.0)

    with pytest.raises(ValueError):
        evaluate_replenishment(
            quantity=10,
            daily_usage=1.0,
            lead_time_days=3,
            safety_stock=5,
            unit_price=-50.0,
        )


# -------------------------------------------------------------------------
# 3. UNIT TESZT – Nulla napi fogyás (days_of_supply is None)
# -------------------------------------------------------------------------
def test_days_of_supply_zero_usage():
    assert calculate_days_of_supply(quantity=50, daily_usage=0.0) is None
    assert calculate_days_of_supply(quantity=10, daily_usage=2.5) == 4.0


# -------------------------------------------------------------------------
# 4. API INTEGRÁCIÓS TESZT – Teljes ciklus (POST -> GET -> PATCH -> SUMMARY)
# -------------------------------------------------------------------------
def test_api_product_lifecycle_and_summary(client: TestClient):
    payload = {
        "sku": "SKU-TEST-01",
        "name": "Teszt USB Kábel",
        "category": "Kiegészítő",
        "quantity": 5,
        "daily_usage": 2.0,
        "lead_time_days": 5,
        "safety_stock": 10,
        "unit_price": 1000.0,
    }

    # Létrehozás (POST)
    create_resp = client.post("/api/products", json=payload)
    assert create_resp.status_code == 201
    created = create_resp.json()
    product_id = created["id"]
    assert created["sku"] == "SKU-TEST-01"
    assert created["evaluation"]["status"] == "CRITICAL"

    # Duplikált SKU elutasítása (409)
    dup_resp = client.post("/api/products", json=payload)
    assert dup_resp.status_code == 409

    # Lekérdezés (GET)
    get_resp = client.get(f"/api/products/{product_id}")
    assert get_resp.status_code == 200
    assert get_resp.json()["name"] == "Teszt USB Kábel"

    # Módosítás (PATCH) -> státusz átvált OK-ra
    patch_resp = client.patch(f"/api/products/{product_id}", json={"quantity": 50})
    assert patch_resp.status_code == 200
    assert patch_resp.json()["evaluation"]["status"] == "OK"

    # Összesítő ellenőrzése (GET /api/summary)
    summary_resp = client.get("/api/summary")
    assert summary_resp.status_code == 200
    summary = summary_resp.json()
    assert summary["total_products"] == 1
    assert summary["ok_count"] == 1
    assert summary["critical_count"] == 0