"""Three questions the backtest cannot answer.

1. Which assumption actually drives the risk? A bid carries uncertainty in
   fringe, overhead, G&A, direct labor rates and escalation all at once. The
   variance decomposition says how much of the spread in realized margin each
   one is responsible for, which is the difference between knowing a bid is
   risky and knowing where to spend the effort reducing it.

2. Does the finding survive the labor rates being made up? The direct labor
   rates here are a stated assumption, because real ones are proprietary. If
   the conclusion moved when they moved, the project would be worthless. The
   invariance test scales every rate together and reports how far the answer
   drifts.

3. What escalation should a bid actually carry? Higher escalation protects
   margin and loses work. The expected-value curve prices that trade-off and
   locates the rate that maximises probability of win times profit.

Output: reports/variance_decomposition.csv, reports/invariance.csv,
        reports/ptw_curve.csv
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
bootstrap = __import__("03c_bootstrap")
from escalation import Escalation, flat_factors, load_indices  # noqa: E402


def triangular(rng: np.random.Generator, spec: tuple[float, float, float], n: int):
    lo, mode, hi = spec
    return rng.triangular(lo, mode, hi, size=n)


def realized_cost_vectorised(
    labor_factors: np.ndarray,
    odc_factors_arr: np.ndarray,
    fringe: np.ndarray,
    overhead: np.ndarray,
    ga: np.ndarray,
    sub_handling: float,
    labor_mult: np.ndarray,
    odc_base: float,
    series_pos: dict[str, int],
) -> np.ndarray:
    """Total realized cost across the period of performance, one value per draw."""
    n_draws, n_years, _ = labor_factors.shape
    total = np.zeros(n_draws)
    for year in range(n_years):
        dl = np.zeros(n_draws)
        for _name, base_rate, ftes, series in C.LABOR_CATEGORIES:
            f = labor_factors[:, year, series_pos[series]]
            dl += base_rate * labor_mult * f * ftes * C.HOURS_PER_FTE_YEAR
        odc = odc_base * odc_factors_arr[:, year]
        sub = C.SUBCONTRACTOR_COST_PER_YEAR * odc_factors_arr[:, year]
        fr = dl * fringe
        oh = (dl + fr) * overhead
        ga_base = dl + fr + oh + odc
        total += ga_base * (1.0 + ga) + sub * (1.0 + sub_handling)
    return total


def first_order_index(x: np.ndarray, y: np.ndarray, bins: int = 10) -> float:
    """First-order sensitivity of ``y`` to ``x``, by conditional variance.

    Var(E[y | x]) / Var(y), with E[y | x] estimated on equal-count bins of x.
    This is the first-order Sobol index computed from a single sample, which
    is available here because the inputs are drawn independently.

    The raw between-group variance is biased upward: even when x tells you
    nothing about y, the bin means scatter by sampling alone, by roughly
    (bins - 1) / n of the within-bin variance. That term is subtracted. Without
    the correction the indices sum to more than one and the unexplained
    remainder goes negative, which is how the bias announces itself.
    """
    total_var = y.var()
    if total_var <= 0:
        return 0.0
    order = np.argsort(x)
    y_sorted = y[order]
    groups = np.array_split(y_sorted, bins)
    weights = np.array([len(g) for g in groups], dtype=float)
    weights /= weights.sum()
    means = np.array([g.mean() for g in groups])
    grand = (means * weights).sum()
    between = (weights * (means - grand) ** 2).sum()
    within = (weights * np.array([g.var() for g in groups])).sum()
    bias = (bins - 1) / len(y) * within
    return float(max(between - bias, 0.0) / total_var)


def build_inputs(rng: np.random.Generator, n: int) -> dict[str, np.ndarray]:
    return {k: triangular(rng, spec, n) for k, spec in C.MC_PRIORS.items()}


def main() -> int:
    C.REPORTS.mkdir(parents=True, exist_ok=True)
    esc = Escalation(load_indices())
    odc_base, _ = backtest.base_odc()

    labor_series = sorted({s for _, _, _, s in C.LABOR_CATEGORIES})
    cpi_series = next(iter(C.CPI_SERIES))
    series_names = labor_series + [cpi_series]
    cpi_index = series_names.index(cpi_series)
    series_pos = {n: i for i, n in enumerate(series_names)}

    mat, years = bootstrap.yoy_matrix(esc, series_names)
    n = C.MONTECARLO_DRAWS
    option_years = C.PERIOD_OF_PERFORMANCE_YEARS - 1

    # Independent streams, spawned rather than reseeded. The decomposition
    # assumes the escalation paths and the rate draws are independent, and
    # restarting one generator from the same seed another already consumed
    # would quietly tie them together and corrupt every index.
    seeds = np.random.SeedSequence(C.MONTECARLO_SEED).spawn(2)
    rng_paths = np.random.default_rng(seeds[0])
    rng = np.random.default_rng(seeds[1])

    paths = bootstrap.draw_paths(
        mat, n, option_years, C.BOOTSTRAP_BLOCK_YEARS, rng_paths
    )
    factors = bootstrap.cumulative_factors(paths)
    labor_factors = factors
    odc_arr = factors[:, :, cpi_index]

    inputs = build_inputs(rng, n)

    # The escalation path enters the decomposition through its realized
    # five-year compound rate, the single number a pricer would have had to
    # guess. Two paths with the same compound rate but different shapes cost
    # slightly different amounts; that residual lands in the unexplained term.
    primary_pos = series_pos[C.PRIMARY_ESCALATION_SERIES]
    end_factor = labor_factors[:, -1, primary_pos]
    inputs["labor_escalation"] = end_factor ** (1 / option_years) - 1

    bid_odc_fac = flat_factors(C.ODC_ESCALATION, C.PERIOD_OF_PERFORMANCE_YEARS)
    nominal_rates = backtest.base_rates()
    bid = backtest.price_with_flat_labor_escalation(
        C.CONVENTIONAL_ESCALATION, odc_base, bid_odc_fac, nominal_rates
    )
    bid_price = CM.total_price(bid)
    margin_bid = CM.bid_margin(bid)

    cost = realized_cost_vectorised(
        labor_factors,
        odc_arr,
        inputs["fringe_rate"],
        inputs["overhead_rate"],
        inputs["ga_rate"],
        C.SUBCONTRACTOR_HANDLING_RATE,
        inputs["labor_rate_multiplier"],
        odc_base,
        series_pos,
    )
    margin_realized = (bid_price - cost) / bid_price * 100
    erosion = margin_bid * 100 - margin_realized

    print(f"{n:,} draws, escalation history {years[0]}-{years[-1]}")
    print(
        f"Bid at {C.CONVENTIONAL_ESCALATION:.1%}: price ${bid_price:,.0f}, "
        f"margin as bid {margin_bid * 100:.2f}%"
    )
    print(
        f"Realized margin: mean {margin_realized.mean():.2f}%, "
        f"p05 {np.percentile(margin_realized, 5):.2f}%, "
        f"p95 {np.percentile(margin_realized, 95):.2f}%"
    )
    print(f"Probability of a loss: {(margin_realized < 0).mean() * 100:.2f}%\n")

    # ---------------- variance decomposition ----------------
    # Escalation enters as a single input, not as separate labor and ODC
    # terms. Both are read off one jointly resampled path, so they move
    # together; scoring them separately would count the shared movement twice
    # and inflate the total past one. The labor-versus-ODC split is a
    # different question, and the backtest answers it directly.
    label = {
        "labor_escalation": "Escalation (labor and ODC)",
        "overhead_rate": "Overhead rate",
        "fringe_rate": "Fringe rate",
        "labor_rate_multiplier": "Direct labor rate realization",
        "ga_rate": "G&A rate",
    }
    decomposed = [
        "labor_escalation",
        "labor_rate_multiplier",
        "overhead_rate",
        "fringe_rate",
        "ga_rate",
    ]
    rows = [
        {
            "input": label[key],
            "first_order_index": first_order_index(inputs[key], erosion),
        }
        for key in decomposed
    ]
    vdf = pd.DataFrame(rows).sort_values("first_order_index", ascending=False)
    explained = vdf["first_order_index"].sum()
    vdf["share_of_explained"] = vdf["first_order_index"] / explained
    vdf.to_csv(C.REPORTS / "variance_decomposition.csv", index=False)

    print("Variance decomposition of margin erosion:")
    for _, r in vdf.iterrows():
        print(
            f"  {r['input']:<32} {r.first_order_index * 100:5.1f}% of variance"
            f"   ({r.share_of_explained * 100:4.1f}% of explained)"
        )
    print(
        f"  {'unexplained and interactions':<32} "
        f"{(1 - explained) * 100:5.1f}%\n"
    )

    external = float(
        vdf.loc[vdf["input"] == "Escalation (labor and ODC)", "first_order_index"].iloc[0]
    )
    internal = explained - external
    print(
        f"  Internal rate structure accounts for {internal * 100:.0f}% of the "
        f"variance and escalation for {external * 100:.0f}%. The split matters "
        "more than the ranking: fringe, overhead, G&A and direct rates are\n"
        "  estimated from a contractor's own books, disclosed in a forward "
        "pricing rate agreement and trued up later. Escalation is a forecast "
        "of an external index, and nothing trues it up.\n"
    )

    # The ranking above rests on how wide the priors are, and the priors are a
    # stated assumption. Halving and inflating every rate prior around its mode
    # shows how far the conclusion can be pushed by that choice alone.
    sens_rows = []
    widths = (("tight", 0.5), ("stated", 1.0), ("wide", 1.5))
    sens_seeds = np.random.SeedSequence(C.MONTECARLO_SEED + 1).spawn(len(widths))
    for (width_label, width), seed in zip(widths, sens_seeds):
        if width == 1.0:
            # The stated row is the run above, reused rather than redrawn, so
            # the table and the decomposition cannot disagree about the same
            # number.
            scaled_inputs, cost_s = inputs, cost
        else:
            rng_s = np.random.default_rng(seed)
            widened = {
                key: (
                    mode - (mode - lo) * width,
                    mode,
                    mode + (hi - mode) * width,
                )
                for key, (lo, mode, hi) in C.MC_PRIORS.items()
            }
            scaled_inputs = {k: triangular(rng_s, spec, n) for k, spec in widened.items()}
            cost_s = realized_cost_vectorised(
                labor_factors,
                odc_arr,
                scaled_inputs["fringe_rate"],
                scaled_inputs["overhead_rate"],
                scaled_inputs["ga_rate"],
                C.SUBCONTRACTOR_HANDLING_RATE,
                scaled_inputs["labor_rate_multiplier"],
                odc_base,
                series_pos,
            )
        erosion_s = margin_bid * 100 - (bid_price - cost_s) / bid_price * 100
        esc_share = first_order_index(inputs["labor_escalation"], erosion_s)
        top = max(
            (
                (label[k], first_order_index(scaled_inputs[k], erosion_s))
                for k in decomposed
                if k != "labor_escalation"
            ),
            key=lambda t: t[1],
        )
        sens_rows.append(
            {
                "prior_width": width_label,
                "escalation_index": esc_share,
                "largest_internal_input": top[0],
                "largest_internal_index": top[1],
                "p_loss": float((cost_s > bid_price).mean()),
            }
        )
    sdf = pd.DataFrame(sens_rows)
    sdf.to_csv(C.REPORTS / "decomposition_prior_sensitivity.csv", index=False)
    print("Decomposition under narrower and wider rate priors:")
    for _, r in sdf.iterrows():
        print(
            f"  priors {r.prior_width:<7} escalation {r.escalation_index * 100:4.1f}%"
            f"   largest internal {r.largest_internal_index * 100:4.1f}%"
            f" ({r.largest_internal_input})"
            f"   P(loss) {r.p_loss * 100:.1f}%"
        )
    print()

    # ---------------- invariance to the labor rate level ----------------
    inv_rows = []
    for mult in (0.80, 0.90, 1.00, 1.10, 1.20):
        scaled = [
            (name, rate * mult, ftes, series)
            for name, rate, ftes, series in C.LABOR_CATEGORIES
        ]
        original = C.LABOR_CATEGORIES
        C.LABOR_CATEGORIES = scaled
        try:
            b = backtest.price_with_flat_labor_escalation(
                C.CONVENTIONAL_ESCALATION, odc_base, bid_odc_fac, nominal_rates
            )
            price = CM.total_price(b)
            mb = CM.bid_margin(b)
            realized = backtest.cost_with_realized_escalation(
                esc, 2021, odc_base, nominal_rates
            )
            mr = (price - CM.total_cost(realized)) / price
        finally:
            C.LABOR_CATEGORIES = original
        inv_rows.append(
            {
                "labor_rate_multiplier": mult,
                "bid_price": price,
                "margin_bid_pct": mb * 100,
                "margin_realized_pct": mr * 100,
                "erosion_pp": (mb - mr) * 100,
            }
        )
    idf = pd.DataFrame(inv_rows)
    idf.to_csv(C.REPORTS / "invariance.csv", index=False)
    spread = idf.erosion_pp.max() - idf.erosion_pp.min()
    print("Invariance to the direct labor rate level (2021 bid year):")
    for _, r in idf.iterrows():
        print(
            f"  rates x{r.labor_rate_multiplier:.2f}  price ${r.bid_price:>12,.0f}  "
            f"erosion {r.erosion_pp:+.2f} pp"
        )
    print(
        f"  Across a 40% swing in labor rates the erosion moves {spread:.2f} pp.\n"
    )

    # ---------------- price to win ----------------
    # Competitors are assumed to price at the escalation the history implies,
    # so the competitive midpoint is the bid built on the mean drawn path.
    market_escalation = float(inputs["labor_escalation"].mean())
    market_bid = backtest.price_with_flat_labor_escalation(
        market_escalation, odc_base, bid_odc_fac, nominal_rates
    )
    market_price = CM.total_price(market_bid)

    def ptw_curve(cost_subset: np.ndarray, regime: str) -> pd.DataFrame:
        out = []
        for assumed in np.arange(0.0, 0.0625, 0.0025):
            b = backtest.price_with_flat_labor_escalation(
                float(assumed), odc_base, bid_odc_fac, nominal_rates
            )
            price = CM.total_price(b)
            premium_pct = (price / market_price - 1) * 100
            p_win = 1.0 / (1.0 + np.exp(C.PTW_SENSITIVITY * premium_pct))
            profit = price - cost_subset
            out.append(
                {
                    "regime": regime,
                    "assumed_escalation": float(assumed),
                    "bid_price": price,
                    "price_premium_pct": premium_pct,
                    "p_win": p_win,
                    "expected_profit_if_won": float(profit.mean()),
                    "p05_profit_if_won": float(np.percentile(profit, 5)),
                    "expected_value": p_win * float(profit.mean()),
                    "p_loss_if_won": float((profit < 0).mean()),
                }
            )
        return pd.DataFrame(out)

    # The unconditional curve, then the same curve inside the calmest and the
    # hottest third of drawn escalation paths. A fixed convention has to serve
    # all three.
    esc_draw = inputs["labor_escalation"]
    lo_cut, hi_cut = np.percentile(esc_draw, [33.3, 66.7])
    regimes = {
        "all": np.ones(n, dtype=bool),
        "low_escalation": esc_draw <= lo_cut,
        "high_escalation": esc_draw >= hi_cut,
    }

    curves = [ptw_curve(cost[mask], name) for name, mask in regimes.items()]
    pdf = pd.concat(curves, ignore_index=True)
    pdf.to_csv(C.REPORTS / "ptw_curve.csv", index=False)

    print(f"Price to win (competitive midpoint at {market_escalation:.2%} escalation):")
    for name, mask in regimes.items():
        g = pdf[pdf.regime == name].reset_index(drop=True)
        best = g.loc[g.expected_value.idxmax()]
        conv = g.iloc[
            int((g.assumed_escalation - C.CONVENTIONAL_ESCALATION).abs().idxmin())
        ]
        mean_esc = float(esc_draw[mask].mean())
        gain = best.expected_value - conv.expected_value
        print(
            f"  {name:<16} realized escalation {mean_esc:.2%} | "
            f"optimum {best.assumed_escalation:.2%} | "
            f"convention leaves ${gain:,.0f} "
            f"({gain / abs(conv.expected_value) * 100:+.1f}%) on the table"
        )
    print()
    print("What the expected-value curve hides, at the 3% convention:")
    for name in regimes:
        g = pdf[pdf.regime == name].reset_index(drop=True)
        conv = g.iloc[
            int((g.assumed_escalation - C.CONVENTIONAL_ESCALATION).abs().idxmin())
        ]
        print(
            f"  {name:<16} P(win) {conv.p_win:.0%} | "
            f"expected profit ${conv.expected_profit_if_won:>9,.0f} | "
            f"5th percentile ${conv.p05_profit_if_won:>9,.0f} | "
            f"P(loss | won) {conv.p_loss_if_won:.1%}"
        )
    print(f"\nWrote {C.REPORTS / 'ptw_curve.csv'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
