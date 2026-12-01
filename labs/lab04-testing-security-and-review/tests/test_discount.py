"""Lab 04 — Real vs Tautological Tests."""

from __future__ import annotations

import math

import pytest

from src.calculate_discount import calculate_discount, calculate_flash_sale_price


@pytest.mark.parametrize(
    ("discount_percent", "expected_price"),
    [(20, 80.0), (0, 100.0), (100, 0.0)],
)
def test_flash_sale_price(discount_percent: int, expected_price: float) -> None:
    assert calculate_flash_sale_price(100, discount_percent) == expected_price


def test_real_discount_contract() -> None:
    """REAL TEST: enforces min_order threshold, normal discount, max_cap, and error paths."""
    assert calculate_discount(40, 20, 50, 50) == 0.0
    assert calculate_discount(100, 15, 50, 50) == 15.0
    assert calculate_discount(500, 30, 50, 50) == 50.0
    with pytest.raises(ValueError):
        calculate_discount(100, 120, 50, 0)
    with pytest.raises(TypeError):
        calculate_discount(math.nan, 10, 50, 0)


def test_vip_bonus_adds_to_discount_and_respects_amount() -> None:
    assert calculate_discount(200, 10, 200, 0, 5) == 30.0
    assert calculate_discount(100, 80, 200, 0, 50) == 100.0


def test_vip_bonus_respects_max_cap() -> None:
    assert calculate_discount(200, 10, 25, 0, 5) == 25.0


def test_vip_bonus_does_not_bypass_minimum_order() -> None:
    assert calculate_discount(40, 10, 50, 50, 5) == 0.0


def test_invalid_vip_bonus_percent_raises() -> None:
    for bonus in (-1, 101):
        with pytest.raises(ValueError):
            calculate_discount(200, 10, 200, 0, bonus)
    for invalid_number in (math.nan, math.inf, True):
        with pytest.raises(TypeError):
            calculate_discount(200, 10, 200, 0, invalid_number)
