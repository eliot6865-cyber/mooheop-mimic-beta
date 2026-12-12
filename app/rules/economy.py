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
    combined_percent = pressure_percent * regional_price_index_percent / 100
    bounded_percent = min(200, max(50, combined_percent))
    quote = Decimal(base_price_wen) * Decimal(str(bounded_percent)) / Decimal(100)
    return max(1, int(quote.to_integral_value(rounding=ROUND_CEILING)))


__all__ = ["calculate_market_price_wen"]
