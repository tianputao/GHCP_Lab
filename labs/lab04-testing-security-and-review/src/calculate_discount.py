"""Capped monetary discount calculator for AI TDD & boundary-test exercises."""

from __future__ import annotations

import math


def calculate_discount(
    amount: float,
    percent: float,
    max_cap: float,
    min_order: float,
) -> float:
    """Compute a capped monetary discount with a minimum order threshold."""
    values = (amount, percent, max_cap, min_order)
    if any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) for v in values):
        raise TypeError("All inputs must be finite numbers")

    if amount < 0 or percent < 0 or max_cap < 0 or min_order < 0:
        raise ValueError("Inputs cannot be negative")

    if percent > 100:
        raise ValueError("Percent cannot exceed 100")

    if amount < min_order:
        return 0.0

    raw_discount = (amount * percent) / 100.0
    final_discount = min(raw_discount, max_cap, amount)
    return round(final_discount, 2)


def calculate_flash_sale_price(price: float, discount_percent: float) -> float:
    """INTENTIONAL BUG for Lab 04 Task 1 (tautological test demo).

    Should compute `price * (1 - discount_percent / 100)` (e.g., 100 with 20% off -> 80.0),
    but accidentally adds the discount instead of subtracting it (returning 120.0)!
    Because `tests/test_discount.py` starts with a tautological test, pytest still passes!
    """
    if (
        isinstance(price, bool)
        or isinstance(discount_percent, bool)
        or not isinstance(price, (int, float))
        or not isinstance(discount_percent, (int, float))
        or not math.isfinite(price)
        or not math.isfinite(discount_percent)
    ):
        raise TypeError("price and discount_percent must be finite numbers")
    if price < 0 or discount_percent < 0 or discount_percent > 100:
        raise ValueError("price must be >= 0 and discount_percent must be between 0 and 100")
    return round(price * (1.0 + discount_percent / 100.0), 2)
