"""Deterministic market price reference calculations.

The quote is advisory: negotiated trade settlement still requires explicit
agreement from both parties and a caller-supplied amount.
"""

from decimal import Decimal, ROUND_CEILING


def calculate_market_price_wen(
    *,
    base_price_wen: int,
    supply_index: int,
    demand_index: int,
    regional_price_index_percent: int = 100,
) -> int:
    """Calculate a reference quote from base value, supply, demand, and region.

    Supply and demand indices range from 0 (none) to 100 (very high).
    The demand/supply pressure factor is 100 + demand - supply percent.
    Regional index ranges from 50% to 150%. The combined multiplier is
    clamped to 50%-200% of base value, then rounded upward to whole wen.
    """
    for name, value in (
        ("base_price_wen", base_price_wen),
        ("supply_index", supply_index),
        ("demand_index", demand_index),
        ("regional_price_index_percent", regional_price_index_percent),
    ):
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValueError(f"{name} must be an integer")
    if base_price_wen <= 0:
        raise ValueError("base_price_wen must be positive")
    if not 0 <= supply_index <= 100:
        raise ValueError("supply_index must be from 0 to 100")
    if not 0 <= demand_index <= 100:
        raise ValueError("demand_index must be from 0 to 100")
    if not 50 <= regional_price_index_percent <= 150:
        raise ValueError("regional price index must be from 50 to 150 percent")

    pressure_percent = 100 + demand_index - supply_index
    combined_percent = Decimal(pressure_percent) * Decimal(regional_price_index_percent) / Decimal(100)
    bounded_percent = min(Decimal(200), max(Decimal(50), combined_percent))
    quote = Decimal(base_price_wen) * bounded_percent / Decimal(100)
    return max(1, int(quote.to_integral_value(rounding=ROUND_CEILING)))


def calculate_barter_value_delta_wen(
    *,
    offered_values_wen: list[int],
    requested_values_wen: list[int],
) -> int:
    """Compare explicit item values; positive means the offer side gives more.

    This reports only the arithmetic difference. It does not decide whether
    either party accepts the exchange or add an inferred balancing payment.
    """
    for name, values in (
        ("offered_values_wen", offered_values_wen),
        ("requested_values_wen", requested_values_wen),
    ):
        if not isinstance(values, list) or not values:
            raise ValueError(f"{name} must be a non-empty list")
        if any(
            isinstance(value, bool) or not isinstance(value, int) or value <= 0
            for value in values
        ):
            raise ValueError(f"{name} must contain positive integer values")
    return sum(offered_values_wen) - sum(requested_values_wen)


__all__ = ["calculate_market_price_wen", "calculate_barter_value_delta_wen"]
