"""Index handling: annual averaging, coverage rules, and factor arithmetic.

The coverage rule is the one with a real judgement inside it, so it gets the
most attention here. Letting a half-finished year through would understate
escalation and quietly flatter every result.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from escalation import Escalation, annual_index, flat_factors  # noqa: E402


def quarterly(series: str, year: int, values: list[float]) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "series": series,
            "year": year,
            "period": [f"Q0{i + 1}" for i in range(len(values))],
            "month": [(i + 1) * 3 for i in range(len(values))],
            "value": values,
        }
    )


def monthly(series: str, year: int, values: list[float]) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "series": series,
            "year": year,
            "period": [f"M{i + 1:02d}" for i in range(len(values))],
            "month": list(range(1, len(values) + 1)),
            "value": values,
        }
    )


def test_annual_index_averages_the_quarters():
    raw = quarterly("eci", 2020, [100.0, 102.0, 104.0, 106.0])
    out = annual_index(raw, ["eci"])
    assert len(out) == 1
    assert out.iloc[0]["index_level"] == pytest.approx(103.0)
    assert out.iloc[0]["periods"] == 4


def test_quarterly_year_missing_a_quarter_is_dropped():
    """Four quarters or nothing: a three-quarter average is not an annual average."""
    raw = pd.concat(
        [
            quarterly("eci", 2020, [100.0, 102.0, 104.0, 106.0]),
            quarterly("eci", 2021, [108.0, 110.0, 112.0]),
        ]
    )
    out = annual_index(raw, ["eci"])
    assert out["year"].tolist() == [2020]


def test_monthly_year_missing_one_month_is_kept():
    """The October 2025 CPI case: eleven published months still average."""
    raw = monthly("cpi", 2025, [100.0] * 11)
    out = annual_index(raw, ["cpi"])
    assert out["year"].tolist() == [2025]
    assert out.iloc[0]["periods"] == 11


def test_monthly_year_missing_two_months_is_dropped():
    raw = monthly("cpi", 2026, [100.0] * 10)
    out = annual_index(raw, ["cpi"])
    assert out.empty


def test_mixed_cadence_series_use_their_own_thresholds():
    """A quarterly and a monthly series in one frame must not share a rule."""
    raw = pd.concat(
        [
            quarterly("eci", 2025, [100.0, 101.0, 102.0, 103.0]),
            monthly("cpi", 2025, [200.0] * 11),
        ]
    )
    out = annual_index(raw, ["eci", "cpi"])
    assert set(out["series"]) == {"eci", "cpi"}


def test_yoy_is_computed_within_series():
    raw = pd.concat(
        [
            quarterly("a", 2020, [100.0] * 4),
            quarterly("a", 2021, [104.0] * 4),
            quarterly("b", 2020, [50.0] * 4),
            quarterly("b", 2021, [50.0] * 4),
        ]
    )
    out = annual_index(raw, ["a", "b"]).set_index(["series", "year"])
    assert out.loc[("a", 2021), "yoy"] == pytest.approx(0.04)
    assert out.loc[("b", 2021), "yoy"] == pytest.approx(0.0)
    assert pd.isna(out.loc[("a", 2020), "yoy"])


# ---------------------------------------------------------------------------


@pytest.fixture
def esc() -> Escalation:
    """A series growing at exactly 3% a year, 2010 through 2020."""
    rows = []
    for i, year in enumerate(range(2010, 2021)):
        rows.append(
            {"series": "flat3", "year": year, "index_level": 100.0 * 1.03**i, "yoy": None}
        )
    return Escalation(pd.DataFrame(rows))


def test_factor_from_a_year_to_itself_is_one(esc):
    assert esc.factor("flat3", 2015, 2015) == pytest.approx(1.0)


def test_factor_compounds(esc):
    assert esc.factor("flat3", 2010, 2014) == pytest.approx(1.03**4)


def test_realized_cagr_recovers_the_underlying_rate(esc):
    assert esc.realized_cagr("flat3", 2012, 5) == pytest.approx(0.03)


def test_realized_factors_start_at_one_and_have_one_entry_per_year(esc):
    factors = esc.realized_factors(2012, 5, ["flat3"])
    assert len(factors) == 5
    assert factors[0]["flat3"] == pytest.approx(1.0)
    assert factors[-1]["flat3"] == pytest.approx(1.03**4)


def test_trailing_cagr_uses_only_years_available_at_bid_time(esc):
    """A bid in 2016 may look at 2013 through 2015, never at 2016 itself."""
    assert esc.trailing_cagr("flat3", 2016, lookback=3) == pytest.approx(0.03)


def test_trailing_cagr_is_nan_when_history_runs_out(esc):
    assert pd.isna(esc.trailing_cagr("flat3", 2011, lookback=3))


def test_last_complete_year_takes_the_shortest_series():
    df = pd.DataFrame(
        [
            {"series": "long", "year": y, "index_level": 100.0, "yoy": None}
            for y in range(2010, 2025)
        ]
        + [
            {"series": "short", "year": y, "index_level": 100.0, "yoy": None}
            for y in range(2010, 2021)
        ]
    )
    e = Escalation(df)
    assert e.last_complete_year() == 2020
    assert e.last_complete_year("long") == 2024


def test_flat_factors_match_compound_growth():
    assert flat_factors(0.03, 5) == pytest.approx([1.0, 1.03, 1.03**2, 1.03**3, 1.03**4])
