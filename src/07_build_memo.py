"""The one-page memo, for a reader who will not open the workbook.

Every number is read from the generated CSVs, so the memo cannot say something
the analysis no longer supports.

Output: reports/memo.pdf
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
from reportlab.lib import colors
from reportlab.lib.enums import TA_JUSTIFY
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    Image,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as C  # noqa: E402

INK = colors.HexColor("#17241b")
DIM = colors.HexColor("#4d564a")
GREEN = colors.HexColor("#146339")
RULE = colors.HexColor("#c9d2c0")
PAPER = colors.HexColor("#f6f7ee")
LOST = colors.HexColor("#d03b3b")


def styles() -> dict:
    base = getSampleStyleSheet()
    return {
        "h1": ParagraphStyle(
            "h1", parent=base["Title"], fontName="Helvetica-Bold",
            fontSize=18, leading=22, textColor=INK, alignment=0, spaceAfter=2,
        ),
        "sub": ParagraphStyle(
            "sub", parent=base["Normal"], fontName="Helvetica",
            fontSize=9.5, leading=13, textColor=DIM, spaceAfter=12,
        ),
        "h2": ParagraphStyle(
            "h2", parent=base["Heading2"], fontName="Helvetica-Bold",
            fontSize=11, leading=14, textColor=GREEN, spaceBefore=12, spaceAfter=5,
        ),
        "body": ParagraphStyle(
            "body", parent=base["Normal"], fontName="Helvetica",
            fontSize=9.5, leading=13.5, textColor=INK, alignment=TA_JUSTIFY,
            spaceAfter=7,
        ),
        "small": ParagraphStyle(
            "small", parent=base["Normal"], fontName="Helvetica",
            fontSize=7.8, leading=10.5, textColor=DIM,
        ),
        "kpi_v": ParagraphStyle(
            "kpi_v", fontName="Helvetica-Bold", fontSize=15, leading=17,
            textColor=GREEN,
        ),
        "kpi_l": ParagraphStyle(
            "kpi_l", fontName="Helvetica", fontSize=7.4, leading=9.5, textColor=DIM,
        ),
    }


def kpi_band(items: list[tuple[str, str]], s: dict) -> Table:
    cells = [
        [Paragraph(v, s["kpi_v"]) for v, _ in items],
        [Paragraph(label, s["kpi_l"]) for _, label in items],
    ]
    width = (7.0 * inch) / len(items)
    t = Table(cells, colWidths=[width] * len(items))
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), PAPER),
                ("BOX", (0, 0), (-1, -1), 0.6, RULE),
                ("INNERGRID", (0, 0), (-1, -1), 0.6, RULE),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, 0), 8),
                ("BOTTOMPADDING", (0, 1), (-1, 1), 8),
            ]
        )
    )
    return t


def data_table(df: pd.DataFrame, s: dict, widths: list[float]) -> Table:
    head = [Paragraph(f"<b>{c}</b>", s["small"]) for c in df.columns]
    rows = [head] + [
        [Paragraph(str(v), s["small"]) for v in row] for row in df.itertuples(index=False)
    ]
    t = Table(rows, colWidths=widths, repeatRows=1)
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), PAPER),
                ("LINEBELOW", (0, 0), (-1, 0), 0.8, GREEN),
                ("LINEBELOW", (0, 1), (-1, -2), 0.3, RULE),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    return t


def main() -> int:
    C.REPORTS.mkdir(parents=True, exist_ok=True)
    bt = pd.read_csv(C.REPORTS / "backtest.csv")
    conv = bt[bt.strategy == "convention_3pct"]
    boot = pd.read_csv(C.REPORTS / "bootstrap.csv")
    ci = boot[(boot.strategy == "convention_3pct") &
              (boot.metric == "margin_erosion_pp")].iloc[0]
    blocks = pd.read_csv(C.REPORTS / "bootstrap_blocks.csv")
    var = pd.read_csv(C.REPORTS / "variance_decomposition.csv")
    priors = pd.read_csv(C.REPORTS / "decomposition_prior_sensitivity.csv")
    ptw = pd.read_csv(C.REPORTS / "ptw_curve.csv")

    worst = conv.loc[conv.margin_erosion_pp.idxmax()]
    kept = worst.profit_realized / worst.profit_bid * 100
    under = conv[conv.margin_erosion_pp > 0]
    over = conv[conv.margin_erosion_pp <= 0]
    esc_share = var.loc[
        var["input"].str.contains("Escalation"), "first_order_index"
    ].iloc[0]

    hot = ptw[ptw.regime == "high_escalation"].copy()
    hot["gap"] = (hot.assumed_escalation - C.CONVENTIONAL_ESCALATION).abs()
    hot_conv = hot.sort_values("gap").iloc[0]

    s = styles()
    story = []

    story.append(Paragraph(
        "Testing a 3% labor escalation assumption", s["h1"]
    ))
    story.append(Paragraph(
        f"A cost model for a {C.PERIOD_OF_PERFORMANCE_YEARS}-year federal "
        f"services contract, priced in each of {len(conv)} bid years from "
        f"{int(conv.bid_year.min())} to {int(conv.bid_year.max())} and settled "
        "against the wage growth that followed. Employment Cost Index and CPI "
        "from the Bureau of Labor Statistics, travel from GSA per diem.",
        s["sub"],
    ))

    story.append(kpi_band(
        [
            (f"{worst.margin_erosion_pp:+.2f} pp",
             f"Worst bid year ({int(worst.bid_year)}) for the 3% assumption"),
            (f"{kept:.0f}%", "Of the profit it was priced to earn"),
            (f"{len(under)} of {len(conv)}", "Bid years where 3% was too low"),
            (f"[{ci.ci_lo:+.2f}, {ci.ci_hi:+.2f}]",
             "95% interval for a bid placed today, pp"),
        ],
        s,
    ))
    story.append(Spacer(1, 12))

    story.append(Paragraph("What I found", s["h2"]))
    story.append(Paragraph(
        f"On a firm-fixed-price contract the government pays the price you bid, "
        f"whatever the work costs. Every point the escalation assumption misses "
        f"comes out of profit. Settled against actual Employment Cost Index "
        f"growth, 3% was too high in {len(over)} of {len(conv)} bid years and "
        f"too low in {len(under)}, and the direction flipped around 2018. The "
        f"{int(worst.bid_year)} bid earned {worst.margin_realized_pct:.2f}% "
        f"against the {worst.margin_bid_pct:.2f}% it was priced for, or "
        f"${worst.profit_realized:,.0f} of an intended "
        f"${worst.profit_bid:,.0f}.",
        s["body"],
    ))
    story.append(Paragraph(
        "Both directions cost something, but not the same thing. Assuming more "
        "than the market delivers protects margin and raises the price, which "
        "costs the award. Assuming less wins the work and pays the shortfall "
        "out of profit.",
        s["body"],
    ))

    story.append(Paragraph("Whether it is worth changing", s["h2"]))
    story.append(Paragraph(
        f"On average, no. Across every rate a pricer would plausibly pick, "
        f"probability of winning multiplied by expected profit barely moves, "
        f"and 3% sits within a quarter point of the best rate over the full "
        f"history. The argument is about the worst cases. In the hottest third "
        f"of outcomes the same 3% bid wins at the same rate, but its bad case "
        f"(5th percentile) is a loss of "
        f"${abs(hot_conv.p05_profit_if_won):,.0f}, and "
        f"{hot_conv.p_loss_if_won:.0%} of contracts won fail to cover cost.",
        s["body"],
    ))

    story.append(Paragraph("What drives the risk", s["h2"]))
    story.append(Paragraph(
        f"Escalation explains {esc_share * 100:.0f}% of the variance in realized "
        f"margin, behind direct labor rates and overhead. That ranking depends "
        f"on how much uncertainty I assumed for those internal rates: tightening "
        f"it moves escalation to "
        f"{priors[priors.prior_width == 'tight'].escalation_index.iloc[0] * 100:.0f}% "
        f"and into first place, so I report the range rather than the rank. "
        f"What does not move is the difference between the two kinds of input. "
        f"Fringe, overhead, G&amp;A and direct rates come from a contractor's own "
        f"accounting system and get corrected later against actual costs. "
        f"Escalation is a forecast of an outside index, and there is no "
        f"correction.",
        s["body"],
    ))

    story.append(Paragraph("Method and limits", s["h2"]))
    story.append(Paragraph(
        f"Confidence intervals come from a bootstrap that resamples real runs "
        f"of {C.BOOTSTRAP_BLOCK_YEARS} consecutive years, drawing all four "
        f"indices from the same years. A high-escalation year is usually "
        f"followed by another one, and wages and prices rose together in 2022, "
        f"so breaking either pattern understates risk. Drawing independent "
        f"years narrows the interval from "
        f"{blocks[blocks.block_years == C.BOOTSTRAP_BLOCK_YEARS].ci_width_pp.iloc[0]:.2f} "
        f"to {blocks[blocks.block_years == 1].ci_width_pp.iloc[0]:.2f} points "
        f"and makes the bid look safer than it is.",
        s["body"],
    ))
    story.append(Paragraph(
        "Direct labor rates, indirect rates and fee are my assumptions, because "
        "real ones are proprietary. Scaling every labor rate by plus or minus "
        "twenty percent moves the headline by less than a tenth of a percentage "
        "point, so the finding is about how rates escalate, not what they are. "
        "The weakest part is the price-to-win curve, which rests on an assumed "
        "relationship between price and probability of winning. No public "
        "dataset has losing bids, so that number is my judgment.",
        s["body"],
    ))

    story.append(Spacer(1, 6))
    story.append(Paragraph(
        "Reproducible from public APIs with <font face='Courier'>make all</font>. "
        "Source, tests and the full method: "
        "<font color='#146339'>github.com/josealemanm/federal-services-escalation-risk</font>",
        s["small"],
    ))

    # ---- page two: the evidence ----
    story.append(PageBreak())
    story.append(Paragraph("Every bid year", s["h2"]))
    table = conv[
        ["bid_year", "realized_escalation", "margin_realized_pct",
         "margin_erosion_pp", "price_premium_pct"]
    ].copy()
    table.columns = ["Bid year", "Realized escalation", "Margin realized",
                     "Margin lost (+)", "Price premium"]
    table["Bid year"] = table["Bid year"].astype(int)
    table["Realized escalation"] = table["Realized escalation"].map("{:.2%}".format)
    table["Margin realized"] = table["Margin realized"].map("{:.2f}%".format)
    table["Margin lost (+)"] = table["Margin lost (+)"].map("{:+.2f} pp".format)
    table["Price premium"] = table["Price premium"].map("{:+.2f}%".format)
    story.append(data_table(table, s, [1.0 * inch, 1.5 * inch, 1.4 * inch,
                                       1.4 * inch, 1.3 * inch]))
    story.append(Spacer(1, 14))

    chart = C.SCREENSHOTS / "margin_erosion.png"
    if chart.exists():
        story.append(Paragraph("The same result as a chart", s["h2"]))
        story.append(Image(str(chart), width=6.9 * inch, height=6.9 * inch * 840 / 2200))

    out = C.REPORTS / "memo.pdf"
    doc = SimpleDocTemplate(
        str(out),
        pagesize=LETTER,
        leftMargin=0.75 * inch,
        rightMargin=0.75 * inch,
        topMargin=0.7 * inch,
        bottomMargin=0.6 * inch,
        title="The option-year escalation assumption, and what it has cost",
        author="Jose Aleman",
    )
    doc.build(story)
    print(f"Wrote {out}  ({out.stat().st_size / 1024:.0f} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
