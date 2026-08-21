"""
make_interactive.py — interactive (hover-enabled) slide figures for the
"No, AI Can't Predict Your Sales" webinar.

Why this exists separately from make_charts.py: the static PNGs stay as the
delivery fallback. A figure that fails to render live is a blank slide; a PNG
never is. This module produces the interactive versions the review asked for,
reusing make_charts' model functions verbatim so both paths report the SAME
numbers from the SAME source of truth.

Source of truth:  data-pipeline/_truth_monthly.csv   (60 months, 2021-08..2026-07)
Output:           slides/figs/_*.qmd   (Quarto partials holding a raw HTML block)

Run from the project root:

    python3 data-pipeline/make_interactive.py

PLOTLY.JS BUNDLING
------------------
The first partial included in the deck carries the full plotly.js inline; the
rest reference it. Nothing is fetched from a CDN, so the deck still works with
the wifi off. Order matters: whichever partial is included FIRST in webinar.qmd
must be the one built with include_plotlyjs=True.
"""

import os
import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from make_charts import (
    load, seasonal_index, fit_forecast, backtest_multi, HOLDOUT, HORIZONS,
    ACTUAL, FORECAST, INK, INK_SECOND, GRID, SURFACE, MONTH_ABBR, OUT,
)

MONTH_FULL = ["January", "February", "March", "April", "May", "June", "July",
              "August", "September", "October", "November", "December"]

FONT = "Arial, Helvetica, sans-serif"


def layout(fig, height=580, legend=True):
    """Shared chrome. Recessive axes, hairline horizontal grid, no clutter."""
    fig.update_layout(
        autosize=True,
        height=height,
        margin=dict(l=64, r=20, t=10, b=52),
        paper_bgcolor=SURFACE,
        plot_bgcolor=SURFACE,
        font=dict(family=FONT, size=16, color=INK),
        hoverlabel=dict(
            bgcolor="#FFFFFF",
            bordercolor=GRID,
            font=dict(family=FONT, size=15, color=INK),
        ),
        showlegend=legend,
        legend=dict(orientation="h", yanchor="bottom", y=1.0,
                    xanchor="left", x=0, font=dict(size=13)),
        dragmode=False,
    )
    fig.update_xaxes(showgrid=False, linecolor=GRID, ticks="",
                     title_font=dict(size=16, color=INK_SECOND),
                     tickfont=dict(size=15, color=INK_SECOND))
    fig.update_yaxes(gridcolor=GRID, zeroline=False, linecolor=GRID, ticks="",
                     title_font=dict(size=16, color=INK_SECOND),
                     tickfont=dict(size=15, color=INK_SECOND))
    return fig


def write(fig, name, first=False):
    """Write a Quarto partial holding the figure as a raw HTML block."""
    html = fig.to_html(
        full_html=False,
        include_plotlyjs=True if first else False,
        config={"displayModeBar": False, "responsive": True},
        div_id=name,
    )
    path = os.path.join(OUT, f"_{name}.qmd")
    with open(path, "w") as fh:
        fh.write("```{=html}\n" + html + "\n```\n")
    print(f"  wrote {os.path.relpath(path)}")


# ------------------------------------------------------------------ chart one
def series_five_year(periods, months, cases):
    """All sixty months. The review: 'let's actually show all five years'."""
    x = [f"{MONTH_ABBR[m-1]} {p[:4]}" for m, p in zip(months, periods)]
    hover = [f"<b>{MONTH_FULL[m-1]} {p[:4]}</b><br>{int(c):,} cases sold"
             for m, p, c in zip(months, periods, cases)]

    fig = go.Figure(go.Scatter(
        x=x, y=cases, mode="lines+markers", name="Cases Sold",
        line=dict(color=ACTUAL, width=2.5),
        marker=dict(size=5, color=ACTUAL),
        hovertext=hover, hoverinfo="text",
    ))
    layout(fig, height=585, legend=False)
    # Capitalization: the review flagged all-lowercase axis labels.
    fig.update_yaxes(title_text="Cases Sold", rangemode="tozero")
    fig.update_xaxes(title_text="Month", tickangle=-45, nticks=20)
    write(fig, "series5y", first=True)


# ------------------------------------------------------------------ chart two
def seasonal_chart(months, cases):
    idx = seasonal_index(months, cases)
    pct = idx[1:] * 100
    hover = [f"<b>{MONTH_FULL[i]}</b><br>{pct[i]:.0f}% of a normal month"
             for i in range(12)]
    colors = [ACTUAL if pct[i] >= 100 else FORECAST for i in range(12)]

    fig = go.Figure(go.Bar(
        x=MONTH_ABBR, y=pct, marker_color=colors,
        hovertext=hover, hoverinfo="text",
    ))
    fig.add_hline(y=100, line=dict(color=INK_SECOND, width=1, dash="dot"))
    layout(fig, height=585, legend=False)
    fig.update_yaxes(title_text="Percent of a Normal Month", ticksuffix="%")
    fig.update_xaxes(title_text="Calendar Month")
    write(fig, "seasonal")


# ---------------------------------------------------------------- chart three
def backtest_chart(bt, periods, holdout=HOLDOUT):
    """One panel per horizon: h-period-ahead forecast against actual.

    Rolling origin, so every panel carries the same twelve test months and the
    panels are directly comparable. Error should widen as the horizon grows.
    """
    titles = [f"{h} Month{'s' if h > 1 else ''} Ahead" for h in HORIZONS]
    fig = make_subplots(rows=1, cols=len(HORIZONS), shared_yaxes=True,
                        subplot_titles=titles, horizontal_spacing=0.04)

    for col, h in enumerate(HORIZONS, start=1):
        rec = bt[h]
        x = [r["label"] for r in rec]
        fig.add_trace(go.Scatter(
            x=x, y=[r["actual"] for r in rec], mode="lines+markers",
            name="What actually happened", legendgroup="a",
            showlegend=(col == 1),
            line=dict(color=ACTUAL, width=2.8), marker=dict(size=6),
            hovertext=[f"<b>{r['label']}</b><br>Actual {r['actual']:,.0f} cases"
                       for r in rec], hoverinfo="text",
        ), row=1, col=col)
        fig.add_trace(go.Scatter(
            x=x, y=[r["forecast"] for r in rec], mode="lines+markers",
            name="Forecast", legendgroup="f", showlegend=(col == 1),
            line=dict(color=FORECAST, width=2.8, dash="dash"),
            marker=dict(size=6, symbol="square"),
            hovertext=[f"<b>{r['label']}</b><br>Forecast {r['forecast']:,.0f} cases"
                       f"<br>Off by {r['err_pct']:+.1f}%"
                       f"<br><i>fit through {r['origin']}</i>" for r in rec],
            hoverinfo="text",
        ), row=1, col=col)

    layout(fig, height=545, legend=True)
    fig.update_annotations(font=dict(size=17, color=INK))
    fig.update_yaxes(title_text="Cases Sold", row=1, col=1, rangemode="tozero")
    fig.update_xaxes(tickangle=-45, nticks=5)
    write(fig, "backtest3")


def main():
    periods, months, cases = load()
    print("Building interactive figures into slides/figs/ ...")
    series_five_year(periods, months, cases)
    seasonal_chart(months, cases)

    bt = backtest_multi(periods, months, cases)
    backtest_chart(bt, periods)

    print(f"\n{HOLDOUT}-month test set, training = {60-HOLDOUT} months")
    for h in HORIZONS:
        rec = bt[h]
        mape = float(np.mean([abs(r["err_pct"]) for r in rec]))
        worst = max(rec, key=lambda r: abs(r["err_pct"]))
        print(f"  t+{h:<3} {len(rec):>2} forecasts   MAPE {mape:5.1f}%   "
              f"worst {worst['label']} {worst['err_pct']:+.1f}%")


if __name__ == "__main__":
    main()
