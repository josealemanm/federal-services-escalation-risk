"""The backtest: what the escalation convention actually cost, 2005 onward.

For every bid year the data supports, the same contract is priced five ways
and then settled against the escalation that actually happened:

    convention_3pct    the round number the industry writes into option years
    conservative_2pct  a deliberately low assumption
    aggressive_4pct    a deliberately high one
    trailing_3yr       the trailing three-year ECI a bidder can see at bid time
    foresight          the realized rate, which nobody can know at bid time

Each is scored on two axes, because a pricing decision is never one-sided:

    margin erosion   what the assumption cost in profit, in percentage points
                     of the bid price, once the price is locked and the cost
                     is not
    price premium    what the assumption cost in competitiveness, as the
                     percentage by which the bid sits above the cheapest bid
                     that still covered its own cost

Under-escalating protects the price and eats the margin. Over-escalating
protects the margin and loses the bid. The convention does both, in different
decades.

Output: reports/backtest.csv, reports/backtest_summary.md
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as C  # noqa: E402
import costmodel as CM  # noqa: E402
from escalation import Escalation, flat_factors, load_indices, odc_factors  # noqa: E402


def base_rates() -> CM.Rates:
    return CM.Rates(
        fringe=C.FRINGE_RATE,
        overhead=C.OVERHEAD_RATE,
        ga=C.GA_RATE,
        fee=C.FEE_RATE,
        sub_handling=C.SUBCONTRACTOR_HANDLING_RATE,
    )


def base_odc() -> tuple[float, dict]:
    """Base-year other direct costs, with travel priced off real GSA rates.

    Lodging uses each city's mean across the twelve monthly rates, because
    seasonal rates vary and a contract year spans all of them. The five cities
    are averaged into one blended trip cost.
    """
    path = C.DATA_RAW / "perdiem.parquet"
    if path.exists():
        pd_rates = pd.read_parquet(path)
        by_city = pd_rates.groupby(["city", "state"], as_index=False)[
            ["lodging_mean", "mie"]
        ].mean()
        lodging = float(by_city["lodging_mean"].mean())
        mie = float(by_city["mie"].mean())
        source = f"GSA per diem FY{C.PERDIEM_YEAR}, {len(by_city)} cities"
    else:  # the pipeline still runs without the travel pull
        lodging, mie = 150.0, 68.0
        source = "fallback, per diem pull unavailable"

    # Round to cents here, once, rather than at the point of display. A per
    # diem rate is a dollar amount, and carrying sixteen digits of a blended
    # average into the model only guarantees that the Excel workbook, which
    # shows two, computes a slightly different price. The formula test in
    # tests/test_workbook_formulas.py is what caught that.
    lodging = round(lodging, 2)
    mie = round(mie, 2)

    travel = CM.travel_cost(
        trips_per_year=C.TRAVEL_TRIPS_PER_YEAR,
        nights_per_trip=C.TRAVEL_NIGHTS_PER_TRIP,
        lodging_rate=lodging,
        mie_rate=mie,
        airfare=C.TRAVEL_AIRFARE,
    )
    detail = {
        "lodging_per_night": lodging,
        "mie_per_day": mie,
        "travel_total": round(travel, 2),
        "materials": C.ODC_MATERIALS_PER_YEAR,
        "source": source,
    }
    return travel + C.ODC_MATERIALS_PER_YEAR, detail


def price_with_flat_labor_escalation(
    rate: float, odc_base: float, odc_fac: list[float], rates: CM.Rates
) -> list[CM.YearCost]:
    """The bid: every labor category escalated at one assumed flat rate."""
    series_names = sorted({s for _, _, _, s in C.LABOR_CATEGORIES})
    esc_by_year = [
        CM.flat_escalation_factors(series_names, rate, i)
        for i in range(C.PERIOD_OF_PERFORMANCE_YEARS)
    ]
    return CM.price_contract(
        labor_categories=C.LABOR_CATEGORIES,
        hours_per_fte=C.HOURS_PER_FTE_YEAR,
        escalation_by_year=esc_by_year,
        odc_base=odc_base,
        odc_escalation_by_year=odc_fac,
        subcontractor_base=C.SUBCONTRACTOR_COST_PER_YEAR,
        rates=rates,
    )


def cost_with_realized_escalation(
    esc: Escalation,
    bid_year: int,
    odc_base: float,
    rates: CM.Rates,
    odc_fac: list[float] | None = None,
) -> list[CM.YearCost]:
    """What the work actually cost: each category on its own realized index.

    ``odc_fac`` defaults to realized CPI. Passing the bid's flat assumption
    instead isolates how much of the miss came from labor alone.
    """
    series_names = sorted({s for _, _, _, s in C.LABOR_CATEGORIES})
    realized = esc.realized_factors(
        bid_year, C.PERIOD_OF_PERFORMANCE_YEARS, series_names
    )
    if odc_fac is None:
        odc_fac = odc_factors(esc, bid_year, C.PERIOD_OF_PERFORMANCE_YEARS)
    return CM.price_contract(
        labor_categories=C.LABOR_CATEGORIES,
        hours_per_fte=C.HOURS_PER_FTE_YEAR,
        escalation_by_year=realized,
        odc_base=odc_base,
        odc_escalation_by_year=odc_fac,
        subcontractor_base=C.SUBCONTRACTOR_COST_PER_YEAR,
        rates=rates,
    )


def strategies_for(esc: Escalation, bid_year: int) -> dict[str, float]:
    """The assumed escalation each strategy would have written into the bid."""
    out = dict(C.ESCALATION_STRATEGIES)
    out["trailing_3yr"] = esc.trailing_cagr(C.PRIMARY_ESCALATION_SERIES, bid_year)
    out["foresight"] = esc.realized_cagr(
        C.PRIMARY_ESCALATION_SERIES, bid_year, C.PERIOD_OF_PERFORMANCE_YEARS
    )
    return out


def run() -> pd.DataFrame:
    esc = Escalation(load_indices())
    rates = base_rates()
    odc_base, odc_detail = base_odc()

    last_year = esc.last_complete_year()
    last_bid_year = last_year - (C.PERIOD_OF_PERFORMANCE_YEARS - 1)
    bid_years = range(C.BACKTEST_FIRST_BID_YEAR, last_bid_year + 1)

    print(f"Travel priced from {odc_detail['source']}")
    print(
        f"  lodging ${odc_detail['lodging_per_night']:.2f}/night, "
        f"M&IE ${odc_detail['mie_per_day']:.2f}/day, "
        f"base-year ODC ${odc_base:,.0f}"
    )
    print(f"Bid years {min(bid_years)}-{max(bid_years)}, settled through {last_year}\n")

    # The bid escalates non-labor costs at its own flat assumption, the same
    # way it escalates labor. Only the settlement sees realized CPI. Handing
    # the bid the realized path here would quietly grant it foresight on a
    # cost element it cannot forecast either.
    bid_odc_fac = flat_factors(C.ODC_ESCALATION, C.PERIOD_OF_PERFORMANCE_YEARS)

    rows: list[dict] = []
    for bid_year in bid_years:
        actual = cost_with_realized_escalation(esc, bid_year, odc_base, rates)
        realized_cost = CM.total_cost(actual)

        # The same realized labor path but with ODCs held at the bid's flat
        # assumption. The gap between this and the full realized cost is the
        # share of the miss that came from non-labor escalation.
        labor_only = cost_with_realized_escalation(
            esc, bid_year, odc_base, rates, odc_fac=bid_odc_fac
        )
        labor_only_cost = CM.total_cost(labor_only)

        # The cheapest bid that still covered its own cost: price the contract
        # on the realized path. Every other bid is measured against this one.
        foresight_price = CM.total_price(actual)

        for name, assumed in strategies_for(esc, bid_year).items():
            if pd.isna(assumed):
                continue
            bid = price_with_flat_labor_escalation(
                assumed, odc_base, bid_odc_fac, rates
            )
            bid_price = CM.total_price(bid)
            margin_bid = CM.bid_margin(bid)
            margin_realized = (bid_price - realized_cost) / bid_price
            margin_labor_only = (bid_price - labor_only_cost) / bid_price

            rows.append(
                {
                    "bid_year": bid_year,
                    "strategy": name,
                    "assumed_escalation": assumed,
                    "realized_escalation": esc.realized_cagr(
                        C.PRIMARY_ESCALATION_SERIES,
                        bid_year,
                        C.PERIOD_OF_PERFORMANCE_YEARS,
                    ),
                    "bid_price": bid_price,
                    "realized_cost": realized_cost,
                    "margin_bid_pct": margin_bid * 100,
                    "margin_realized_pct": margin_realized * 100,
                    "margin_erosion_pp": (margin_bid - margin_realized) * 100,
                    "erosion_from_labor_pp": (margin_bid - margin_labor_only) * 100,
                    "erosion_from_odc_pp": (margin_labor_only - margin_realized) * 100,
                    "profit_bid": bid_price - CM.total_cost(bid),
                    "profit_realized": bid_price - realized_cost,
                    "price_premium_pct": (bid_price / foresight_price - 1) * 100,
                    "year5_wrap_rate": bid[-1].wrap_rate,
                }
            )

    df = pd.DataFrame(rows)
    df["profit_swing"] = df["profit_realized"] - df["profit_bid"]
    return df


def summarize(df: pd.DataFrame) -> str:
    conv = df[df["strategy"] == "convention_3pct"]
    lines: list[str] = []
    a = lines.append

    a("# Backtest summary")
    a("")
    a(
        f"Bid years {int(df.bid_year.min())}-{int(df.bid_year.max())}, "
        f"{C.PERIOD_OF_PERFORMANCE_YEARS}-year period of performance, "
        f"settled on realized {C.PRIMARY_ESCALATION_SERIES}."
    )
    a("")
    a("## The convention, year by year")
    a("")
    a(
        "| Bid year | Assumed | Realized | Margin bid | Margin realized | "
        "Erosion (pp) | Price premium |"
    )
    a("|---|---|---|---|---|---|---|")
    for _, r in conv.iterrows():
        a(
            f"| {int(r.bid_year)} | {r.assumed_escalation * 100:.2f}% | "
            f"{r.realized_escalation * 100:.2f}% | {r.margin_bid_pct:.2f}% | "
            f"{r.margin_realized_pct:.2f}% | {r.margin_erosion_pp:+.2f} | "
            f"{r.price_premium_pct:+.2f}% |"
        )
    a("")

    under = conv[conv["realized_escalation"] > conv["assumed_escalation"]]
    over = conv[conv["realized_escalation"] <= conv["assumed_escalation"]]
    a("## Which way it went wrong")
    a("")
    a(
        f"- Realized escalation exceeded 3% in {len(under)} of {len(conv)} bid years; "
        f"the worst cost {under.margin_erosion_pp.max():.2f} points of margin."
        if len(under)
        else "- Realized escalation never exceeded 3%."
    )
    a(
        f"- It fell short in {len(over)} of {len(conv)} bid years; the largest "
        f"resulting price premium was {over.price_premium_pct.max():.2f}%."
        if len(over)
        else "- It never fell short."
    )
    a("")

    a("## Strategies compared")
    a("")
    a("| Strategy | Mean erosion (pp) | Worst erosion (pp) | Mean price premium |")
    a("|---|---|---|---|")
    order = df.groupby("strategy")["margin_erosion_pp"].mean().sort_values().index
    for name in order:
        g = df[df["strategy"] == name]
        a(
            f"| {name} | {g.margin_erosion_pp.mean():+.2f} | "
            f"{g.margin_erosion_pp.max():+.2f} | {g.price_premium_pct.mean():+.2f}% |"
        )
    a("")
    return "\n".join(lines)


def main() -> int:
    C.REPORTS.mkdir(parents=True, exist_ok=True)
    df = run()
    df.to_csv(C.REPORTS / "backtest.csv", index=False)

    text = summarize(df)
    (C.REPORTS / "backtest_summary.md").write_text(text, encoding="utf-8")
    print(text)
    print(f"\nWrote {C.REPORTS / 'backtest.csv'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
