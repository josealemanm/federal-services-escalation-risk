"""The cost build-up.

One function, :func:`build_up`, turns direct labor and other direct costs into
a price. Everything else in this repository -- the backtest, the Monte Carlo,
the Excel workbook, the dashboard -- calls it, so there is exactly one
definition of what the contract costs and exactly one place to audit.

The ordering follows the cost element sequence FAR 15.408 Table 15-2 asks a
contractor to present:

    direct labor
  + fringe                     applied to direct labor
  = labor and fringe
  + overhead                   applied to labor and fringe
  + other direct costs         travel, materials
  = G&A base (value added)
  + G&A                        applied to the value-added base
  + subcontractor cost         outside the G&A base
  + subcontractor handling     applied to subcontractor cost instead of G&A
  = total cost
  + fee
  = price

The G&A base excludes subcontractor cost and charges handling on it instead.
This is the value-added base described in FAR 31.203(d); the alternative,
a total-cost-input base, would apply the full G&A rate to pass-through dollars.
Which base a contractor uses is disclosed to the government and is not a free
choice at bid time, so it is a fixed structural decision here rather than a
parameter.
"""

from __future__ import annotations

from dataclasses import dataclass, replace


@dataclass(frozen=True)
class Rates:
    """Indirect rates and fee. Fractions, not percents."""

    fringe: float
    overhead: float
    ga: float
    fee: float
    sub_handling: float

    def with_multiplier(self, **kwargs: float) -> "Rates":
        return replace(self, **kwargs)


@dataclass(frozen=True)
class YearCost:
    """One contract year, every cost element the build-up produces."""

    year: int
    direct_labor: float
    fringe: float
    overhead: float
    odc: float
    ga_base: float
    ga: float
    subcontractor: float
    sub_handling: float
    total_cost: float
    fee: float
    price: float

    @property
    def wrap_rate(self) -> float:
        """Price divided by direct labor: the number a pricer quotes in a hallway."""
        return self.price / self.direct_labor if self.direct_labor else float("nan")


def build_up(
    year: int,
    direct_labor: float,
    odc: float,
    subcontractor: float,
    rates: Rates,
) -> YearCost:
    """Apply the indirect rate stack to one year of direct cost."""
    fringe = direct_labor * rates.fringe
    overhead = (direct_labor + fringe) * rates.overhead
    ga_base = direct_labor + fringe + overhead + odc
    ga = ga_base * rates.ga
    sub_handling = subcontractor * rates.sub_handling
    total_cost = ga_base + ga + subcontractor + sub_handling
    fee = total_cost * rates.fee
    return YearCost(
        year=year,
        direct_labor=direct_labor,
        fringe=fringe,
        overhead=overhead,
        odc=odc,
        ga_base=ga_base,
        ga=ga,
        subcontractor=subcontractor,
        sub_handling=sub_handling,
        total_cost=total_cost,
        fee=fee,
        price=total_cost + fee,
    )


def direct_labor_year(
    labor_categories: list[tuple[str, float, float, str]],
    hours_per_fte: float,
    escalation_factors: dict[str, float],
    rate_multiplier: float = 1.0,
) -> float:
    """Direct labor for one contract year.

    ``escalation_factors`` maps each labor category's escalation series to a
    cumulative factor relative to the base year, so the base year is 1.0 and a
    year that has seen 6% cumulative growth is 1.06. Categories escalate on
    different series because a program manager and a support specialist do not
    track the same labor market.
    """
    total = 0.0
    for _name, base_rate, ftes, series in labor_categories:
        factor = escalation_factors.get(series, 1.0)
        total += base_rate * rate_multiplier * factor * ftes * hours_per_fte
    return total


def flat_escalation_factors(
    series_names: list[str], rate: float, year_index: int
) -> dict[str, float]:
    """Cumulative factors when every category escalates at one flat rate.

    ``year_index`` is zero-based: the base year is 0 and carries factor 1.0.
    This is what a bid assumes.
    """
    factor = (1.0 + rate) ** year_index
    return {name: factor for name in series_names}


def travel_cost(
    trips_per_year: int,
    nights_per_trip: int,
    lodging_rate: float,
    mie_rate: float,
    airfare: float,
) -> float:
    """Travel priced the way the Federal Travel Regulation pays it.

    A trip of *n* nights spans *n + 1* days. FTR 301-11.101 pays 75% of the
    M&IE rate on the first and last day of travel and the full rate in
    between, so the M&IE day count is ``n - 1`` full days plus 1.5.
    """
    mie_days = max(nights_per_trip - 1, 0) + 1.5
    per_trip = nights_per_trip * lodging_rate + mie_days * mie_rate + airfare
    return trips_per_year * per_trip


def price_contract(
    labor_categories: list[tuple[str, float, float, str]],
    hours_per_fte: float,
    escalation_by_year: list[dict[str, float]],
    odc_base: float,
    odc_escalation_by_year: list[float],
    subcontractor_base: float,
    rates: Rates,
    rate_multiplier: float = 1.0,
) -> list[YearCost]:
    """Price the full period of performance.

    ``escalation_by_year`` holds one dict of cumulative factors per contract
    year, and ``odc_escalation_by_year`` the matching cumulative factor for
    non-labor costs. Passing assumed factors gives the bid; passing realized
    factors gives what the work actually cost.
    """
    years: list[YearCost] = []
    for i, factors in enumerate(escalation_by_year):
        odc_factor = odc_escalation_by_year[i]
        dl = direct_labor_year(labor_categories, hours_per_fte, factors, rate_multiplier)
        years.append(
            build_up(
                year=i + 1,
                direct_labor=dl,
                odc=odc_base * odc_factor,
                subcontractor=subcontractor_base * odc_factor,
                rates=rates,
            )
        )
    return years


def total_price(years: list[YearCost]) -> float:
    return sum(y.price for y in years)


def total_cost(years: list[YearCost]) -> float:
    return sum(y.total_cost for y in years)


def bid_margin(years: list[YearCost]) -> float:
    """Margin as bid: fee over price."""
    price = total_price(years)
    return (price - total_cost(years)) / price if price else float("nan")


def realized_margin(bid_years: list[YearCost], actual_years: list[YearCost]) -> float:
    """Margin actually earned when the price is locked and the cost is not.

    On a firm-fixed-price award the government pays the bid price whatever the
    work ends up costing, so the numerator is the bid price less the realized
    cost. Anything the escalation assumption got wrong lands here.
    """
    price = total_price(bid_years)
    return (price - total_cost(actual_years)) / price if price else float("nan")
