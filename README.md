# Federal Services Escalation Risk

A five-year federal services contract is priced once and performed for years.
Somewhere in the cost narrative there is a sentence that says labor escalates at
3% a year. This measures what that sentence has cost, settled against twenty
years of the escalation the government itself publishes.

**[Open the dashboard](https://josealemanm.github.io/federal-services-escalation-risk/reports/dashboard.html)**
· **[The pricing model (.xlsx)](reports/pricing_model.xlsx)**
· **[One-page memo (.pdf)](reports/memo.pdf)**

![What the 3% convention cost, by bid year](docs/screenshots/margin_erosion.png)

## Why this question

On a firm-fixed-price award the government pays the price you bid, whatever the
work turns out to cost. You commit to five years of labor rates on the day you
submit. If your people get more expensive faster than you assumed, nobody
reimburses the difference; it comes out of fee.

So the escalation assumption is a forecast with money attached, and the
industry's answer to it is a round number. Three percent shows up in cost
narratives across federal services because it is close enough to right and
nobody has to defend it.

**The question, stated exactly:** for a five-year contract bid in year *b* and
escalated at a flat 3%, what margin did it actually earn once the labor market
did whatever it did over *b* through *b+4*, and how does that compare with the
margin it was written to earn?

## What the data says

The convention was wrong in both directions, and the direction flipped.

Over 17 bid years from 2005 to 2021, realized labor escalation came in **below**
3% in twelve of them and **above** it in five. The twelve were the 2000s and
2010s, when a 3% assumption meant pricing up to 2.70% above what the work needed
— margin protected, competitiveness spent. The five are 2017 onward, and they
went the other way.

**The worst was 2021.** A contract bid that year at 3% escalation earned a
**3.46% margin against the 6.54% it was priced for**: $653,398 of an intended
$1,235,992 on an $18.9M contract. It kept 53% of its profit.

That is the headline, and the next three results are the ones that changed how I
read it.

**Expected value barely cares.** Across every escalation rate a pricer would
plausibly choose, probability of win times expected profit moves by less than a
percent. On the full history the optimum is 2.75% and the convention is 3%. If
you judge the assumption on its average, it is fine, and that is the strongest
argument available for leaving it alone.

**The risk does care.** The same 3% bid wins the work at the same rate in every
escalation regime, because the price does not depend on what escalation
subsequently does. What changes is the downside. In the calmest third of
escalation paths its fifth-percentile outcome is a profit of $372,530. In the
hottest third it is a **loss of $174,874**, and 8.4% of contracts won fail to
cover their cost. The convention is close to expected-value neutral and it is
nowhere near risk neutral, and only one of those two facts is visible from the
expected value.

![Same bid, same win rate: only the downside moves](docs/screenshots/downside.png)

**Escalation is not the biggest driver of bid risk, and the ranking is not
robust.** Under the rate uncertainties assumed here, escalation explains 11.5%
of the variance in realized margin, behind direct labor rate realization at
58.3% and overhead at 13.9%. But halve the assumed uncertainty on the internal
rates and escalation rises to 32.2%; widen it and escalation falls to 5.7%. The
ranking is mostly a statement about the priors, and reporting it as a fact would
be the easiest mistake in this project to make.

What survives that sensitivity is the distinction underneath it. Fringe,
overhead, G&A and direct labor rates are estimated from a contractor's own
books, disclosed in a forward pricing rate agreement, and trued up afterwards.
Escalation is a forecast of an external index, and nothing trues it up.

**The alternatives all lose something.** Bidding the trailing three-year index
instead of a fixed 3% would have priced about a point lower on average, which is
worth real win probability — and given up about a point of margin to do it,
while producing the worst single year of any strategy tested, because a trailing
average is slowest to react at exactly the turn that matters. A flat 2% is worse
on both counts. A flat 4% protects margin and prices 2.53% high, which is how
contracts are lost. Nothing here dominates; every option buys one of the two
things and sells the other.

![Every strategy trades margin against competitiveness](docs/screenshots/strategies.png)

## What is in here

| Artifact | What it is |
|---|---|
| [`reports/pricing_model.xlsx`](reports/pricing_model.xlsx) | The cost build-up as a working workbook. Live formulas against named inputs, so changing `Escalation_Assumed` on the Assumptions sheet recalculates the labor basis, the build-up, the wrap rates and the price. |
| [`reports/dashboard.html`](reports/dashboard.html) | Eleven charts, self-contained, opens from disk. |
| [`reports/memo.pdf`](reports/memo.pdf) | Two pages for a reader who will not open the workbook. |
| [`reports/compliance_matrix.xlsx`](reports/compliance_matrix.xlsx) | Section L and M requirements for a cost volume, mapped to where each is answered. |
| [`reports/backtest.csv`](reports/backtest.csv) | Every bid year, every strategy, every measure. |
| [`reports/data_quality_report.md`](reports/data_quality_report.md) | What was pulled, what is missing, and what was done about it. |

The workbook is the piece worth opening first. It is a pricing model, not a
report wearing a spreadsheet's clothes: the Cost build-up sheet computes its own
price from the Assumptions sheet and ends with a reconciliation block against
the Python pipeline that generated it. A test loads that workbook into a real
Excel formula engine, recalculates the whole dependency chain, and asserts the
two agree to the cent. It caught a genuine $1.42 discrepancy the first time it
ran, where the pipeline carried a blended per diem rate to sixteen digits and
the workbook showed two.

## The cost model

Cost elements in the order FAR 15.408 Table 15-2 asks a contractor to present
them:

```
  direct labor
+ fringe                    on direct labor
+ overhead                  on labor and fringe
+ other direct costs        travel, materials
= G&A base (value added)
+ G&A                       on the value-added base
+ subcontractor cost        outside the G&A base
+ subcontractor handling    in place of G&A on pass-through dollars
= total cost
+ fee
= price
```

The G&A base excludes subcontractor cost and charges handling instead. That is
the value-added base of FAR 31.203(d); the alternative, a total-cost-input base,
applies the full G&A rate to pass-through dollars. Which base a contractor uses
is disclosed to the government and is not a bid-time choice, so it is structural
here rather than a parameter. A unit test asserts that moving a dollar from ODC
to subcontractor changes the G&A base, because that is the assertion that would
fail if somebody ever "simplified" the model.

![Where the price comes from](docs/screenshots/buildup.png)

## Reading the numbers

**Escalation.** The annual rate labor costs rise. The bid assumes one; the
market delivers another. Measured here on the BLS Employment Cost Index, annual
average index levels, with each labor category on the index that fits it —
professional and business services for the senior categories, the all-industry
wage index for the rest.

**Margin erosion.** Margin as bid minus margin realized, in percentage points.
Positive means the assumption cost money. Because the price is locked and the
cost is not, this is the bid price less the realized cost, over the bid price.

**Price premium.** How far the bid sits above the cheapest bid that would still
have covered its own cost. This is the other half of the trade: a bid that
protects margin by escalating high is a bid that may not win.

**95% confidence interval.** From a moving-block bootstrap over annual
escalation. Blocks are contiguous because escalation is persistent — a hot year
is followed by another one — and all four indices are resampled **jointly**,
because wages, professional services compensation and CPI moved together in
2022 and drawing them separately would invent a world where labor spikes while
prices do not.

Block length is a real choice and the repo reports what it is worth:

| Block length | 95% interval width |
|---|---|
| 1 year (independent) | 3.73 pp |
| 2 years | 4.81 pp |
| 3 years | 5.21 pp |
| 5 years | 5.18 pp |

Treating years as independent narrows the interval by about a quarter and would
make the bid look safer than it is. This is the same error as resampling
correlated hours as if they were independent observations, and it is the reason
the default here is two rather than one.

**First-order sensitivity index.** Var(E[y|x]) / Var(y), estimated on
equal-count bins from a single sample. The raw between-group variance is biased
upward — bin means scatter by sampling alone — so the estimator subtracts that
term. Without the correction the indices summed past 100% and the unexplained
remainder went negative, which is how the bias announced itself.

## What is real and what is assumed

Being clear about this is most of the work.

**Published, and pulled live:**

- **BLS Employment Cost Index**, five series, 2001 to present — the escalation
  every result is settled against.
- **BLS CPI-U** — non-labor escalation, because travel and materials are goods,
  not labor.
- **GSA per diem**, five client cities — travel is priced at real lodging and
  M&IE rates, with the FTR 301-11.101 rule that pays 75% of M&IE on the first
  and last day of a trip.
- **USAspending**, 2,449 professional services awards — used to size the
  contract. Median period of performance is 5.4 years and 89% run three years or
  longer, which is why this prices five years rather than one. It is a biased
  sample by construction (sorted by award amount, largest first) and the data
  quality report says so. No finding depends on it.

**Stated assumptions:**

- **Direct labor rates, indirect rates, fee.** Real ones are proprietary to
  whoever has them. Every one is named on the Assumptions sheet with its basis
  on the Register sheet.
- **Price-to-win sensitivity.** No public dataset contains losing bids. The
  relationship between price premium and probability of win is a judgement, and
  it is the weakest link in the project.

The obvious objection is that a result built on made-up labor rates is worth
nothing. So the repo tests it: scaling every direct labor rate by ±20% moves the
headline result by **0.08 percentage points**. The finding is about how rates
escalate, not about what they are.

## One real hole in the data

BLS never published October 2025 CPI. The lapse in appropriations that month
suspended price collection and the agency declined to estimate the index
afterwards, so the value does not exist and never will.

The coverage rule therefore allows monthly series one missing month and requires
all four quarters of a quarterly one. The 2025 CPI annual average is taken over
eleven months. CPI drives only non-labor escalation, which the backtest
attributes about 11% of the total miss across the backtest, so the effect is
immaterial — and the
alternative, dropping 2025, would have cost the backtest its most informative
bid year. The `periods` column in the output records the count for every
year so the data quality report can say exactly which years were affected.

## Reproducing it

```bash
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements.txt   # Windows
make all
```

`make all` runs the whole pipeline from three public APIs to the finished PDF.
No API key is required. A free [BLS key](https://data.bls.gov/registrationEngine/)
in `.env` lifts the daily request cap, which matters only if you re-pull
repeatedly in one day.

The raw parquet is committed — about 80 KB — so the analysis reproduces without
waiting on any API. `make pull` only refetches sources whose file is missing;
`make pull FORCE=--force` refetches everything, and
`python src/01_pull.py --only=eci,cpi` refreshes one source. USAspending takes
about twenty seconds a page and is the reason that flag exists.

| Target | What it does |
|---|---|
| `make validate` | Data quality report |
| `make backtest` | Settle the convention against 17 bid years |
| `make bootstrap` | Block-bootstrap intervals, and the block-length sensitivity |
| `make montecarlo` | Variance decomposition, invariance test, price to win |
| `make xlsx` | The Excel pricing model |
| `make dashboard` | Dashboard and chart images |
| `make memo` | The PDF |
| `make compliance` | The compliance matrix |
| `make test` | 32 tests |

## Where this could be wrong

**The price-to-win curve rests on an assumed win function.** Everything that
depends on probability of win — the optimum escalation, the expected-value
curve — inherits that assumption. The margin results do not: they need only the
bid price and the realized cost.

**The contract is one contract.** A different labor mix escalates differently,
and the professional-services index and the all-industry wage index do not move
together. Even perfect foresight on the headline index leaves residual error
here, up to 0.80 points in some bid years, purely because the staffing mix does
not track the index anyone would forecast.

**Firm-fixed-price is the hard case.** On a cost-reimbursement contract the
government pays the realized cost and the fee is fixed in dollars, so an
escalation miss shows up as a larger contract rather than a smaller margin. The
direction of the incentive changes. This model prices the case where the
contractor carries the risk.

**The bootstrap assumes the past distribution is the right one.** It resamples
2003 through 2025, a period containing one inflation episode. If escalation is
not stationary — and the 2021-2023 run is the reason to suspect it is not — the
intervals are describing a world that may not be the next five years'. This is
the strongest argument for the adaptive strategies over any fixed convention,
and the backtest is where it shows up.

## Layout

```
src/
  config.py                      every assumption, one file
  costmodel.py                   the build-up; one definition, one place to audit
  escalation.py                  index levels to escalation factors
  01_pull.py                     BLS, GSA, USAspending
  02_validate.py                 data quality
  03b_backtest.py                17 bid years, 5 strategies
  03c_bootstrap.py               intervals, and the block-length sensitivity
  03d_montecarlo.py              variance decomposition, invariance, price to win
  05_build_pricing_model_xlsx.py the workbook
  06_build_dashboard.py          the dashboard and chart images
  07_build_memo.py               the PDF
  08_build_compliance_matrix.py  Section L/M matrix
tests/
  test_costmodel.py              the rate stack, against hand arithmetic
  test_escalation.py             annual averaging and the coverage rule
  test_workbook_formulas.py      recalculates the workbook in an Excel engine
```

Sources: [BLS Employment Cost Index](https://www.bls.gov/eci/) ·
[BLS CPI](https://www.bls.gov/cpi/) ·
[GSA per diem](https://open.gsa.gov/api/perdiem-api/) ·
[USAspending](https://api.usaspending.gov/)

MIT licensed.
