# Data quality report

## What was pulled

| Source | Detail | Rows | Pulled (UTC) |
|---|---|---|---|
| BLS | ECI levels and 12-month changes, 2002-2026 | 980 | 2026-09-23T17:09:18+00:00 |
| BLS | CPI-U all items, monthly | 295 | 2026-09-23T17:09:20+00:00 |
| GSA | per diem, FY2025, 5 cities | 7 | 2026-09-23T17:09:26+00:00 |
| USAspending | FY2019-2024 awards | 2,449 | 2026-09-23T17:25:12+00:00 |

## Index coverage

- **ECI index levels**: 5 series, 2001-2025 usable, 5 year-series with a missing period.
- **CPI-U**: 1 series, 2002-2025 usable, 2 year-series with a missing period.

### Years missing a period

| Series | Year | Periods | Expected | Used in the analysis |
|---|---|---|---|---|
| cpi_all_items | 2025 | 11 | 12 | yes |
| cpi_all_items | 2026 | 8 | 12 | no |
| eci_benefits | 2026 | 2 | 4 | no |
| eci_prof_business | 2026 | 2 | 4 | no |
| eci_service_providing | 2026 | 2 | 4 | no |
| eci_total_comp | 2026 | 2 | 4 | no |
| eci_wages | 2026 | 2 | 4 | no |

October 2025 CPI is the one gap that is not simply an incomplete current year. BLS suspended price collection that month during the lapse in appropriations and did not estimate the index afterward, so the value does not exist and never will. The 2025 annual average is taken over the eleven published months. CPI drives only non-labor escalation, which the backtest attributes roughly 11% of the total miss, so the effect on the finding is immaterial; the alternative, dropping 2025, would have cost the backtest its most informative bid year.

## Escalation actually used

| Series | Years | First | Last | Mean annual change | Min | Max |
|---|---|---|---|---|---|---|
| cpi_all_items | 24 | 2002 | 2025 | 2.58% | -0.36% | 8.00% |
| eci_benefits | 25 | 2001 | 2025 | 3.07% | 1.24% | 6.85% |
| eci_prof_business | 25 | 2001 | 2025 | 2.82% | 1.51% | 4.54% |
| eci_service_providing | 25 | 2001 | 2025 | 2.93% | 1.50% | 5.29% |
| eci_total_comp | 25 | 2001 | 2025 | 2.91% | 1.43% | 5.16% |
| eci_wages | 25 | 2001 | 2025 | 2.85% | 1.57% | 5.25% |

## Travel rates

| City | Lodging (mean) | Lodging range | M&IE |
|---|---|---|---|
| Atlanta, GA | $186 | $182-$197 | $86 |
| Denver, CO | $172 | $145-$194 | $86 |
| Reston, VA | $174 | $149-$196 | $86 |
| Sacramento, CA | $150 | $150-$150 | $86 |
| Washington, DC | $234 | $183-$276 | $92 |

## Federal professional services awards

- 2,449 awards across FY2019-FY2024 in NAICS 541611, 541618, 541690, 541720, 541511, totalling $500.1B.
- **This is not a random sample.** The query sorts by award amount descending and takes the first few pages of each fiscal year, so it is the large end of the market, not the middle of it. The median award here is $81,961,362, which says what a big professional services award looks like and says nothing about a typical one.
- 2,445 have a usable period of performance: median 5.4 years, 89% running three years or longer. Duration is the one statistic the size bias does not obviously distort, and it is the reason this project prices a 5-year period of performance rather than a one-year one.
- Everything here is context. No finding in this project depends on the award data.
