# Backtest summary

Bid years 2005-2021, 5-year period of performance, settled on realized eci_wages.

## The convention, year by year

| Bid year | Assumed | Realized | Margin bid | Margin realized | Erosion (pp) | Price premium |
|---|---|---|---|---|---|---|
| 2005 | 3.00% | 2.70% | 6.54% | 6.46% | +0.08 | -0.08% |
| 2006 | 3.00% | 2.39% | 6.54% | 6.99% | -0.44 | +0.48% |
| 2007 | 3.00% | 1.95% | 6.54% | 8.03% | -1.49 | +1.62% |
| 2008 | 3.00% | 1.67% | 6.54% | 9.00% | -2.46 | +2.70% |
| 2009 | 3.00% | 1.74% | 6.54% | 8.71% | -2.17 | +2.38% |
| 2010 | 3.00% | 1.84% | 6.54% | 8.49% | -1.95 | +2.13% |
| 2011 | 3.00% | 2.00% | 6.54% | 8.49% | -1.95 | +2.13% |
| 2012 | 3.00% | 2.13% | 6.54% | 8.45% | -1.91 | +2.08% |
| 2013 | 3.00% | 2.30% | 6.54% | 8.29% | -1.74 | +1.90% |
| 2014 | 3.00% | 2.55% | 6.54% | 8.04% | -1.49 | +1.62% |
| 2015 | 3.00% | 2.73% | 6.54% | 7.66% | -1.12 | +1.21% |
| 2016 | 3.00% | 2.87% | 6.54% | 7.27% | -0.73 | +0.79% |
| 2017 | 3.00% | 3.24% | 6.54% | 6.85% | -0.31 | +0.33% |
| 2018 | 3.00% | 3.79% | 6.54% | 6.26% | +0.29 | -0.30% |
| 2019 | 3.00% | 4.20% | 6.54% | 5.19% | +1.35 | -1.42% |
| 2020 | 3.00% | 4.46% | 6.54% | 3.82% | +2.72 | -2.83% |
| 2021 | 3.00% | 4.32% | 6.54% | 3.46% | +3.08 | -3.19% |

## Which way it went wrong

- Realized escalation exceeded 3% in 5 of 17 bid years; the worst cost 3.08 points of margin.
- It fell short in 12 of 17 bid years; the largest resulting price premium was 2.70%.

## Strategies compared

| Strategy | Mean erosion (pp) | Worst erosion (pp) | Mean price premium |
|---|---|---|---|
| aggressive_4pct | -2.28 | +1.34 | +2.53% |
| convention_3pct | -0.60 | +3.08 | +0.68% |
| foresight | -0.21 | +0.80 | +0.22% |
| trailing_3yr | +0.38 | +3.13 | -0.38% |
| conservative_2pct | +1.10 | +4.85 | -1.13% |
