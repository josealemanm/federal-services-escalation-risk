# Federal Services Escalation Risk

I built a cost model for a five-year federal services contract, then used it to
test one assumption: that labor costs rise 3% a year. I priced the same contract
in each of 17 bid years from 2005 to 2021, then recalculated what it actually
cost using the wage growth that followed.

The model is a working Excel workbook. The repo also has a dashboard, a six-page
memo in APA 7 format, and the code that builds the model and dashboard from three
public APIs.

**[Open the dashboard](https://josealemanm.github.io/federal-services-escalation-risk/reports/dashboard.html)**
· **[The pricing model (.xlsx)](reports/pricing_model.xlsx)**
· **[The memo (.pdf)](reports/memo.pdf)**

![What the 3% assumption cost, by bid year](docs/screenshots/margin_erosion.png)

## Why the assumption matters

On a firm-fixed-price contract the government pays the price you bid, whatever
the work ends up costing. You commit to five years of labor rates on the day you
submit. If your staff gets more expensive faster than you assumed, nobody covers
the difference. It comes out of profit.

I used a flat 3% as the baseline because it is a common round number for this. I
also scored 2%, 4%, a trailing three-year average, and perfect hindsight, so the
results do not rest on 3% being anyone's official standard.

## What I found

**1. The 3% assumption was too high in twelve of the seventeen bid years and too
low in five.** The twelve run from 2005 to 2016, the five from 2017 on. Too high
is not free: those bids sat up to 2.70% above what the work needed, which costs
you the award. Too low costs profit.

**2. The worst year was 2021.** That contract earned a 3.46% margin against the
6.54% it was priced for. In dollars, $653,398 of an intended $1,235,992 on an
$18.9M contract. It kept 53% of its profit.

**3. On average, 3% is close to right.** Across every escalation rate a pricer
would plausibly pick, the probability of winning multiplied by expected profit
moves less than 1%. The best rate over the full history is 2.75%. If you judge
the assumption on its average outcome, leave it alone.

**4. The risk is not symmetric.** Price does not depend on what escalation later
does, so the same 3% bid wins at the same rate whatever happens. Only the
downside moves. In the calmest third of outcomes the bad case (5th percentile)
is a $372,530 profit. In the hottest third it is a **$174,874 loss**, and 8.4%
of contracts won fail to cover their cost.

![Same bid, same win rate, only the downside moves](docs/screenshots/downside.png)

**5. Escalation is not the biggest driver of margin risk, and that ranking
depends on my assumptions.** It explains 11.5% of the variance in realized
margin, behind direct labor rates at 58.3% and overhead at 13.9%. But tighten my
assumed uncertainty on those internal rates and escalation rises to 32.2%; widen
it and escalation drops to 5.7%. The ranking is mostly a statement about inputs
I chose, so I report the range instead of the rank.

The part that does not move is what kind of number each one is. Fringe,
overhead, G&A and direct labor rates come from a contractor's own accounting
system and get corrected later against actual costs. Escalation is a forecast of
an outside index, and there is no correction.

**6. No alternative wins on both measures.** Bidding the trailing three-year
index prices about a point lower, which is worth real win probability, but gives
up about a point of margin and has the worst single year of anything I tested. A
trailing average reacts slowest at the turn. Flat 2% is worse on both. Flat 4%
protects margin and prices 2.53% high.

![Every strategy trades margin against competitiveness](docs/screenshots/strategies.png)

## What is in the repo

| File | What it is |
|---|---|
| [`reports/pricing_model.xlsx`](reports/pricing_model.xlsx) | The cost model as a working workbook. Live formulas against named inputs, so changing `Escalation_Assumed` recalculates the labor rates, the build-up and the price. |
| [`reports/dashboard.html`](reports/dashboard.html) | Eleven charts. Opens in a browser, no install. |
| [`reports/memo.pdf`](reports/memo.pdf) | Six pages in APA 7 format, for someone who will not open the workbook. |
| [`reports/compliance_matrix.xlsx`](reports/compliance_matrix.xlsx) | The solicitation requirements a price proposal has to satisfy, mapped to where each is answered. |
| [`reports/backtest.csv`](reports/backtest.csv) | Every bid year, every strategy, every measure. |
| [`reports/data_quality_report.md`](reports/data_quality_report.md) | What was pulled, what is missing, what I did about it. |

The workbook computes its own price rather than storing results. It ends with a
reconciliation block holding the same totals from the Python pipeline. A test
loads the file into an Excel formula engine, recalculates everything, and checks
the two match to the cent. That test caught a $1.42 gap the first time it ran:
the pipeline was carrying a blended per diem rate to sixteen decimal places
while the workbook showed two.

## How the cost model works

Cost elements in the order FAR 15.408 Table 15-2 asks a contractor to present
them:

```
  direct labor              salaries for hours worked on the contract
+ fringe                    benefits, applied to direct labor
+ overhead                  shared costs, applied to labor and fringe
+ other direct costs        travel and materials
= G&A base
+ G&A                       company-wide admin, applied to the base above
+ subcontractor cost        outside the G&A base
+ subcontractor handling    charged instead of G&A on pass-through dollars
= total cost
+ fee                       profit
= price
```

Subcontractor cost sits outside the G&A base and gets a smaller handling rate
instead. This is the value-added base in FAR 31.203(d). The alternative charges
full G&A on money that is passing straight through to someone else. A contractor
discloses which method it uses, so it is fixed here rather than adjustable. A
test checks that moving a dollar from other direct costs to subcontractor
changes the G&A base.

![Where the price comes from](docs/screenshots/buildup.png)

## Terms

**Escalation.** How fast labor costs rise per year. I measure realized
escalation with the Bureau of Labor Statistics Employment Cost Index, using
annual average index levels. Each labor category is matched to a fitting index:
professional and business services for the senior roles, the all-industry wage
index for the rest.

**Margin erosion.** Margin as bid minus margin actually earned, in percentage
points. The price is fixed and the cost is not, so this is the bid price minus
the realized cost, over the bid price.

**Price premium.** How far a bid sits above the cheapest bid that still covered
its own cost. This is the other half of the trade, because a bid that protects
margin may not win.

**Wrap rate.** Price divided by direct labor. What one dollar of salary costs
the government once every indirect rate and fee is added.

**95% confidence interval.** The range the result would plausibly fall in. I get
it from a block bootstrap: resample real runs of consecutive years, rebuild the
five-year path, and rerun the contract thousands of times. Blocks are
consecutive because a high-escalation year is usually followed by another one,
and all four indices are drawn from the same years, because wages and prices
rose together in 2022.

That choice changes the answer:

| Resampling method | 95% interval width |
|---|---|
| Single years, independent | 3.73 pp |
| 2-year blocks | 4.81 pp |
| 3-year blocks | 5.21 pp |
| 5-year blocks | 5.18 pp |

Treating years as independent narrows the interval by about a quarter and makes
the bid look safer than it is.

**Variance share.** How much of the spread in final margin each input is
responsible for. I estimate it by sorting draws into bins by one input and
measuring how much the average outcome moves across bins. Bin averages scatter
on their own from sampling, so I subtract that. Without the correction the
shares summed past 100% and the leftover went negative, which is how I noticed.

## What is real and what I assumed

**Pulled live from public APIs:**

- **BLS Employment Cost Index**, five series, 2001 to now. This is what every
  result is settled against.
- **BLS CPI-U.** Travel and materials are goods, not labor, so they escalate on
  prices instead.
- **GSA per diem**, five cities. Travel is priced at real lodging and meal rates,
  including the rule that pays 75% of the meal allowance on the first and last
  day of a trip.
- **USAspending**, 2,449 professional services awards. Used to size the
  contract. Median period of performance is 5.4 years and 89% run three years or
  longer, which is why I priced five years. The query sorts by award size, so it
  is the large end of the market and not a random sample. No finding depends on
  it.

**My assumptions:** direct labor rates, indirect rates, and fee. Real ones are
proprietary. Each is named on the Assumptions sheet with its basis on the
Register sheet.

The obvious objection is that made-up labor rates make the result meaningless.
Scaling every rate by ±20% moves the headline by **0.08 percentage points**. The
finding is about how rates escalate, not what they are.

**One gap in the source data.** BLS never published October 2025 CPI, because
the lapse in appropriations that month stopped price collection and the agency
did not estimate it afterward. The 2025 annual average uses eleven months. CPI
only drives non-labor escalation, about 11% of the total miss, and dropping 2025
would have cost the backtest its most useful bid year. The output records the
month count per year.

## Limits

- **The price-to-win curve rests on an assumed win function.** No public dataset
  has losing bids, so the relationship between price and probability of winning
  is my judgment. Anything using win probability inherits that. The margin
  results do not.
- **It is one contract.** A different labor mix escalates differently. Even
  perfect hindsight on the headline index leaves up to 0.80 points of error here,
  because the staffing mix does not track any single index.
- **Firm-fixed-price is the hard case.** On a cost-reimbursement contract the
  government pays actual cost and fee is fixed in dollars, so an escalation miss
  makes the contract bigger rather than the margin smaller.
- **The bootstrap assumes the past is representative.** It resamples 2003 to
  2025, which contains one inflation episode. If escalation is not stable over
  time, the intervals describe a period that may not repeat.

## Reproducing it

```bash
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements.txt
make all
```

`make all` runs everything from the three APIs to the finished PDF. The committed
memo is a rewritten APA 7 version, and `make all` and `make memo` still build the
earlier two-page layout, so either one overwrites `reports/memo.pdf`. No API key
needed. A free [BLS key](https://data.bls.gov/registrationEngine/) in `.env`
lifts the daily request cap, which only matters if you re-pull repeatedly in one
day.

The raw data is committed, about 80 KB, so the analysis reruns without waiting
on any API. `make pull` only refetches sources whose file is missing.
`python src/01_pull.py --only=eci,cpi` refreshes one source. USAspending takes
about twenty seconds a page, which is why that flag exists.

| Target | What it does |
|---|---|
| `make validate` | Data quality report |
| `make backtest` | Settle the assumption against 17 bid years |
| `make bootstrap` | Confidence intervals and the block-length comparison |
| `make montecarlo` | Variance shares, the ±20% rate test, price to win |
| `make xlsx` | The Excel pricing model |
| `make dashboard` | Dashboard and chart images |
| `make memo` | The earlier two-page memo (overwrites `reports/memo.pdf`) |
| `make compliance` | The compliance matrix |
| `make test` | 32 tests |

## Layout

```
src/
  config.py                      every assumption, one file
  costmodel.py                   the build-up, defined once
  escalation.py                  index levels to escalation factors
  01_pull.py                     BLS, GSA, USAspending
  02_validate.py                 data quality
  03b_backtest.py                17 bid years, 5 strategies
  03c_bootstrap.py               intervals and the block-length comparison
  03d_montecarlo.py              variance shares, rate test, price to win
  05_build_pricing_model_xlsx.py the workbook
  06_build_dashboard.py          dashboard and chart images
  07_build_memo.py               the earlier two-page memo
  08_build_compliance_matrix.py  the compliance matrix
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
