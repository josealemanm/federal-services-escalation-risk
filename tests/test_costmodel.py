"""The cost build-up, checked against arithmetic done by hand.

These are the tests that matter most. Every number this project publishes runs
through :func:`costmodel.build_up`, so if the rate stack is applied in the
wrong order or to the wrong base, every chart is wrong and nothing else here
would notice.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import costmodel as CM  # noqa: E402

RATES = CM.Rates(fringe=0.30, overhead=0.25, ga=0.12, fee=0.07, sub_handling=0.03)


def test_build_up_matches_hand_arithmetic():
    """One year, round numbers, every element checked separately."""
    y = CM.build_up(
        year=1, direct_labor=1_000_000.0, odc=50_000.0, subcontractor=200_000.0, rates=RATES
    )

    assert y.fringe == pytest.approx(300_000.0)              # 1,000,000 * 0.30
    assert y.overhead == pytest.approx(325_000.0)            # 1,300,000 * 0.25
    assert y.ga_base == pytest.approx(1_675_000.0)           # 1,300,000 + 325,000 + 50,000
    assert y.ga == pytest.approx(201_000.0)                  # 1,675,000 * 0.12
    assert y.sub_handling == pytest.approx(6_000.0)          # 200,000 * 0.03
    assert y.total_cost == pytest.approx(2_082_000.0)        # 1,675,000 + 201,000 + 206,000
    assert y.fee == pytest.approx(145_740.0)                 # 2,082,000 * 0.07
    assert y.price == pytest.approx(2_227_740.0)


def test_ga_base_excludes_subcontractor_cost():
    """The value-added base is the whole reason handling exists.

    Moving a dollar from ODC to subcontractor must change the G&A base, or the
    model is quietly charging full G&A on pass-through dollars.
    """
    as_odc = CM.build_up(1, 1_000_000.0, 250_000.0, 0.0, RATES)
    as_sub = CM.build_up(1, 1_000_000.0, 50_000.0, 200_000.0, RATES)

    assert as_odc.ga_base == pytest.approx(as_sub.ga_base + 200_000.0)
    assert as_odc.ga > as_sub.ga
    # Handling at 3% is cheaper than G&A at 12%, which is the point.
    assert as_sub.total_cost < as_odc.total_cost


def test_wrap_rate_is_price_over_direct_labor():
    y = CM.build_up(1, 1_000_000.0, 50_000.0, 200_000.0, RATES)
    assert y.wrap_rate == pytest.approx(y.price / 1_000_000.0)


def test_fee_never_applies_to_itself():
    """Price less total cost is exactly fee, at any rate."""
    for fee in (0.0, 0.05, 0.10, 0.15):
        rates = CM.Rates(0.30, 0.25, 0.12, fee, 0.03)
        y = CM.build_up(1, 500_000.0, 10_000.0, 0.0, rates)
        assert y.price - y.total_cost == pytest.approx(y.fee)
        assert y.fee == pytest.approx(y.total_cost * fee)


# ---------------------------------------------------------------------------
# escalation


def test_base_year_carries_no_escalation():
    factors = CM.flat_escalation_factors(["a", "b"], 0.03, 0)
    assert factors == {"a": 1.0, "b": 1.0}


def test_flat_escalation_compounds():
    assert CM.flat_escalation_factors(["a"], 0.03, 4)["a"] == pytest.approx(1.03**4)


def test_direct_labor_respects_per_category_escalation():
    """Two categories on different indices must escalate differently."""
    cats = [("A", 100.0, 1.0, "fast"), ("B", 100.0, 1.0, "slow")]
    dl = CM.direct_labor_year(cats, 1000, {"fast": 1.10, "slow": 1.02})
    assert dl == pytest.approx(100.0 * 1000 * 1.10 + 100.0 * 1000 * 1.02)


def test_rate_multiplier_scales_direct_labor_linearly():
    cats = [("A", 100.0, 2.0, "s")]
    base = CM.direct_labor_year(cats, 1000, {"s": 1.0})
    assert CM.direct_labor_year(cats, 1000, {"s": 1.0}, 1.1) == pytest.approx(base * 1.1)


# ---------------------------------------------------------------------------
# travel


def test_travel_applies_the_ftr_first_and_last_day_rule():
    """Three nights spans four days: two full M&IE days plus two at 75%."""
    cost = CM.travel_cost(
        trips_per_year=1, nights_per_trip=3, lodging_rate=200.0, mie_rate=80.0, airfare=500.0
    )
    expected = 3 * 200.0 + 3.5 * 80.0 + 500.0
    assert cost == pytest.approx(expected)


def test_single_night_trip_is_all_partial_days():
    """One night spans two days, both of them first-or-last, so 1.5 M&IE days."""
    cost = CM.travel_cost(1, 1, 100.0, 80.0, 0.0)
    assert cost == pytest.approx(100.0 + 1.5 * 80.0)


def test_travel_scales_with_trip_count():
    one = CM.travel_cost(1, 2, 150.0, 70.0, 400.0)
    ten = CM.travel_cost(10, 2, 150.0, 70.0, 400.0)
    assert ten == pytest.approx(one * 10)


# ---------------------------------------------------------------------------
# margins


def _years(escalation: float, n: int = 5) -> list[CM.YearCost]:
    cats = [("A", 100.0, 10.0, "s")]
    return CM.price_contract(
        labor_categories=cats,
        hours_per_fte=1860,
        escalation_by_year=[
            CM.flat_escalation_factors(["s"], escalation, i) for i in range(n)
        ],
        odc_base=50_000.0,
        odc_escalation_by_year=[(1.025) ** i for i in range(n)],
        subcontractor_base=100_000.0,
        rates=RATES,
    )


def test_bid_margin_is_fee_over_one_plus_fee():
    """A bid earns exactly its fee, whatever the escalation assumption."""
    for escalation in (0.0, 0.02, 0.03, 0.05):
        assert CM.bid_margin(_years(escalation)) == pytest.approx(0.07 / 1.07)


def test_realized_margin_falls_when_costs_run_above_the_bid():
    bid = _years(0.03)
    actual = _years(0.05)  # costs escalated faster than the bid assumed
    assert CM.realized_margin(bid, actual) < CM.bid_margin(bid)


def test_realized_margin_rises_when_costs_run_below_the_bid():
    bid = _years(0.03)
    actual = _years(0.01)
    assert CM.realized_margin(bid, actual) > CM.bid_margin(bid)


def test_realized_equals_bid_margin_when_the_assumption_was_right():
    bid = _years(0.03)
    assert CM.realized_margin(bid, bid) == pytest.approx(CM.bid_margin(bid))


def test_price_is_locked_but_cost_is_not():
    """The point of firm-fixed-price: the numerator uses the bid, not the truth."""
    bid = _years(0.03)
    actual = _years(0.06)
    margin = CM.realized_margin(bid, actual)
    expected = (CM.total_price(bid) - CM.total_cost(actual)) / CM.total_price(bid)
    assert margin == pytest.approx(expected)
