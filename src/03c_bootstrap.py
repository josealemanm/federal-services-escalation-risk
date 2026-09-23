"""How wrong a bid placed today could be.

The backtest answers what the convention cost on the seventeen bid years
history happens to contain. This answers the forward question a pricer
actually faces: price a five-year contract now at some assumed escalation, and
the margin lands somewhere in a distribution. This estimates that
distribution.

Method: moving-block bootstrap over annual escalation rates.

Years are resampled jointly across every index, never independently. The
professional-and-business-services index, the all-industry wage index and CPI
all moved together in 2022; drawing them separately would invent a world where
labor costs spike while prices do not, and would understate the correlated
risk a real contract carries.

Blocks are contiguous because escalation is persistent. The sensitivity table
shows what that choice is worth: at block length 1 the draw is independent
across years and the interval collapses, which is the same error as treating
24 correlated hours as 24 independent observations.

Output: reports/bootstrap.csv, reports/bootstrap_blocks.csv
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as C  # noqa: E402
import costmodel as CM  # noqa: E402

backtest = __import__("03b_backtest")
from escalation import Escalation, flat_factors, load_indices  # noqa: E402


def yoy_matrix(esc: Escalation, series_names: list[str]) -> tuple[np.ndarray, list[int]]:
    """Year-over-year escalation for every series, aligned on common years.

    Returns an array shaped (years, series). Rows are whole years, which is
    what keeps the cross-series correlation intact when a row is resampled.
    """
    per_series = {}
    for name in series_names:
        years = esc.complete_years(name)
        per_series[name] = {
            y: esc.factor(name, y - 1, y) - 1.0 for y in years[1:]
        }
    common = sorted(set.intersection(*(set(v) for v in per_series.values())))
    mat = np.array([[per_series[n][y] for n in series_names] for y in common])
    return mat, common


def draw_paths(
    mat: np.ndarray, n_draws: int, path_years: int, block: int, rng: np.random.Generator
) -> np.ndarray:
    """Moving-block bootstrap of escalation paths.

    Returns an array shaped (n_draws, path_years, n_series) of annual rates.
    The base year of a contract carries no escalation, so only the four option
    years are drawn and a row of zeros is prepended by the caller.
    """
    n_years = mat.shape[0]
    n_blocks = int(np.ceil(path_years / block))
    max_start = n_years - block
    if max_start < 0:
        raise ValueError(f"history has {n_years} years, too short for block {block}")

    starts = rng.integers(0, max_start + 1, size=(n_draws, n_blocks))
    offsets = np.arange(block)
    idx = (starts[:, :, None] + offsets[None, None, :]).reshape(n_draws, -1)
    return mat[idx[:, :path_years]]


def cumulative_factors(rates: np.ndarray) -> np.ndarray:
    """Annual rates to cumulative factors, with the base year fixed at 1.0."""
    n_draws, n_option_years, n_series = rates.shape
    factors = np.empty((n_draws, n_option_years + 1, n_series))
    factors[:, 0, :] = 1.0
    factors[:, 1:, :] = np.cumprod(1.0 + rates, axis=1)
    return factors


def evaluate(
    factors: np.ndarray,
    series_names: list[str],
    cpi_index: int,
    odc_base: float,
    rates_obj: CM.Rates,
    assumed: float,
) -> dict[str, np.ndarray]:
    """Settle a bid at ``assumed`` escalation against every drawn path."""
    n_draws, n_years, _ = factors.shape
    bid_odc_fac = flat_factors(C.ODC_ESCALATION, n_years)

    bid = backtest.price_with_flat_labor_escalation(
        assumed, odc_base, bid_odc_fac, rates_obj
    )
    bid_price = CM.total_price(bid)
    margin_bid = CM.bid_margin(bid)

    series_pos = {name: i for i, name in enumerate(series_names)}
    realized_cost = np.zeros(n_draws)
    foresight_price = np.zeros(n_draws)

    for year in range(n_years):
        dl = np.zeros(n_draws)
        for _name, base_rate, ftes, series in C.LABOR_CATEGORIES:
            f = factors[:, year, series_pos[series]]
            dl += base_rate * f * ftes * C.HOURS_PER_FTE_YEAR
        odc_factor = factors[:, year, cpi_index]
        odc = odc_base * odc_factor
        sub = C.SUBCONTRACTOR_COST_PER_YEAR * odc_factor

        fringe = dl * rates_obj.fringe
        overhead = (dl + fringe) * rates_obj.overhead
        ga_base = dl + fringe + overhead + odc
        ga = ga_base * rates_obj.ga
        handling = sub * rates_obj.sub_handling
        cost = ga_base + ga + sub + handling
        realized_cost += cost
        foresight_price += cost * (1.0 + rates_obj.fee)

    margin_realized = (bid_price - realized_cost) / bid_price
    return {
        "margin_realized_pct": margin_realized * 100,
        "margin_erosion_pp": (margin_bid - margin_realized) * 100,
        "profit_realized": bid_price - realized_cost,
        "price_premium_pct": (bid_price / foresight_price - 1) * 100,
        "bid_price": np.full(n_draws, bid_price),
        "margin_bid_pct": np.full(n_draws, margin_bid * 100),
    }


def percentiles(values: np.ndarray) -> dict[str, float]:
    lo = (1 - C.CONFIDENCE) / 2 * 100
    hi = (1 + C.CONFIDENCE) / 2 * 100
    return {
        "mean": float(values.mean()),
        "median": float(np.median(values)),
        "ci_lo": float(np.percentile(values, lo)),
        "ci_hi": float(np.percentile(values, hi)),
        "p05": float(np.percentile(values, 5)),
        "p95": float(np.percentile(values, 95)),
    }


def main() -> int:
    C.REPORTS.mkdir(parents=True, exist_ok=True)
    esc = Escalation(load_indices())
    rates_obj = backtest.base_rates()
    odc_base, _detail = backtest.base_odc()

    labor_series = sorted({s for _, _, _, s in C.LABOR_CATEGORIES})
    cpi_series = next(iter(C.CPI_SERIES))
    series_names = labor_series + [cpi_series]
    cpi_index = series_names.index(cpi_series)

    mat, years = yoy_matrix(esc, series_names)
    print(
        f"Escalation history: {len(years)} years, {years[0]}-{years[-1]}, "
        f"{len(series_names)} indices drawn jointly"
    )
    print(f"{C.BOOTSTRAP_DRAWS:,} draws, block length {C.BOOTSTRAP_BLOCK_YEARS}\n")

    option_years = C.PERIOD_OF_PERFORMANCE_YEARS - 1
    strategies = dict(C.ESCALATION_STRATEGIES)
    strategies["trailing_3yr"] = esc.trailing_cagr(
        C.PRIMARY_ESCALATION_SERIES, esc.last_complete_year() + 1
    )

    # Main run at the chosen block length.
    rng = np.random.default_rng(C.BOOTSTRAP_SEED)
    paths = draw_paths(
        mat, C.BOOTSTRAP_DRAWS, option_years, C.BOOTSTRAP_BLOCK_YEARS, rng
    )
    factors = cumulative_factors(paths)

    rows: list[dict] = []
    for name, assumed in strategies.items():
        if pd.isna(assumed):
            continue
        res = evaluate(
            factors, series_names, cpi_index, odc_base, rates_obj, assumed
        )
        for metric in ("margin_erosion_pp", "margin_realized_pct", "price_premium_pct",
                       "profit_realized"):
            stats = percentiles(res[metric])
            rows.append(
                {
                    "strategy": name,
                    "assumed_escalation": assumed,
                    "metric": metric,
                    "block_years": C.BOOTSTRAP_BLOCK_YEARS,
                    **stats,
                }
            )
        loss = float((res["margin_realized_pct"] < 0).mean())
        halved = float(
            (res["margin_realized_pct"] < res["margin_bid_pct"] / 2).mean()
        )
        rows.append(
            {
                "strategy": name,
                "assumed_escalation": assumed,
                "metric": "p_margin_below_zero",
                "block_years": C.BOOTSTRAP_BLOCK_YEARS,
                "mean": loss,
                "median": loss,
                "ci_lo": loss,
                "ci_hi": loss,
                "p05": loss,
                "p95": loss,
            }
        )
        rows.append(
            {
                "strategy": name,
                "assumed_escalation": assumed,
                "metric": "p_margin_halved",
                "block_years": C.BOOTSTRAP_BLOCK_YEARS,
                "mean": halved,
                "median": halved,
                "ci_lo": halved,
                "ci_hi": halved,
                "p05": halved,
                "p95": halved,
            }
        )

    df = pd.DataFrame(rows)
    df.to_csv(C.REPORTS / "bootstrap.csv", index=False)

    conv = df[
        (df.strategy == "convention_3pct") & (df.metric == "margin_erosion_pp")
    ].iloc[0]
    halved = df[
        (df.strategy == "convention_3pct") & (df.metric == "p_margin_halved")
    ].iloc[0]
    print(
        f"Convention at 3%: erosion {conv['mean']:+.2f} pp, "
        f"{int(C.CONFIDENCE * 100)}% interval "
        f"[{conv['ci_lo']:+.2f}, {conv['ci_hi']:+.2f}]"
    )
    print(f"  probability the bid margin is at least halved: {halved['mean'] * 100:.1f}%")

    # Block length sensitivity, on the convention only.
    sens: list[dict] = []
    for block in C.BOOTSTRAP_BLOCK_SENSITIVITY:
        rng_b = np.random.default_rng(C.BOOTSTRAP_SEED)
        p = draw_paths(mat, C.BOOTSTRAP_DRAWS, option_years, block, rng_b)
        res = evaluate(
            cumulative_factors(p),
            series_names,
            cpi_index,
            odc_base,
            rates_obj,
            C.CONVENTIONAL_ESCALATION,
        )
        stats = percentiles(res["margin_erosion_pp"])
        stats["block_years"] = block
        stats["ci_width_pp"] = stats["ci_hi"] - stats["ci_lo"]
        sens.append(stats)

    sdf = pd.DataFrame(sens)
    sdf.to_csv(C.REPORTS / "bootstrap_blocks.csv", index=False)
    print("\nBlock length sensitivity, convention at 3%:")
    print("  block   mean    95% interval        width")
    for _, r in sdf.iterrows():
        print(
            f"  {int(r.block_years):>4}   {r['mean']:+.2f}   "
            f"[{r.ci_lo:+.2f}, {r.ci_hi:+.2f}]   {r.ci_width_pp:.2f} pp"
        )
    print(f"\nWrote {C.REPORTS / 'bootstrap.csv'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
