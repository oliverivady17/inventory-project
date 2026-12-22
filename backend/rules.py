"""Funkcionális (pure) üzleti szabályok az utánpótlás-tervezéshez."""

import math


def calculate_reorder_point(
    daily_usage: float, lead_time_days: int, safety_stock: int
) -> int:
    """Kiszámolja az újrarendelési pontot (ROP).

    Képlet: ceil(daily_usage * lead_time_days) + safety_stock.
    """
    if daily_usage < 0 or lead_time_days < 0 or safety_stock < 0:
        raise ValueError("A bemeneti értékek nem lehetnek negatívak.")
    return math.ceil(daily_usage * lead_time_days) + safety_stock


def calculate_days_of_supply(quantity: int, daily_usage: float) -> float | None:
    """Kiszámolja, hány napra elegendő a jelenlegi készlet.

    Ha daily_usage == 0, None-t ad vissza (nincs fogyás / végtelen nap).
    """
    if quantity < 0 or daily_usage < 0:
        raise ValueError("A mennyiség és a napi fogyás nem lehet negatív.")
    if daily_usage == 0:
        return None
    return round(quantity / daily_usage, 1)


def evaluate_replenishment(
    quantity: int,
    daily_usage: float,
    lead_time_days: int,
    safety_stock: int,
    unit_price: float,
) -> dict:
    """Tiszta függvény: kiértékeli egy termék utánpótlási szükségletét.

    Döntési szabály:
    - CRITICAL: ha quantity <= safety_stock
    - REORDER: ha safety_stock < quantity <= reorder_point
    - OK: ha quantity > reorder_point

    Javasolt rendelési mennyiség:
    - Legalább 30 napos célkészletig (vagy legalább a ROP + safety_stock szintig) töltjük fel.
    """
    if unit_price < 0:
        raise ValueError("Az egységár nem lehet negatív.")

    rop = calculate_reorder_point(daily_usage, lead_time_days, safety_stock)
    days_of_supply = calculate_days_of_supply(quantity, daily_usage)

    if quantity <= safety_stock:
        status = "CRITICAL"
    elif quantity <= rop:
        status = "REORDER"
    else:
        status = "OK"

    if status == "OK":
        recommended_qty = 0
    else:
        target_level = max(rop + safety_stock, math.ceil(daily_usage * 30))
        recommended_qty = max(0, target_level - quantity)

    return {
        "reorder_point": rop,
        "days_of_supply": days_of_supply,
        "recommended_order_qty": recommended_qty,
        "status": status,
        "estimated_order_cost": round(recommended_qty * unit_price, 2),
    }