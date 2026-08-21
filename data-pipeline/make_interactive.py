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
        font=dict(family=FONT, size=19, color=INK),
        hoverlabel=dict(
            bgcolor="#FFFFFF",
            bordercolor=GRID,
            font=dict(family=FONT, size=17, color=INK),
        ),
        showlegend=legend,
        legend=dict(orientation="h", yanchor="bottom", y=1.0,
                    xanchor="left", x=0, font=dict(size=13)),
        dragmode=False,
    )
    fig.update_xaxes(showgrid=False, linecolor=GRID, ticks="",
                     title_font=dict(size=19, color=INK_SECOND),
                     tickfont=dict(size=18, color=INK_SECOND))
    fig.update_yaxes(gridcolor=GRID, zeroline=False, linecolor=GRID, ticks="",
                     title_font=dict(size=19, color=INK_SECOND),
                     tickfont=dict(size=18, color=INK_SECOND))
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
            name="Actual", showlegend=False,
            line=dict(color=ACTUAL, width=2.8), marker=dict(size=6),
            hovertext=[f"<b>{r['label']}</b><br>Actual {r['actual']:,.0f} cases"
                       for r in rec], hoverinfo="text",
        ), row=1, col=col)
        fig.add_trace(go.Scatter(
            x=x, y=[r["forecast"] for r in rec], mode="lines+markers",
            name="Forecast", showlegend=False,
            line=dict(color=FORECAST, width=2.8, dash="dash"),
            marker=dict(size=6, symbol="square"),
            hovertext=[f"<b>{r['label']}</b><br>Forecast {r['forecast']:,.0f} cases"
                       f"<br>Off by {r['err_pct']:+.1f}%"
                       f"<br><i>fit through {r['origin']}</i>" for r in rec],
            hoverinfo="text",
        ), row=1, col=col)

    # Legend removed: it collided with the panel titles. The hover text
    # names the series, which is what the review asked for.
    layout(fig, height=545, legend=False)
    # Subplot titles are annotations ABOVE each panel, so they need top margin.
    # The shared layout() uses t=10, which clipped them at this font size.
    fig.update_layout(margin=dict(l=64, r=20, t=52, b=52))
    fig.update_annotations(font=dict(size=20, color=INK), yshift=6)
    fig.update_yaxes(title_text="Cases Sold", row=1, col=1, rangemode="tozero")
    fig.update_xaxes(tickangle=-45, nticks=5)
    write(fig, "backtest3")



# ----------------------------------------------------------------- chart four
def insample_chart(periods, months, cases):
    """Fitted against actual over the whole history. Expect a good fit."""
    idx = seasonal_index(months, cases)
    des = cases / idx[months]
    t = np.arange(len(cases))
    b, a = np.polyfit(t, des, 1)
    fitted = (a + b * t) * idx[months]
    x = [f"{MONTH_ABBR[m-1]} {p[:4]}" for m, p in zip(months, periods)]

    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=x, y=cases, mode="lines+markers", name="Actual",
        line=dict(color=ACTUAL, width=2.5), marker=dict(size=5),
        hovertext=[f"<b>{xx}</b><br>Actual {c:,.0f} cases"
                   for xx, c in zip(x, cases)], hoverinfo="text"))
    fig.add_trace(go.Scatter(
        x=x, y=fitted, mode="lines", name="Fitted",
        line=dict(color=FORECAST, width=2.5, dash="dash"),
        hovertext=[f"<b>{xx}</b><br>Fitted {f:,.0f} cases<br>Off by {100*(f-c)/c:+.1f}%"
                   for xx, f, c in zip(x, fitted, cases)], hoverinfo="text"))
    layout(fig, height=575, legend=True)
    fig.update_yaxes(title_text="Cases of Preserves", rangemode="tozero")
    fig.update_xaxes(title_text="Month", tickangle=-45, nticks=16)
    write(fig, "insample")
    return float(np.mean(np.abs(fitted - cases) / cases) * 100)


# ----------------------------------------------------------------- chart five
def forward_chart(periods, months, cases, n=12):
    """The actual deliverable: twelve months forward, fit on everything."""
    last_m = int(months[-1]); last_y = int(periods[-1][:4])
    fx, fy, lab = [], [], []
    for h in range(1, n + 1):
        m = ((last_m + h - 1) % 12) + 1
        y = last_y + ((last_m + h - 1) // 12)
        fx.append(f"{MONTH_ABBR[m-1]} {y}")
        fy.append(float(fit_forecast(months, cases, m, horizon=h)[0]))
        lab.append(h)

    hx = [f"{MONTH_ABBR[m-1]} {p[:4]}" for m, p in zip(months[-24:], periods[-24:])]
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=hx, y=cases[-24:], mode="lines+markers", name="What we have sold",
        line=dict(color=ACTUAL, width=2.5), marker=dict(size=5),
        hovertext=[f"<b>{xx}</b><br>{c:,.0f} cases" for xx, c in zip(hx, cases[-24:])],
        hoverinfo="text"))
    # join the two series so the forecast starts where history ends
    fig.add_trace(go.Scatter(
        x=[hx[-1]] + fx, y=[float(cases[-1])] + fy, mode="lines+markers",
        name="Forecast, next 12 months",
        line=dict(color=FORECAST, width=2.5, dash="dash"),
        marker=dict(size=7, symbol="square"),
        hovertext=[""] + [f"<b>{xx}</b><br>Forecast {v:,.0f} cases<br>t+{h}"
                          for xx, v, h in zip(fx, fy, lab)],
        hoverinfo="text"))
    layout(fig, height=575, legend=True)
    fig.update_yaxes(title_text="Cases of Preserves", rangemode="tozero")
    fig.update_xaxes(title_text="Month", tickangle=-45, nticks=14)
    write(fig, "forward")
    return list(zip(fx, fy))


# ------------------------------------------------------------------ chart six
def trend_chart(periods, cases):
    """The little annual-average plot the review asked for on slide 16."""
    yrs = {}
    for p, c in zip(periods, cases):
        yrs.setdefault(p[:4], []).append(c)
    full = [(y, float(np.mean(v))) for y, v in sorted(yrs.items()) if len(v) == 12]
    fig = go.Figure(go.Bar(
        x=[y for y, _ in full], y=[v for _, v in full],
        marker_color=FORECAST, width=0.55,
        text=[f"{v:.0f}" for _, v in full], textposition="outside",
        textfont=dict(size=20, color=INK),
        hovertext=[f"<b>{y}</b><br>{v:,.0f} cases a month on average"
                   for y, v in full], hoverinfo="text"))
    layout(fig, height=330, legend=False)
    fig.update_yaxes(title_text="", showticklabels=False, showgrid=False,
                     rangemode="tozero")
    fig.update_xaxes(title_text="")
    write(fig, "trend")
    return full


def main():
    periods, months, cases = load()
    print("Building interactive figures into slides/figs/ ...")
    series_five_year(periods, months, cases)
    seasonal_chart(months, cases)

    bt = backtest_multi(periods, months, cases)
    backtest_chart(bt, periods)
    ins = insample_chart(periods, months, cases)
    fwd = forward_chart(periods, months, cases)
    tr  = trend_chart(periods, cases)
    print(f"\nin-sample mean absolute error: {ins:.1f}%")
    print("annual averages: " + "  ".join(f"{y}:{v:.0f}" for y, v in tr))
    print("forward forecast:")
    for lab, v in fwd:
        print(f"  {lab:<10}{v:>8,.0f}")

    print(f"\n{HOLDOUT}-month test set, training = {60-HOLDOUT} months")
    for h in HORIZONS:
        rec = bt[h]
        mape = float(np.mean([abs(r["err_pct"]) for r in rec]))
        worst = max(rec, key=lambda r: abs(r["err_pct"]))
        print(f"  t+{h:<3} {len(rec):>2} forecasts   MAPE {mape:5.1f}%   "
              f"worst {worst['label']} {worst['err_pct']:+.1f}%")


if __name__ == "__main__":
    main()
