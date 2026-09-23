"""Central configuration: data sources, the cost model, and the bid conventions.

Everything a reviewer would want to challenge lives here rather than being
scattered through the pipeline. The assumptions register (make xlsx) is
generated from this file, so the workbook and the code cannot drift apart.
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_RAW = ROOT / "data" / "raw"
DATA_INTERIM = ROOT / "data" / "interim"
DATA_PROCESSED = ROOT / "data" / "processed"
REPORTS = ROOT / "reports"
DOCS = ROOT / "docs"
SCREENSHOTS = DOCS / "screenshots"

DUCKDB_PATH = DATA_INTERIM / "pricing.duckdb"

# ---------------------------------------------------------------------------
# Data sources
# ---------------------------------------------------------------------------

BLS_API = "https://api.bls.gov/publicAPI/v2/timeseries/data/"
USASPENDING_API = "https://api.usaspending.gov/api/v2/search/spending_by_award/"
PERDIEM_API = "https://api.gsa.gov/travel/perdiem/v2/rates/city/{city}/state/{state}/year/{year}"

# The unregistered BLS v2 tier allows 25 series and a 10-year span per request,
# so the pull chunks by decade. A key in .env (BLS_API_KEY) lifts the daily
# request cap but is not required to reproduce this analysis.
BLS_MAX_SPAN_YEARS = 10

# Employment Cost Index. The index-level series (suffix I) drive the backtest,
# because compounding a five-year escalation path from rounded 12-month percent
# changes (suffix A) loses precision. The A series are pulled for the charts.
#
# CIU2 = private industry, not seasonally adjusted.
#   2010 = total compensation, all workers
#   2020 = wages and salaries, all workers
#   2030 = benefits, all workers
#   201S = total compensation, service-providing industries
#   2010000120 = total compensation, professional and business services
ECI_SERIES = {
    "eci_total_comp": "CIU2010000000000I",
    "eci_wages": "CIU2020000000000I",
    "eci_benefits": "CIU2030000000000I",
    "eci_service_providing": "CIU201S000000000I",
    "eci_prof_business": "CIU2010000120000I",
}
ECI_PCT_SERIES = {
    "eci_total_comp_pct": "CIU2010000000000A",
    "eci_wages_pct": "CIU2020000000000A",
    "eci_benefits_pct": "CIU2030000000000A",
    "eci_service_providing_pct": "CIU201S000000000A",
    "eci_prof_business_pct": "CIU2010000120000A",
}

# Consumer Price Index, all urban consumers, all items, not seasonally
# adjusted. Non-labor direct costs -- travel, materials, subcontracted
# services -- are goods and services, so they are escalated on CPI rather than
# on an employment cost index.
CPI_SERIES = {"cpi_all_items": "CUUR0000SA0"}

# The escalation series the bid is judged against. Wages and salaries for
# private industry: the closest published match to what a services contractor
# actually pays its billable staff. Total compensation is run as a sensitivity.
PRIMARY_ESCALATION_SERIES = "eci_wages"

ECI_START_YEAR = 2001
ECI_END_YEAR = 2026

# NAICS codes for federal professional services: the market ICF competes in.
#   541611 management consulting        541618 other management consulting
#   541690 other scientific/technical   541720 social science research
#   541511 custom computer programming
NAICS_CODES = ["541611", "541618", "541690", "541720", "541511"]
USASPENDING_FY = [2019, 2020, 2021, 2022, 2023, 2024]

# Travel destinations priced from real GSA per diem rates. Reston is ICF's
# headquarters; the rest are common federal client sites.
PERDIEM_CITIES = [
    ("Reston", "VA"),
    ("Washington", "DC"),
    ("Atlanta", "GA"),
    ("Denver", "CO"),
    ("Sacramento", "CA"),
]
PERDIEM_YEAR = 2025

# ---------------------------------------------------------------------------
# The contract being priced
# ---------------------------------------------------------------------------

PERIOD_OF_PERFORMANCE_YEARS = 5  # one base year plus four option years
HOURS_PER_FTE_YEAR = 1860  # 2080 less holiday and PTO, the standard billing year

# A professional services labor mix. Rates are stated assumptions, not pulled
# from a public source, because actual direct labor rates are proprietary to
# every contractor that has them. See ASSUMPTION_BASIS below and the
# invariance test in src/03d_montecarlo.py: the finding does not depend on
# the level of these rates, only on how they escalate.
LABOR_CATEGORIES = [
    # name, base hourly rate, FTEs, escalation series
    ("Program Manager", 96.00, 1.0, "eci_prof_business"),
    ("Senior Subject Matter Expert", 88.00, 2.0, "eci_prof_business"),
    ("Consultant", 64.00, 4.0, "eci_wages"),
    ("Analyst", 47.00, 5.0, "eci_wages"),
    ("Research Associate", 34.00, 3.0, "eci_wages"),
    ("Project Support Specialist", 29.00, 1.0, "eci_service_providing"),
]

# Indirect rates for a mid-size federal services contractor. Each is applied to
# the base named in the comment, which is the ordering FAR 15.408 Table 15-2
# expects in a cost proposal.
FRINGE_RATE = 0.3000    # applied to direct labor
OVERHEAD_RATE = 0.2500  # applied to direct labor + fringe
GA_RATE = 0.1200        # applied to total cost input (everything above)
FEE_RATE = 0.0700       # applied to total cost input + G&A

# Other direct costs, per year, before escalation.
TRAVEL_TRIPS_PER_YEAR = 24
TRAVEL_NIGHTS_PER_TRIP = 3
TRAVEL_AIRFARE = 450.00
ODC_MATERIALS_PER_YEAR = 18_000.00
SUBCONTRACTOR_COST_PER_YEAR = 240_000.00
SUBCONTRACTOR_HANDLING_RATE = 0.0300  # handling fee on subcontractor cost

# ODCs escalate at a goods-and-services rate rather than ECI: they are not labor.
ODC_ESCALATION = 0.0250

# ---------------------------------------------------------------------------
# The convention under test
# ---------------------------------------------------------------------------

# The flat annual labor escalation a contractor writes into option years. Three
# percent is the round number that shows up in cost narratives across the
# industry. This project asks what it cost.
CONVENTIONAL_ESCALATION = 0.0300

# Fixed-rate alternatives the backtest scores against the same realized
# history. Adaptive strategies (trailing ECI, perfect foresight) are computed
# per bid year in src/03b_backtest.py.
ESCALATION_STRATEGIES = {
    "convention_3pct": 0.0300,
    "conservative_2pct": 0.0200,
    "aggressive_4pct": 0.0400,
}

# A bid placed in year b is scored over b .. b+4, so the last scoreable bid
# year is the most recent complete ECI year minus four.
BACKTEST_FIRST_BID_YEAR = 2005

# ---------------------------------------------------------------------------
# Uncertainty
# ---------------------------------------------------------------------------

# Block bootstrap. ECI is strongly autocorrelated: a high-escalation year is
# followed by another one, and the 2021-2023 run is the obvious example.
# Resampling single years would break that dependence and produce intervals
# far too narrow, so contiguous blocks of years are drawn and chained into a
# five-year path.
#
# Block length is a real trade-off and the sensitivity in 03c_bootstrap.py
# reports it. At 1 the draw is iid and the interval is too narrow. At 5 each
# draw is a genuine historical five-year episode, which is the most faithful
# option but leaves only about twenty distinct outcomes for the interval to
# be built from. Two keeps year-to-year persistence while generating enough
# distinct paths to place a percentile.
BOOTSTRAP_DRAWS = 10_000
BOOTSTRAP_BLOCK_YEARS = 2
BOOTSTRAP_BLOCK_SENSITIVITY = [1, 2, 3, 5]
BOOTSTRAP_SEED = 20260923
CONFIDENCE = 0.95

# Monte Carlo over the whole bid, used for the variance decomposition.
MONTECARLO_DRAWS = 20_000
MONTECARLO_SEED = 41

# Triangular priors (low, mode, high) for the inputs a pricer negotiates or
# inherits. These describe how uncertain each input is at bid time, which is
# the question the variance decomposition answers.
MC_PRIORS = {
    "fringe_rate": (0.270, FRINGE_RATE, 0.340),
    "overhead_rate": (0.210, OVERHEAD_RATE, 0.300),
    "ga_rate": (0.100, GA_RATE, 0.145),
    "labor_rate_multiplier": (0.93, 1.00, 1.08),
    "odc_escalation": (0.015, ODC_ESCALATION, 0.040),
}

# ---------------------------------------------------------------------------
# Price to win
# ---------------------------------------------------------------------------

# Probability of winning as a logistic function of how far the bid sits above
# the competitive range midpoint, in percent. At 0.35, bidding 4% above the
# midpoint roughly halves the odds of winning. It is a stated assumption and
# the dashboard exposes it as a slider, because no public dataset contains
# losing bids.
PTW_SENSITIVITY = 0.35

ASSUMPTION_BASIS = {
    "escalation_realized": "BLS Employment Cost Index, index levels, series in ECI_SERIES",
    "travel_lodging_mie": f"GSA per diem API, FY{PERDIEM_YEAR} rates",
    "contract_size_context": "USAspending.gov award search, NAICS in NAICS_CODES",
    "labor_rates": "Stated assumption. Proprietary in practice; finding is invariant to level",
    "indirect_rates": "Stated assumption, representative of a mid-size federal services contractor",
    "fee_rate": "Stated assumption, within the FAR 15.404-4(c)(4)(i) statutory ceiling",
    "ptw_sensitivity": "Stated assumption. No public dataset contains losing bids",
}
