import pytest

from app.rules.economy import calculate_market_price_wen


def test_market_quote_is_base_price_at_neutral_supply_demand_and_region():
    assert calculate_market_price_wen(
        base_price_wen=10_000, supply_index=50, demand_index=50,
    ) == 10_000


def test_market_quote_increases_with_demand_and_decreases_with_supply():
    high_demand = calculate_market_price_wen(
        base_price_wen=10_000, supply_index=20, demand_index=80,
    )
    high_supply = calculate_market_price_wen(
        base_price_wen=10_000, supply_index=80, demand_index=20,
    )
    assert high_demand == 16_000
    assert high_supply == 5_000


def test_market_quote_applies_regional_index_and_caps_extremes():
    assert calculate_market_price_wen(
        base_price_wen=10_000, supply_index=50, demand_index=50,
        regional_price_index_percent=150,
    ) == 15_000
    assert calculate_market_price_wen(
        base_price_wen=10_000, supply_index=0, demand_index=100,
        regional_price_index_percent=150,
    ) == 20_000
    assert calculate_market_price_wen(
        base_price_wen=10_000, supply_index=100, demand_index=0,
        regional_price_index_percent=50,
    ) == 5_000


def test_market_quote_rounds_up_to_whole_wen():
    assert calculate_market_price_wen(
        base_price_wen=101, supply_index=50, demand_index=51,
    ) == 103


@pytest.mark.parametrize(
    "kwargs",
    [
        {"base_price_wen": True, "supply_index": 50, "demand_index": 50},
        {"base_price_wen": 0, "supply_index": 50, "demand_index": 50},
        {"base_price_wen": 100, "supply_index": -1, "demand_index": 50},
        {"base_price_wen": 100, "supply_index": 50, "demand_index": 101},
        {"base_price_wen": 100, "supply_index": 50, "demand_index": 50, "regional_price_index_percent": 151},
    ],
)
def test_market_quote_rejects_invalid_inputs(kwargs):
    with pytest.raises(ValueError):
        calculate_market_price_wen(**kwargs)


from app.rules.economy import calculate_barter_value_delta_wen


def test_barter_value_delta_compares_explicit_item_valuations():
    assert calculate_barter_value_delta_wen(
        offered_values_wen=[4_000, 3_000],
        requested_values_wen=[5_000],
    ) == 2_000
    assert calculate_barter_value_delta_wen(
        offered_values_wen=[2_500],
        requested_values_wen=[1_000, 1_500],
    ) == 0
    assert calculate_barter_value_delta_wen(
        offered_values_wen=[1_000],
        requested_values_wen=[3_000],
    ) == -2_000


@pytest.mark.parametrize(
    "offered,requested",
    [
        ([], [100]),
        ([100], []),
        ([True], [100]),
        ([100], [0]),
        ([1.5], [100]),
    ],
)
def test_barter_value_delta_rejects_missing_or_invalid_valuations(offered, requested):
    with pytest.raises(ValueError):
        calculate_barter_value_delta_wen(
            offered_values_wen=offered, requested_values_wen=requested,
        )
