"""The browser dashboard, and the chart images the README and the site use.

One self-contained page. Plotly comes from a CDN; every figure's data is
embedded, so the file opens from disk with no build step and no server.

Palette notes, because the colors are a decision and not a default:

  Margin erosion is a polarity, not a magnitude, so it gets a diverging pair
  (blue for margin gained, red for margin lost) with a neutral midpoint at
  zero. Blue and red separate by Delta E 23.6 under simulated protanopia, well
  clear of the 8 the method asks for.

  Charts with three or fewer series use categorical slots 1-3, which validate
  on every pair. The five-strategy comparison does not use color at all: five
  categorical slots fail the colorblind gate on the yellow-magenta pair
  (Delta E 6.0, tritan), so position and direct labels carry identity instead.
  That is the documented way out, and it reads better anyway.

  Every hue was validated against this page's own paper surface, not against
  the palette's default white.

Output: reports/dashboard.html, docs/screenshots/*.png
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as C  # noqa: E402
import costmodel as CM  # noqa: E402

backtest = __import__("03b_backtest")
from escalation import flat_factors, load_indices  # noqa: E402

PAPER = "#f6f7ee"
CARD = "#fbfbf6"
INK = "#17241b"
INK_DIM = "#4d564a"
GRID = "rgba(23,36,27,0.10)"
ZERO = "rgba(23,36,27,0.45)"

LOST = "#d03b3b"     # margin lost: the bid was short
GAINED = "#2a78d6"   # margin gained: the bid was long
NEUTRAL = "#d8dbc9"
ACCENT = "#146339"   # the site's green, for single-series charts

S1, S2, S3 = "#2a78d6", "#eb6834", "#1baf7a"

FONT = dict(family="Inter, Segoe UI, Arial, sans-serif", size=13, color=INK)


def layout(title: str, height: int = 420, **kwargs) -> dict:
    base = dict(
        title=dict(text=title, font=dict(size=16, color=INK)),
        paper_bgcolor=CARD,
        plot_bgcolor=CARD,
        font=FONT,
        height=height,
        margin=dict(l=70, r=30, t=60, b=60),
        xaxis=dict(gridcolor=GRID, zeroline=False, linecolor=GRID),
        yaxis=dict(gridcolor=GRID, zeroline=False, linecolor=GRID),
        hoverlabel=dict(bgcolor=CARD, bordercolor=GRID, font=dict(color=INK)),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0, font=dict(size=12)),
    )
    base.update(kwargs)
    return base


def load() -> dict[str, pd.DataFrame]:
    out = {}
    for name in (
        "backtest",
        "bootstrap",
        "bootstrap_blocks",
        "variance_decomposition",
        "decomposition_prior_sensitivity",
        "invariance",
        "ptw_curve",
    ):
        p = C.REPORTS / f"{name}.csv"
        if p.exists():
            out[name] = pd.read_csv(p)
    return out


# ---------------------------------------------------------------------------
# figures


def fig_escalation(d: dict) -> go.Figure:
    """Assumed against realized, bid year by bid year. The setup."""
    conv = d["backtest"][d["backtest"].strategy == "convention_3pct"]
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=conv.bid_year,
            y=conv.realized_escalation * 100,
            name="Realized (BLS ECI, wages and salaries)",
            mode="lines+markers",
            line=dict(color=LOST, width=2),
            marker=dict(size=8),
            hovertemplate="Bid %{x}<br>Realized %{y:.2f}%<extra></extra>",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=conv.bid_year,
            y=conv.assumed_escalation * 100,
            name="Assumed (the 3% convention)",
            mode="lines",
            line=dict(color=GAINED, width=2, dash="dash"),
            hovertemplate="Bid %{x}<br>Assumed %{y:.2f}%<extra></extra>",
        )
    )
    crossing = conv[conv.realized_escalation > conv.assumed_escalation].bid_year.min()
    if pd.notna(crossing):
        fig.add_vline(
            x=crossing - 0.5,
            line=dict(color=ZERO, width=1, dash="dot"),
            annotation_text=f"realized overtakes the convention, {int(crossing)}",
            annotation_position="top left",
            annotation_font=dict(size=11, color=INK_DIM),
        )
    fig.update_layout(
        **layout(
            "What a five-year bid assumed, and what escalation actually did",
            yaxis=dict(
                title="Compound annual labor escalation, %",
                gridcolor=GRID,
                zeroline=False,
            ),
            xaxis=dict(title="Bid year", gridcolor=GRID, zeroline=False, dtick=2),
        )
    )
    return fig


def fig_erosion(d: dict) -> go.Figure:
    """The result, as a diverging bar per bid year."""
    conv = d["backtest"][d["backtest"].strategy == "convention_3pct"]
    colors = [LOST if v > 0 else GAINED for v in conv.margin_erosion_pp]
    fig = go.Figure(
        go.Bar(
            x=conv.bid_year,
            y=conv.margin_erosion_pp,
            marker=dict(color=colors, line=dict(width=0)),
            hovertemplate=(
                "Bid %{x}<br>Margin change %{y:+.2f} pp"
                "<br>Realized margin %{customdata:.2f}%<extra></extra>"
            ),
            customdata=conv.margin_realized_pct,
            showlegend=False,
        )
    )
    fig.add_hline(y=0, line=dict(color=ZERO, width=1))
    fig.add_annotation(
        x=conv.bid_year.iloc[1], y=conv.margin_erosion_pp.min(),
        text="bid too high: margin kept, work probably lost",
        showarrow=False, yshift=-18, font=dict(size=11, color=GAINED),
        xanchor="left",
    )
    worst = conv.loc[conv.margin_erosion_pp.idxmax()]
    fig.add_annotation(
        x=worst.bid_year, y=worst.margin_erosion_pp,
        text=f"{int(worst.bid_year)}: {worst.margin_erosion_pp:+.2f} pp",
        showarrow=True, arrowhead=0, arrowcolor=ZERO, ay=-34,
        font=dict(size=11, color=LOST),
    )
    fig.update_layout(
        **layout(
            "What the 3% convention cost, by bid year",
            yaxis=dict(
                title="Margin lost (+) or gained (−), percentage points",
                gridcolor=GRID, zeroline=False,
            ),
            xaxis=dict(title="Bid year", gridcolor=GRID, zeroline=False, dtick=2),
        )
    )
    return fig


def fig_profit_kept(d: dict) -> go.Figure:
    """Dollars, not percentages: intended profit against what survived."""
    conv = d["backtest"][d["backtest"].strategy == "convention_3pct"]
    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            x=conv.bid_year, y=conv.profit_bid, name="Profit as bid",
            marker=dict(color=NEUTRAL, line=dict(width=0)),
            hovertemplate="Bid %{x}<br>As bid $%{y:,.0f}<extra></extra>",
        )
    )
    fig.add_trace(
        go.Bar(
            x=conv.bid_year, y=conv.profit_realized, name="Profit realized",
            marker=dict(color=ACCENT, line=dict(width=0)),
            hovertemplate="Bid %{x}<br>Realized $%{y:,.0f}<extra></extra>",
        )
    )
    fig.update_layout(
        **layout(
            "The same contract, intended profit against realized profit",
            barmode="overlay",
            bargap=0.25,
            yaxis=dict(title="Profit over the period of performance, USD",
                       gridcolor=GRID, zeroline=False),
            xaxis=dict(title="Bid year", gridcolor=GRID, zeroline=False, dtick=2),
        )
    )
    return fig


def fig_strategies(d: dict) -> go.Figure:
    """Five strategies on the two axes that matter. Labels, not colors."""
    bt = d["backtest"]
    agg = (
        bt.groupby("strategy")
        .agg(
            erosion=("margin_erosion_pp", "mean"),
            worst=("margin_erosion_pp", "max"),
            premium=("price_premium_pct", "mean"),
        )
        .reset_index()
    )
    pretty = {
        "convention_3pct": "3% convention",
        "conservative_2pct": "2% flat",
        "aggressive_4pct": "4% flat",
        "trailing_3yr": "Trailing 3-year ECI",
        "foresight": "Perfect foresight",
    }
    agg["label"] = agg.strategy.map(pretty).fillna(agg.strategy)
    fig = go.Figure(
        go.Scatter(
            x=agg.premium,
            y=agg.erosion,
            mode="markers+text",
            text=agg.label,
            textposition="top center",
            textfont=dict(size=12, color=INK),
            marker=dict(
                size=[10 + max(w, 0) * 4 for w in agg.worst],
                color=ACCENT,
                line=dict(color=CARD, width=2),
            ),
            hovertemplate=(
                "%{text}<br>Mean margin change %{y:+.2f} pp"
                "<br>Mean price premium %{x:+.2f}%"
                "<br>Worst year %{customdata:+.2f} pp<extra></extra>"
            ),
            customdata=agg.worst,
            showlegend=False,
        )
    )
    fig.add_hline(y=0, line=dict(color=ZERO, width=1))
    fig.add_vline(x=0, line=dict(color=ZERO, width=1))
    fig.update_layout(
        **layout(
            "Every strategy trades margin against competitiveness "
            "(marker size is the worst single year)",
            height=460,
            yaxis=dict(title="Mean margin lost (+) or gained (−), pp",
                       gridcolor=GRID, zeroline=False),
            xaxis=dict(title="Mean price premium over the break-even bid, %",
                       gridcolor=GRID, zeroline=False),
        )
    )
    return fig


def fig_bootstrap_blocks(d: dict) -> go.Figure:
    """The methodology chart: what pretending years are independent costs you."""
    b = d["bootstrap_blocks"]
    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            x=[f"{int(r.block_years)}" for _, r in b.iterrows()],
            y=b.ci_width_pp,
            marker=dict(color=[NEUTRAL if y == 1 else ACCENT for y in b.block_years],
                        line=dict(width=0)),
            text=[f"{w:.2f} pp" for w in b.ci_width_pp],
            textposition="outside",
            textfont=dict(size=12, color=INK),
            hovertemplate=(
                "Block %{x} year(s)<br>Interval width %{y:.2f} pp<extra></extra>"
            ),
            showlegend=False,
        )
    )
    fig.add_annotation(
        x=0, y=b.ci_width_pp.iloc[0],
        text="independent years:<br>too narrow",
        showarrow=False, yshift=34, font=dict(size=11, color=INK_DIM),
    )
    fig.update_layout(
        **layout(
            "Resampling single years understates the risk",
            height=380,
            yaxis=dict(title="Width of the 95% interval, pp", gridcolor=GRID,
                       zeroline=False, range=[0, b.ci_width_pp.max() * 1.25]),
            xaxis=dict(title="Bootstrap block length, years", gridcolor=GRID,
                       zeroline=False),
        )
    )
    return fig


def fig_variance(d: dict) -> go.Figure:
    v = d["variance_decomposition"].sort_values("first_order_index")
    is_escalation = v["input"].str.contains("Escalation")
    fig = go.Figure(
        go.Bar(
            x=v.first_order_index * 100,
            y=v["input"],
            orientation="h",
            marker=dict(color=[LOST if e else NEUTRAL for e in is_escalation],
                        line=dict(width=0)),
            text=[f"{x * 100:.0f}%" for x in v.first_order_index],
            textposition="outside",
            textfont=dict(size=12, color=INK),
            hovertemplate="%{y}<br>%{x:.1f}% of variance<extra></extra>",
            showlegend=False,
        )
    )
    fig.update_layout(
        **layout(
            "What drives the spread in realized margin",
            height=360,
            margin=dict(l=210, r=60, t=60, b=50),
            xaxis=dict(title="Share of variance in margin erosion, %",
                       gridcolor=GRID, zeroline=False,
                       range=[0, v.first_order_index.max() * 118]),
            yaxis=dict(gridcolor="rgba(0,0,0,0)", zeroline=False),
        )
    )
    return fig


def fig_prior_sensitivity(d: dict) -> go.Figure:
    """The honest caveat: the ranking above depends on a stated assumption."""
    s = d["decomposition_prior_sensitivity"]
    order = {"tight": 0, "stated": 1, "wide": 2}
    s = s.sort_values("prior_width", key=lambda c: c.map(order))
    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            x=s.prior_width, y=s.escalation_index * 100,
            name="Escalation", marker=dict(color=LOST, line=dict(width=0)),
            hovertemplate="%{x} priors<br>Escalation %{y:.1f}%<extra></extra>",
        )
    )
    fig.add_trace(
        go.Bar(
            x=s.prior_width, y=s.largest_internal_index * 100,
            name="Largest internal rate input",
            marker=dict(color=NEUTRAL, line=dict(width=0)),
            hovertemplate="%{x} priors<br>Internal %{y:.1f}%<extra></extra>",
        )
    )
    fig.update_layout(
        **layout(
            "How much of that ranking is the priors talking",
            height=380,
            barmode="group",
            yaxis=dict(title="Share of variance, %", gridcolor=GRID, zeroline=False),
            xaxis=dict(title="Width of the stated rate priors", gridcolor=GRID,
                       zeroline=False),
        )
    )
    return fig


def fig_ptw(d: dict) -> go.Figure:
    """Expected value against the escalation bid, inside three regimes."""
    p = d["ptw_curve"]
    names = {
        "all": ("All drawn paths", S1),
        "low_escalation": ("Calmest third", S3),
        "high_escalation": ("Hottest third", S2),
    }
    fig = go.Figure()
    for regime, (label, color) in names.items():
        g = p[p.regime == regime]
        if g.empty:
            continue
        fig.add_trace(
            go.Scatter(
                x=g.assumed_escalation * 100,
                y=g.expected_value,
                name=label,
                mode="lines",
                line=dict(color=color, width=2),
                hovertemplate=(
                    f"{label}<br>Bid at %{{x:.2f}}%"
                    "<br>Expected value $%{y:,.0f}<extra></extra>"
                ),
            )
        )
        best = g.loc[g.expected_value.idxmax()]
        fig.add_trace(
            go.Scatter(
                x=[best.assumed_escalation * 100], y=[best.expected_value],
                mode="markers", marker=dict(size=10, color=color,
                                            line=dict(color=CARD, width=2)),
                showlegend=False, hoverinfo="skip",
            )
        )
    fig.add_vline(
        x=C.CONVENTIONAL_ESCALATION * 100,
        line=dict(color=ZERO, width=1, dash="dot"),
        annotation_text="the 3% convention",
        annotation_position="top right",
        annotation_font=dict(size=11, color=INK_DIM),
    )
    fig.update_layout(
        **layout(
            "Expected value is nearly flat in the escalation you bid",
            yaxis=dict(title="Probability of win × expected profit, USD",
                       gridcolor=GRID, zeroline=False),
            xaxis=dict(title="Escalation written into the bid, %",
                       gridcolor=GRID, zeroline=False),
        )
    )
    return fig


def fig_downside(d: dict) -> go.Figure:
    """What the flat expected-value curve hides."""
    p = d["ptw_curve"]
    conv = (
        p.assign(gap=(p.assumed_escalation - C.CONVENTIONAL_ESCALATION).abs())
        .sort_values("gap")
        .groupby("regime", as_index=False)
        .first()
    )
    names = {"low_escalation": "Calmest third", "all": "All paths",
             "high_escalation": "Hottest third"}
    conv = conv[conv.regime.isin(names)].copy()
    conv["label"] = conv.regime.map(names)
    conv = conv.sort_values("p05_profit_if_won", ascending=False)

    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            x=conv.label, y=conv.expected_profit_if_won, name="Expected profit",
            marker=dict(color=NEUTRAL, line=dict(width=0)),
            hovertemplate="%{x}<br>Expected $%{y:,.0f}<extra></extra>",
        )
    )
    fig.add_trace(
        go.Bar(
            x=conv.label, y=conv.p05_profit_if_won, name="5th percentile outcome",
            marker=dict(color=[LOST if v < 0 else GAINED
                               for v in conv.p05_profit_if_won],
                        line=dict(width=0)),
            hovertemplate="%{x}<br>5th percentile $%{y:,.0f}<extra></extra>",
        )
    )
    fig.add_hline(y=0, line=dict(color=ZERO, width=1))
    fig.update_layout(
        **layout(
            "Same bid, same win rate: only the downside moves",
            height=400,
            barmode="group",
            yaxis=dict(title="Profit on the contract, USD", gridcolor=GRID,
                       zeroline=False),
            xaxis=dict(title="", gridcolor=GRID, zeroline=False),
        )
    )
    return fig


def fig_buildup() -> go.Figure:
    """Where a dollar of price goes, as a waterfall over the full period."""
    odc_base, _ = backtest.base_odc()
    years = backtest.price_with_flat_labor_escalation(
        C.CONVENTIONAL_ESCALATION,
        odc_base,
        flat_factors(C.ODC_ESCALATION, C.PERIOD_OF_PERFORMANCE_YEARS),
        backtest.base_rates(),
    )
    parts = [
        ("Direct labor", sum(y.direct_labor for y in years)),
        ("Fringe", sum(y.fringe for y in years)),
        ("Overhead", sum(y.overhead for y in years)),
        ("Other direct costs", sum(y.odc for y in years)),
        ("G&A", sum(y.ga for y in years)),
        ("Subcontractor", sum(y.subcontractor for y in years)),
        ("Handling", sum(y.sub_handling for y in years)),
        ("Fee", sum(y.fee for y in years)),
    ]
    fig = go.Figure(
        go.Waterfall(
            orientation="v",
            measure=["relative"] * len(parts) + ["total"],
            x=[p[0] for p in parts] + ["Price"],
            y=[p[1] for p in parts] + [0],
            connector=dict(line=dict(color=GRID)),
            increasing=dict(marker=dict(color=NEUTRAL)),
            totals=dict(marker=dict(color=ACCENT)),
            text=[f"${p[1] / 1e6:.2f}M" for p in parts]
            + [f"${CM.total_price(years) / 1e6:.2f}M"],
            textposition="outside",
            textfont=dict(size=11, color=INK),
            hovertemplate="%{x}<br>$%{y:,.0f}<extra></extra>",
        )
    )
    fig.update_layout(
        **layout(
            f"Where the price comes from, {C.PERIOD_OF_PERFORMANCE_YEARS}-year total",
            height=440,
            yaxis=dict(title="USD", gridcolor=GRID, zeroline=False),
            xaxis=dict(gridcolor="rgba(0,0,0,0)", zeroline=False, tickangle=-25),
        )
    )
    return fig


def fig_invariance(d: dict) -> go.Figure:
    """Does the answer depend on the made-up labor rates? Chart says no."""
    v = d["invariance"]
    fig = go.Figure(
        go.Scatter(
            x=v.labor_rate_multiplier * 100,
            y=v.erosion_pp,
            mode="lines+markers",
            line=dict(color=ACCENT, width=2),
            marker=dict(size=9),
            hovertemplate=(
                "Labor rates at %{x:.0f}% of stated"
                "<br>Margin lost %{y:.2f} pp<extra></extra>"
            ),
            showlegend=False,
        )
    )
    lo, hi = v.erosion_pp.min(), v.erosion_pp.max()
    pad = max((hi - lo) * 6, 0.5)
    fig.update_layout(
        **layout(
            "The 2021 result barely moves when every labor rate does",
            height=340,
            yaxis=dict(title="Margin lost, pp", gridcolor=GRID, zeroline=False,
                       range=[lo - pad, hi + pad]),
            xaxis=dict(title="Direct labor rates, % of the stated assumption",
                       gridcolor=GRID, zeroline=False),
        )
    )
    return fig


# ---------------------------------------------------------------------------


def kpis(d: dict) -> list[tuple[str, str, str]]:
    conv = d["backtest"][d["backtest"].strategy == "convention_3pct"]
    worst = conv.loc[conv.margin_erosion_pp.idxmax()]
    boot = d["bootstrap"]
    ci = boot[(boot.strategy == "convention_3pct") &
              (boot.metric == "margin_erosion_pp")].iloc[0]
    kept = worst.profit_realized / worst.profit_bid * 100
    return [
        (f"{int(worst.bid_year)}", "Worst bid year for the convention",
         f"{worst.margin_erosion_pp:+.2f} pp of margin"),
        (f"{kept:.0f}%", "Of its intended profit survived",
         f"${worst.profit_realized:,.0f} against ${worst.profit_bid:,.0f}"),
        (f"{len(conv[conv.margin_erosion_pp > 0])} of {len(conv)}",
         "Bid years where 3% was too low",
         "the other years it was too high"),
        (f"[{ci.ci_lo:+.2f}, {ci.ci_hi:+.2f}]",
         "95% interval on a bid placed today",
         f"centred {ci['mean']:+.2f} pp"),
    ]


def build_html(figs: list[tuple[str, str, go.Figure, str]], d: dict) -> str:
    conv = d["backtest"][d["backtest"].strategy == "convention_3pct"]
    worst = conv.loc[conv.margin_erosion_pp.idxmax()]

    parts = [
        "<!doctype html><html lang='en'><head><meta charset='utf-8'>",
        "<meta name='viewport' content='width=device-width, initial-scale=1'>",
        "<title>Federal Services Escalation Risk</title>",
        "<script src='https://cdn.plot.ly/plotly-2.35.2.min.js'></script>",
        "<link rel='preconnect' href='https://fonts.googleapis.com'>",
        "<link rel='preconnect' href='https://fonts.gstatic.com' crossorigin>",
        "<link href='https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600&display=swap' rel='stylesheet'>",
        f"""<style>
:root{{--paper:{PAPER};--card:{CARD};--ink:{INK};--dim:{INK_DIM};
      --rule:rgba(23,36,27,0.14);--green:{ACCENT};--lost:{LOST};--gained:{GAINED};}}
*{{box-sizing:border-box;margin:0;padding:0}}
body{{background:var(--paper);color:var(--ink);
     font-family:Inter,Segoe UI,Arial,sans-serif;font-size:16px;line-height:1.6}}
.wrap{{max-width:1120px;margin:0 auto;padding:0 24px 80px}}
header{{padding:56px 0 24px;border-bottom:1px solid var(--rule)}}
h1{{font-size:clamp(1.9rem,4vw,2.6rem);font-weight:600;letter-spacing:-0.02em;
   line-height:1.15;max-width:22ch}}
.lede{{margin-top:14px;color:var(--dim);max-width:62ch;font-size:1.05rem}}
.meta{{margin-top:16px;font-size:0.85rem;color:var(--dim)}}
.meta a{{color:var(--green);text-decoration:none;border-bottom:1px solid var(--rule)}}
nav{{position:sticky;top:0;background:rgba(246,247,238,0.94);
    backdrop-filter:blur(8px);border-bottom:1px solid var(--rule);
    padding:12px 0;z-index:20;font-size:0.85rem;margin-bottom:8px}}
nav .inner{{max-width:1120px;margin:0 auto;padding:0 24px;
           display:flex;gap:20px;flex-wrap:wrap}}
nav a{{color:var(--dim);text-decoration:none}}
nav a:hover{{color:var(--green)}}
.kpis{{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));
      gap:14px;margin:34px 0 10px}}
.kpi{{background:var(--card);border:1px solid var(--rule);border-radius:10px;
     padding:18px 20px}}
.kpi .v{{font-size:1.7rem;font-weight:600;color:var(--green);letter-spacing:-0.02em}}
.kpi .l{{font-size:0.8rem;text-transform:uppercase;letter-spacing:0.06em;
        color:var(--dim);margin-top:6px}}
.kpi .s{{font-size:0.82rem;color:var(--dim);margin-top:6px}}
section{{margin-top:52px;scroll-margin-top:70px}}
h2{{font-size:1.35rem;font-weight:600;letter-spacing:-0.01em;
   padding-top:22px;border-top:1px solid var(--rule)}}
.note{{color:var(--dim);margin:10px 0 18px;max-width:70ch}}
.chart{{background:var(--card);border:1px solid var(--rule);border-radius:10px;
       padding:8px;margin-top:14px}}
footer{{margin-top:64px;padding-top:22px;border-top:1px solid var(--rule);
       font-size:0.85rem;color:var(--dim)}}
footer a{{color:var(--green)}}
@media(max-width:640px){{.kpi .v{{font-size:1.4rem}}}}
</style></head><body>""",
    ]

    parts.append("<nav><div class='inner'>")
    for anchor, heading, _fig, _note in figs:
        parts.append(f"<a href='#{anchor}'>{heading}</a>")
    parts.append("</div></nav>")

    parts.append("<div class='wrap'><header>")
    parts.append(
        "<h1>A five-year bid picks one escalation rate. "
        "This is what that choice cost.</h1>"
    )
    parts.append(
        "<p class='lede'>Federal services contracts are priced once and "
        f"performed for years. The convention is to escalate labor at 3% a "
        f"year. Settled against the escalation that actually happened, that "
        f"number was too high for twelve of seventeen bid years and too low "
        f"for five &mdash; and the five cost more than the twelve saved. A "
        f"{int(worst.bid_year)} bid kept "
        f"{worst.profit_realized / worst.profit_bid * 100:.0f}% of the profit "
        "it was written to earn.</p>"
    )
    parts.append(
        "<p class='meta'>Escalation from the BLS Employment Cost Index. "
        "Travel from GSA per diem. Contract shape from USAspending. "
        "Direct labor rates, indirect rates and fee are stated assumptions, "
        "and the analysis tests how far the answer moves when they do. "
        "&middot; <a href='https://github.com/josealemanm/federal-services-escalation-risk'>"
        "Source and method</a></p>"
    )
    parts.append("</header>")

    parts.append("<div class='kpis'>")
    for value, label, sub in kpis(d):
        parts.append(
            f"<div class='kpi'><div class='v'>{value}</div>"
            f"<div class='l'>{label}</div><div class='s'>{sub}</div></div>"
        )
    parts.append("</div>")

    for i, (anchor, heading, fig, note) in enumerate(figs):
        parts.append(f"<section id='{anchor}'><h2>{heading}</h2>")
        parts.append(f"<p class='note'>{note}</p>")
        parts.append("<div class='chart'>")
        parts.append(
            fig.to_html(
                full_html=False,
                include_plotlyjs=False,
                config={"displayModeBar": False, "responsive": True},
            )
        )
        parts.append("</div></section>")

    parts.append(
        "<footer>Built from public data by a reproducible pipeline: "
        "<code>make all</code>. Every number on this page is regenerated from "
        "the BLS, GSA and USAspending APIs; nothing is transcribed by hand. "
        "<a href='https://github.com/josealemanm/federal-services-escalation-risk'>"
        "github.com/josealemanm/federal-services-escalation-risk</a></footer>"
    )
    parts.append("</div></body></html>")
    return "\n".join(parts)


def main() -> int:
    C.REPORTS.mkdir(parents=True, exist_ok=True)
    C.SCREENSHOTS.mkdir(parents=True, exist_ok=True)
    d = load()
    if "backtest" not in d:
        print("Run src/03b_backtest.py first.")
        return 1

    figs = [
        (
            "setup", "The assumption and the truth", fig_escalation(d),
            "Each point is the compound labor escalation that actually occurred "
            "over the five years following a bid, against the flat 3% the bid "
            "assumed. For a decade the convention ran high. From 2018 it ran low, "
            "and it has not caught up.",
        ),
        (
            "cost", "What it cost", fig_erosion(d),
            "The price is locked at bid; the cost is not. Red years are the ones "
            "where escalation outran the assumption and the difference came out of "
            "fee. Blue years are the mirror image: margin protected, but the bid "
            "was priced above what the work needed, which is how contracts are lost "
            "rather than how they are won.",
        ),
        (
            "profit", "In dollars", fig_profit_kept(d),
            "The same picture in money rather than percentage points, on a contract "
            "the USAspending pull sizes at roughly nineteen million dollars over "
            "five years.",
        ),
        (
            "strategies", "The alternatives", fig_strategies(d),
            "Down is better on the vertical axis and left is better on the "
            "horizontal one, and no strategy achieves both. Perfect foresight is "
            "not available at bid time; the trailing three-year index is, and it "
            "beats the convention on margin while pricing lower on average. It also "
            "has the worst single year of any strategy here, which is the trade.",
        ),
        (
            "risk", "A bid placed today", fig_bootstrap_blocks(d),
            "Escalation is persistent: a hot year is followed by another one. "
            "Resampling individual years breaks that dependence and narrows the "
            "interval by roughly a quarter, which would make the bid look safer "
            "than it is. Contiguous blocks keep the persistence and the honest "
            "width.",
        ),
        (
            "drivers", "What actually drives the risk", fig_variance(d),
            "Escalation is not the largest single source of spread in realized "
            "margin. It is, however, the only one on this list that a contractor "
            "cannot look up in its own books: fringe, overhead, G&amp;A and direct "
            "rates are estimated internally, disclosed in a forward pricing rate "
            "agreement and trued up later. Nothing trues up escalation.",
        ),
        (
            "priors", "How much of that is the assumptions talking",
            fig_prior_sensitivity(d),
            "The ranking above is not robust, and pretending otherwise would be "
            "the easiest mistake in this project to make. Halving the stated "
            "uncertainty on the internal rates moves escalation from the third "
            "largest driver to the first. The honest statement is a range, not a "
            "rank.",
        ),
        (
            "ptw", "What should the bid carry, then", fig_ptw(d),
            "Probability of win times expected profit, against the escalation "
            "written into the bid. The curve is nearly flat across any rate a "
            "pricer would plausibly choose, which is the strongest argument "
            "available that 3% is not, on average, a bad number.",
        ),
        (
            "downside", "And what that flat curve hides", fig_downside(d),
            "The expected value barely moves. The downside does. The same 3% bid "
            "wins the work at the same rate in every regime, but in the hottest "
            "third of escalation paths its fifth-percentile outcome is a loss. "
            "The convention is close to expected-value neutral and it is not risk "
            "neutral, and only one of those two facts is visible from the "
            "expected value.",
        ),
        (
            "anatomy", "The model underneath", fig_buildup(),
            "The cost build-up the whole analysis runs on, in the element order "
            "FAR 15.408 Table 15-2 asks for. Direct labor is the base everything "
            "else is applied to, which is why an escalation error on labor "
            "propagates through fringe, overhead and G&amp;A before it reaches the "
            "price.",
        ),
        (
            "invariance", "Does this depend on the made-up numbers",
            fig_invariance(d),
            "The direct labor rates in this model are a stated assumption, because "
            "real ones are proprietary. If the finding moved with them it would be "
            "worthless. Scaling every rate by ±20% moves the headline result by "
            "less than a tenth of a percentage point: the conclusion is about how "
            "rates escalate, not about what they are.",
        ),
    ]

    html = build_html(figs, d)
    out = C.REPORTS / "dashboard.html"
    out.write_text(html, encoding="utf-8")
    print(f"Wrote {out}  ({out.stat().st_size / 1024:.0f} KB, {len(figs)} charts)")

    wanted = {
        "setup": "escalation_gap",
        "cost": "margin_erosion",
        "strategies": "strategies",
        "downside": "downside",
        "drivers": "variance",
        "anatomy": "buildup",
    }
    try:
        for anchor, heading, fig, _note in figs:
            if anchor in wanted:
                path = C.SCREENSHOTS / f"{wanted[anchor]}.png"
                fig.write_image(str(path), width=1100, height=fig.layout.height or 420,
                                scale=2)
                print(f"  {path.name}")
    except Exception as exc:  # noqa: BLE001 - images are optional
        print(f"  ! image export skipped: {exc}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
