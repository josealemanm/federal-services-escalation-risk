"""Data quality: what was pulled, what is missing, and what was done about it.

Nothing downstream reads this. It exists so a reviewer can see the gaps before
trusting the numbers, including the one real hole in the record -- October
2025 CPI, which BLS never published.

Output: reports/data_quality_report.md, reports/data_quality_summary.csv
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as C  # noqa: E402
from escalation import (  # noqa: E402
    MIN_MONTHLY_PERIODS,
    MIN_QUARTERLY_PERIODS,
    annual_index,
)


def check_series(raw: pd.DataFrame, names: list[str], cadence: str) -> pd.DataFrame:
    """Per series and year: how many periods arrived, and whether the year is usable."""
    expected = 4 if cadence == "quarterly" else 12
    minimum = MIN_QUARTERLY_PERIODS if cadence == "quarterly" else MIN_MONTHLY_PERIODS
    df = raw[raw["series"].isin(names)]
    counts = (
        df.groupby(["series", "year"], as_index=False)
        .agg(periods=("value", "count"), lo=("value", "min"), hi=("value", "max"))
    )
    counts["expected"] = expected
    counts["complete"] = counts["periods"] == expected
    counts["usable"] = counts["periods"] >= minimum
    counts["cadence"] = cadence
    return counts


def main() -> int:
    C.REPORTS.mkdir(parents=True, exist_ok=True)
    lines: list[str] = []
    a = lines.append
    frames: list[pd.DataFrame] = []

    a("# Data quality report")
    a("")
    manifest_path = C.REPORTS / "pull_manifest.csv"
    if manifest_path.exists():
        man = pd.read_csv(manifest_path)
        a("## What was pulled")
        a("")
        a("| Source | Detail | Rows | Pulled (UTC) |")
        a("|---|---|---|---|")
        for _, r in man.iterrows():
            a(
                f"| {r['source']} | {r['detail']} | {int(r['rows']):,} | "
                f"{r.get('pulled_at_utc', '')} |"
            )
        a("")

    # ---- BLS coverage ----
    eci = pd.read_parquet(C.DATA_RAW / "eci.parquet")
    cpi = pd.read_parquet(C.DATA_RAW / "cpi.parquet")
    eci_levels = check_series(eci, list(C.ECI_SERIES), "quarterly")
    cpi_levels = check_series(cpi, list(C.CPI_SERIES), "monthly")
    frames += [eci_levels, cpi_levels]

    a("## Index coverage")
    a("")
    for label, chk in (("ECI index levels", eci_levels), ("CPI-U", cpi_levels)):
        usable = chk[chk["usable"]]
        a(
            f"- **{label}**: {chk['series'].nunique()} series, "
            f"{int(usable['year'].min())}-{int(usable['year'].max())} usable, "
            f"{len(chk) - int(chk['complete'].sum())} year-series with a missing period."
        )
    a("")

    gaps = pd.concat([eci_levels, cpi_levels])
    incomplete = gaps[~gaps["complete"]].sort_values(["series", "year"])
    if not incomplete.empty:
        a("### Years missing a period")
        a("")
        a("| Series | Year | Periods | Expected | Used in the analysis |")
        a("|---|---|---|---|---|")
        for _, r in incomplete.iterrows():
            a(
                f"| {r['series']} | {int(r['year'])} | {int(r['periods'])} | "
                f"{int(r['expected'])} | {'yes' if r['usable'] else 'no'} |"
            )
        a("")
        a(
            "October 2025 CPI is the one gap that is not simply an incomplete "
            "current year. BLS suspended price collection that month during the "
            "lapse in appropriations and did not estimate the index afterward, "
            "so the value does not exist and never will. The 2025 annual average "
            "is taken over the eleven published months. CPI drives only non-labor "
            "escalation, which the backtest attributes roughly 11% of the total "
            "miss, so the effect on the finding is immaterial; the alternative, "
            "dropping 2025, would have cost the backtest its most informative "
            "bid year."
        )
        a("")

    # ---- what the analysis ends up using ----
    idx = pd.concat(
        [
            annual_index(eci, list(C.ECI_SERIES)),
            annual_index(cpi, list(C.CPI_SERIES)),
        ]
    )
    a("## Escalation actually used")
    a("")
    a("| Series | Years | First | Last | Mean annual change | Min | Max |")
    a("|---|---|---|---|---|---|---|")
    for series, g in idx.groupby("series"):
        y = g.dropna(subset=["yoy"])
        a(
            f"| {series} | {len(g)} | {int(g.year.min())} | {int(g.year.max())} | "
            f"{y.yoy.mean() * 100:.2f}% | {y.yoy.min() * 100:.2f}% | "
            f"{y.yoy.max() * 100:.2f}% |"
        )
    a("")

    # ---- per diem ----
    pd_path = C.DATA_RAW / "perdiem.parquet"
    if pd_path.exists():
        per = pd.read_parquet(pd_path)
        a("## Travel rates")
        a("")
        a("| City | Lodging (mean) | Lodging range | M&IE |")
        a("|---|---|---|---|")
        for _, r in per.groupby(["city", "state"], as_index=False).mean(
            numeric_only=True
        ).iterrows():
            a(
                f"| {r['city']}, {r['state']} | ${r['lodging_mean']:.0f} | "
                f"${r['lodging_low']:.0f}-${r['lodging_high']:.0f} | ${r['mie']:.0f} |"
            )
        a("")

    # ---- awards ----
    aw_path = C.DATA_RAW / "awards.parquet"
    if aw_path.exists():
        aw = pd.read_parquet(aw_path)
        valid = aw[(aw["pop_years"] > 0) & (aw["pop_years"] < 30)]
        a("## Federal professional services awards")
        a("")
        a(
            f"- {len(aw):,} awards across FY{min(C.USASPENDING_FY)}"
            f"-FY{max(C.USASPENDING_FY)} in NAICS {', '.join(C.NAICS_CODES)}, "
            f"totalling ${aw['amount'].sum() / 1e9:,.1f}B."
        )
        a(
            "- **This is not a random sample.** The query sorts by award amount "
            "descending and takes the first few pages of each fiscal year, so it "
            "is the large end of the market, not the middle of it. The median "
            f"award here is ${valid['amount'].median():,.0f}, which says what a "
            "big professional services award looks like and says nothing about a "
            "typical one."
        )
        a(
            f"- {len(valid):,} have a usable period of performance: median "
            f"{valid['pop_years'].median():.1f} years, "
            f"{(valid['pop_years'] >= 3).mean() * 100:.0f}% running three years "
            "or longer. Duration is the one statistic the size bias does not "
            "obviously distort, and it is the reason this project prices a "
            f"{C.PERIOD_OF_PERFORMANCE_YEARS}-year period of performance rather "
            "than a one-year one."
        )
        a(
            "- Everything here is context. No finding in this project depends on "
            "the award data."
        )
        a("")
        frames.append(
            pd.DataFrame(
                [
                    {
                        "series": "usaspending_awards",
                        "year": fy,
                        "periods": int((aw["fiscal_year"] == fy).sum()),
                        "expected": 0,
                        "complete": True,
                        "usable": True,
                        "cadence": "annual",
                    }
                    for fy in sorted(aw["fiscal_year"].unique())
                ]
            )
        )

    text = "\n".join(lines)
    (C.REPORTS / "data_quality_report.md").write_text(text, encoding="utf-8")
    pd.concat(frames, ignore_index=True).to_csv(
        C.REPORTS / "data_quality_summary.csv", index=False
    )
    print(text)
    print(f"\nWrote {C.REPORTS / 'data_quality_report.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
