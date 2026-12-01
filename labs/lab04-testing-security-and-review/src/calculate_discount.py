"""Capped monetary discount calculator for AI TDD & boundary-test exercises."""

from __future__ import annotations

import math


def calculate_discount(
    amount: float,
    percent: float,
    max_cap: float,
    min_order: float,
    vip_bonus_percent: float = 0,
) -> float:
    """Compute a capped discount, including an optional VIP percentage bonus."""
    values = (amount, percent, max_cap, min_order, vip_bonus_percent)
    if any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) for v in values):
        raise TypeError("All inputs must be finite numbers")

    if amount < 0 or percent < 0 or max_cap < 0 or min_order < 0 or vip_bonus_percent < 0:
        raise ValueError("Inputs cannot be negative")

    if percent > 100:
        raise ValueError("Percent cannot exceed 100")

    if vip_bonus_percent > 100:
        raise ValueError("VIP bonus percent cannot exceed 100")

    if amount < min_order:
        return 0.0

    raw_discount = (amount * (percent + vip_bonus_percent)) / 100.0
    final_discount = min(raw_discount, max_cap, amount)
    return round(final_discount, 2)


def calculate_flash_sale_price(price: float, discount_percent: float) -> float:
    """Compute final payable price for a flash sale (e.g., 100 with 20% off -> 80.0)."""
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
    return round(price * (1.0 - discount_percent / 100.0), 2)
