"""Turning published index levels into the escalation factors a bid needs.

The Employment Cost Index is quarterly. A contract year is not, so every
quarterly series is collapsed to an annual average index level and escalation
is measured between annual averages. Averaging rather than picking a quarter
avoids making the answer depend on which month a contract happens to start,
and it is the convention BLS itself uses when it publishes annual figures.

A cumulative factor is always relative to a base year: factor(b, b) is 1.0 and
factor(b, b + 4) is the index level four years on divided by the base. That is
the quantity the cost model multiplies a labor rate by.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as C  # noqa: E402


MIN_MONTHLY_PERIODS = 11  # see the October 2025 note below
MIN_QUARTERLY_PERIODS = 4


def annual_index(raw: pd.DataFrame, level_series: list[str]) -> pd.DataFrame:
    """Collapse quarterly or monthly index levels to an annual average.

    A partial current year must not masquerade as a full one, so a year is
    dropped unless nearly every period BLS publishes for it is present.
    Quarterly series need all four quarters. Monthly series are allowed one
    gap, for one specific reason: BLS never published October 2025 CPI,
    because the lapse in appropriations that month suspended price collection
    and the agency declined to estimate it after the fact. Requiring twelve
    months would throw away 2025 entirely and cost the backtest its most
    interesting bid year. Eleven months of a slow-moving annual average is a
    negligible difference, and ``periods`` in the output records the count so
    the data quality report can say which years were affected.
    """
    df = raw[raw["series"].isin(level_series)].copy()
    is_quarterly = df.groupby("series")["period"].transform(
        lambda s: s.iloc[0].startswith("Q")
    )
    counts = df.groupby(["series", "year"])["value"].transform("count")
    required = is_quarterly.map(
        {True: MIN_QUARTERLY_PERIODS, False: MIN_MONTHLY_PERIODS}
    )
    df = df[counts >= required]
    out = (
        df.groupby(["series", "year"], as_index=False)
        .agg(index_level=("value", "mean"), periods=("value", "count"))
        .sort_values(["series", "year"])
        .reset_index(drop=True)
    )
    out["yoy"] = out.groupby("series")["index_level"].pct_change()
    return out


def load_indices() -> pd.DataFrame:
    """Annual average index levels for every ECI and CPI series in the pull."""
    eci = pd.read_parquet(C.DATA_RAW / "eci.parquet")
    cpi = pd.read_parquet(C.DATA_RAW / "cpi.parquet")
    frames = [
        annual_index(eci, list(C.ECI_SERIES.keys())),
        annual_index(cpi, list(C.CPI_SERIES.keys())),
    ]
    return pd.concat(frames, ignore_index=True)


class Escalation:
    """Cumulative escalation factors, looked up by series and year."""

    def __init__(self, indices: pd.DataFrame) -> None:
        self._levels: dict[str, dict[int, float]] = {}
        for series, grp in indices.groupby("series"):
            self._levels[series] = dict(zip(grp["year"], grp["index_level"]))
        self.series_names = sorted(self._levels)

    def complete_years(self, series: str) -> list[int]:
        return sorted(self._levels[series])

    def last_complete_year(self, series: str | None = None) -> int:
        """The most recent year with a full set of published periods.

        With no argument, the earliest such year across all series, so the
        backtest never runs past the shortest one.
        """
        if series is not None:
            return max(self._levels[series])
        return min(max(years) for years in self._levels.values())

    def factor(self, series: str, base_year: int, year: int) -> float:
        """Cumulative escalation from ``base_year`` to ``year``."""
        levels = self._levels[series]
        return levels[year] / levels[base_year]

    def realized_factors(
        self, base_year: int, years: int, series_names: list[str]
    ) -> list[dict[str, float]]:
        """One dict of factors per contract year, base year first."""
        return [
            {s: self.factor(s, base_year, base_year + i) for s in series_names}
            for i in range(years)
        ]

    def realized_cagr(self, series: str, base_year: int, years: int) -> float:
        """The flat rate that would have reproduced the realized path exactly."""
        span = years - 1
        if span <= 0:
            return 0.0
        return self.factor(series, base_year, base_year + span) ** (1 / span) - 1

    def trailing_cagr(self, series: str, bid_year: int, lookback: int = 3) -> float:
        """Escalation over the years a bidder can actually see at bid time.

        A proposal submitted during year ``bid_year`` has published ECI through
        roughly the prior year, so the window ends at ``bid_year - 1``.
        """
        end = bid_year - 1
        start = end - lookback
        levels = self._levels[series]
        if start not in levels or end not in levels:
            return float("nan")
        return (levels[end] / levels[start]) ** (1 / lookback) - 1


def odc_factors(esc: Escalation, base_year: int, years: int) -> list[float]:
    """Realized non-labor escalation, on CPI."""
    series = next(iter(C.CPI_SERIES))
    return [esc.factor(series, base_year, base_year + i) for i in range(years)]


def flat_factors(rate: float, years: int) -> list[float]:
    return [(1.0 + rate) ** i for i in range(years)]
