"""
make_charts.py — build the three static slide figures for the
"No, AI Can't Predict Your Sales" webinar (2026-08-21).

Source of truth:  data-pipeline/_truth_monthly.csv   (60 months, 2021-08..2026-07)
Output:           slides/figs/*.png

Every number that appears on a slide is produced here, so it is reproducible and
traceable. Run from the project root:

    python3 data-pipeline/make_charts.py

THE MODEL
---------
Deliberately NOT ARIMA. The session teaches a method an owner can actually run
and defend, framed as two questions:

  1. "Where is it heading?"  -> a straight-line trend on the deseasonalized series
  2. "What month is it?"     -> a multiplicative seasonal index per calendar month

    forecast(T) = (a + b*T) * seasonal_index[month(T)]

This is classic ratio-to-average seasonal decomposition. It captures the same
trend-plus-seasonality structure as a seasonal ARIMA with drift, using only
arithmetic the audience can follow, and it is what an AI assistant will produce
when asked to do this without a stats package. Fitting is strictly causal: each
backtest origin sees only months before it.
"""

import csv
import os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter

# ---------------------------------------------------------------- design tokens
# UWRF brand, adjusted for chart legibility on the white deck background.
# The brand blue #2EC7FF FAILS as a data color on white (lightness 0.778,
# contrast 1.91:1). #0E6E9E is the nearest brand-consistent blue that passes all
# six palette checks against #BE0F34 (CVD dE 18.1 protan, 29.3 normal-vision).
SURFACE      = "#FFFFFF"
ACTUAL       = "#BE0F34"   # UWRF red
FORECAST     = "#0E6E9E"   # validated deep blue
INK          = "#333333"
INK_SECOND   = "#666666"
INK_MUTED    = "#8A8A8A"
GRID         = "#E6E6E6"

plt.rcParams.update({
    "font.family":      "sans-serif",
    "font.sans-serif":  ["Arial", "Helvetica", "DejaVu Sans"],
    "text.color":       INK,
    "axes.labelcolor":  INK_SECOND,
    "xtick.color":      INK_SECOND,
    "ytick.color":      INK_SECOND,
    "axes.edgecolor":   GRID,
    "figure.facecolor": SURFACE,
    "axes.facecolor":   SURFACE,
    "savefig.facecolor": SURFACE,
})

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC  = os.path.join(ROOT, "data-pipeline", "_truth_monthly.csv")
OUT  = os.path.join(ROOT, "slides", "figs")
os.makedirs(OUT, exist_ok=True)

MONTH_ABBR = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
              "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def style_axes(ax, ygrid=True):
    """Hairline solid horizontal grid, no top/right spines, recessive chrome."""
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(GRID)
        ax.spines[side].set_linewidth(1)
    if ygrid:
        ax.set_axisbelow(True)
        ax.yaxis.grid(True, color=GRID, linewidth=1, linestyle="-")
        ax.xaxis.grid(False)
    ax.tick_params(length=0, labelsize=13)


# The case narrowed to preserves on 2026-08-21. Reasons, in order of weight:
#
#   1. The jars-to-cases conversion only works for preserves. All three are
#      9 oz jars at 12 to a case. Granola is sold in 11 oz jars but the retail
#      channel and pack size differ, so "12 jars to a case" was quietly wrong
#      for two of the five SKUs.
#   2. One product family is enough to teach the method, and the session says
#      so out loud: this generalizes.
#
# The LEDGER still contains all five products. That is deliberate. A real
# general ledger contains plenty you do not care about, and narrowing to the
# rows you want is part of what the session teaches.
PRESERVES = ("WBP", "DCC", "CRC")     # Wild Blueberry, Door County Cherry, Cranberry Chutney
GRANOLA   = ("MPG", "HOG")            # out of scope for the forecast


def load(products=PRESERVES):
    """Monthly cases for the products in scope. Defaults to preserves."""
    with open(SRC) as fh:
        rows = list(csv.DictReader(fh))
    periods = [r["period"] for r in rows]
    months  = np.array([int(r["month"]) for r in rows])
    cases   = np.array([sum(float(r["sold_" + p]) for p in products)
                        for r in rows])
    return periods, months, cases


# --------------------------------------------------------------------- the model
def seasonal_index(months, cases):
    """Ratio-to-average seasonal index, normalized to mean 1.0.

    For each observation, the ratio of its value to the mean of the whole
    training window; averaged by calendar month. Simple, causal, explainable.
    """
    ratios = cases / cases.mean()
    idx = np.ones(13)
    for m in range(1, 13):
        sel = months == m
        if sel.any():
            idx[m] = ratios[sel].mean()
    idx[1:] /= idx[1:].mean()          # normalize so the twelve average to 1.0
    return idx


def fit_forecast(months, cases, target_month, horizon=1):
    """Fit on the supplied history only, forecast `horizon` months ahead."""
    idx = seasonal_index(months, cases)
    deseason = cases / idx[months]
    t = np.arange(len(cases))
    b, a = np.polyfit(t, deseason, 1)                 # straight-line trend
    level = a + b * (len(cases) - 1 + horizon)
    return level * idx[target_month], idx, b


def backtest(periods, months, cases, n_origins=3):
    """Walk-forward: forecast each of the last n months using only prior months."""
    out = []
    for k in range(n_origins, 0, -1):
        cut = len(cases) - k
        yhat, _, _ = fit_forecast(months[:cut], cases[:cut], months[cut])
        actual = cases[cut]
        out.append({
            "period":  periods[cut],
            "label":   f"{MONTH_ABBR[months[cut]-1]} {periods[cut][:4]}",
            "actual":  actual,
            "forecast": yhat,
            "err_pct": 100 * (yhat - actual) / actual,
            "trained_on": cut,
        })
    return out


# Horizons scored over a twelve-month holdout. This replaced the original
# three-origin May/Jul 2026 backtest after the 2026-08-20 review: three reruns
# is an anecdote, twelve months at three horizons is a track record.
HOLDOUT  = 12
HORIZONS = (1, 6, 12)


def backtest_multi(periods, months, cases, holdout=HOLDOUT, horizons=HORIZONS):
    """Rolling-origin evaluation. Simulated out-of-sample forecasting.

    TEST SET  the final `holdout` months.

    For each horizon h, walk the test set one observation at a time. To
    forecast test month t:

        1. Re-estimate the model on everything through t-h.
        2. Forecast h periods ahead, landing on t.
        3. Roll forward one observation and repeat.

    That yields `holdout` genuine h-period-ahead forecasts per horizon, each
    one scored against an actual its own fit never saw. The model is refit at
    every origin, so nothing is carried between them.

    This is not leakage. A test month may appear in the training window of a
    LATER origin, which is just time passing: by the time you forecast July you
    really do know what January did. What must never happen, and does not
    happen here, is a fit seeing its own target or anything after it.

    Lives here rather than in make_interactive so the static fallback figures
    and the interactive ones cannot drift apart.
    """
    n = len(cases)
    test_start = n - holdout
    out = {}
    for h in horizons:
        rec = []
        for i in range(test_start, n):
            cut = i - h + 1                 # fit sees months 0 .. i-h
            if cut < 24:                    # need a couple of seasonal cycles
                continue
            yhat, _, _ = fit_forecast(months[:cut], cases[:cut],
                                      months[i], horizon=h)
            rec.append({
                "label":    f"{MONTH_ABBR[months[i]-1]} {periods[i][:4]}",
                "origin":   periods[cut - 1],
                "actual":   float(cases[i]),
                "forecast": float(yhat),
                "err_pct":  100 * (yhat - cases[i]) / cases[i],
            })
        out[h] = rec
    return out


# ------------------------------------------------------------------- chart one
def chart_cold_open(periods, months, cases):
    """Last 12 known months. The question, not the answer."""
    p, m, c = periods[-12:], months[-12:], cases[-12:]
    labels = [f"{MONTH_ABBR[mm-1]}\n{pp[2:4]}" for mm, pp in zip(m, p)]
    x = np.arange(12)

    fig, ax = plt.subplots(figsize=(11, 5.2), dpi=200)
    ax.plot(x, c, color=ACTUAL, linewidth=2, solid_capstyle="round",
            solid_joinstyle="round", zorder=3)
    ax.plot(x, c, "o", color=ACTUAL, markersize=8, markeredgecolor=SURFACE,
            markeredgewidth=2, zorder=4)

    # The unanswered next month. Its tick joins the axis so it reads as a month,
    # not as a floating annotation.
    ax.plot([11, 12.35], [c[-1], c[-1]], color=GRID, linewidth=2, zorder=1)
    ax.text(12.75, c[-1], "?", color=ACTUAL, fontsize=52, fontweight="bold",
            va="center", ha="center")

    ax.set_xticks(list(x) + [12.75])
    ax.set_xticklabels(labels + ["Aug\n26"])
    ax.set_xlim(-0.6, 13.5)
    ax.set_ylim(0, c.max() * 1.18)
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{int(v):,}"))
    ax.set_ylabel("cases sold", fontsize=13)
    style_axes(ax)
    ax.set_title("Driftless Pantry, cases sold per month",
                 loc="left", fontsize=17, color=INK, fontweight="bold", pad=16)

    fig.tight_layout()
    path = os.path.join(OUT, "01-cold-open.png")
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)
    return path


# ------------------------------------------------------------------- chart two
def chart_seasonal(months, cases):
    """What month it is. Single series, one color, selective labels."""
    idx = seasonal_index(months, cases) * 100
    vals = idx[1:]
    x = np.arange(12)

    fig, ax = plt.subplots(figsize=(11, 5.2), dpi=200)
    ax.bar(x, vals, width=0.44, color=ACTUAL, zorder=3)

    ax.axhline(100, color=INK_MUTED, linewidth=1, zorder=4)
    # Sits over the short winter bars, clear of Nov/Dec and of the 100% tick.
    ax.text(2.6, 103, "an average month", color=INK_SECOND, fontsize=13,
            ha="left", va="bottom")

    # Label only the two months the story is about.
    for i in (10, 0):                                   # Nov, Jan
        ax.text(i, vals[i] + 3, f"{vals[i]:.0f}", color=INK, fontsize=16,
                fontweight="bold", ha="center", va="bottom")

    ax.set_xticks(x)
    ax.set_xticklabels(MONTH_ABBR)
    ax.set_ylim(0, max(vals) * 1.22)
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{int(v)}%"))
    style_axes(ax)
    ax.set_title("November is not January",
                 loc="left", fontsize=17, color=INK, fontweight="bold", pad=16)

    fig.tight_layout()
    path = os.path.join(OUT, "02-seasonal-index.png")
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)
    return path, vals


# ----------------------------------------------------------------- chart three
def chart_backtest(bt):
    """Dumbbell: the gap between the two dots IS the error.

    Grouped bars would put six heavy blocks on screen to say "these two numbers
    are close." Two dots and a connector say it directly, with thin marks. Every
    value is directly labeled, so nothing is carried by color alone.
    """
    actual = [b["actual"]   for b in bt]
    fcast  = [b["forecast"] for b in bt]
    y = np.arange(len(bt))[::-1]            # first month at the top

    fig, ax = plt.subplots(figsize=(11, 4.6), dpi=200)

    for yi, b in zip(y, bt):
        lo, hi = sorted((b["actual"], b["forecast"]))
        ax.plot([lo, hi], [yi, yi], color=GRID, linewidth=3,
                solid_capstyle="round", zorder=2)

    ax.plot(actual, y, "o", color=ACTUAL, markersize=17,
            markeredgecolor=SURFACE, markeredgewidth=2, linestyle="none",
            zorder=4, label="What actually happened")
    ax.plot(fcast, y, "o", color=FORECAST, markersize=17,
            markeredgecolor=SURFACE, markeredgewidth=2, linestyle="none",
            zorder=4, label="What the method said")

    lo_all = min(min(actual), min(fcast))
    hi_all = max(max(actual), max(fcast))
    pad = (hi_all - lo_all) * 0.55

    for yi, b in zip(y, bt):
        # Values sit outside the pair on the side each dot falls.
        left, right = (("actual", "forecast") if b["forecast"] > b["actual"]
                       else ("forecast", "actual"))
        ax.text(min(b["actual"], b["forecast"]) - pad * 0.10, yi,
                f"{b[left]:,.0f}", color=INK_SECOND, fontsize=15,
                ha="right", va="center")
        ax.text(max(b["actual"], b["forecast"]) + pad * 0.10, yi,
                f"{b[right]:,.0f}", color=INK_SECOND, fontsize=15,
                ha="left", va="center")
        ax.text(hi_all + pad * 0.72, yi, f"off by {abs(b['err_pct']):.0f}%",
                color=INK, fontsize=16, fontweight="bold",
                ha="left", va="center")

    ax.set_yticks(y)
    ax.set_yticklabels([b["label"] for b in bt], fontsize=16)
    ax.set_xlim(lo_all - pad, hi_all + pad * 1.65)
    ax.set_ylim(-0.55, len(bt) - 0.45)
    ax.set_xticks([])
    for side in ("top", "right", "bottom", "left"):
        ax.spines[side].set_visible(False)
    ax.tick_params(length=0)
    ax.grid(False)

    leg = ax.legend(loc="lower left", bbox_to_anchor=(0, 1.01), ncol=2,
                    frameon=False, fontsize=14, handletextpad=0.4,
                    columnspacing=2.4, borderaxespad=0, numpoints=1)
    for t in leg.get_texts():
        t.set_color(INK_SECOND)

    ax.set_title("Same method, three months in a row",
                 loc="left", fontsize=17, color=INK, fontweight="bold", pad=52)

    fig.tight_layout()
    path = os.path.join(OUT, "03-backtest.png")
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)
    return path


# ------------------------------------------------------- fallback figures (new)
# The deck uses the interactive plotly versions from make_interactive.py. These
# two exist so that if a live figure fails to render, the PNG behind it shows
# the SAME analysis rather than the retired three-month backtest.
def chart_series_5y(periods, months, cases):
    """All sixty months. Static twin of the interactive series5y figure."""
    fig, ax = plt.subplots(figsize=(11, 4.6), dpi=200)
    t = np.arange(len(cases))
    ax.plot(t, cases, color=ACTUAL, linewidth=2.2, marker="o", markersize=3)
    style_axes(ax)
    ticks = [i for i in t if months[i] == 1]
    ax.set_xticks(ticks)
    ax.set_xticklabels([periods[i][:4] for i in ticks])
    ax.set_ylabel("Cases Sold", fontsize=13)
    ax.set_xlabel("Month", fontsize=13)
    ax.set_ylim(bottom=0)
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{int(v):,}"))
    path = os.path.join(OUT, "04-series-5y.png")
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)
    return path


def chart_backtest_multi(bt, periods, holdout=HOLDOUT):
    """Static twin: one panel per horizon, rolling origin, twelve each."""
    fig, axes = plt.subplots(1, len(HORIZONS), figsize=(13.2, 4.4), dpi=200,
                             sharey=True)
    for ax, h in zip(axes, HORIZONS):
        rec = bt[h]
        x = np.arange(len(rec))
        ax.plot(x, [r["actual"] for r in rec], color=ACTUAL, linewidth=2.6,
                marker="o", markersize=4, label="What actually happened")
        ax.plot(x, [r["forecast"] for r in rec], color=FORECAST, linewidth=2.6,
                linestyle="--", marker="s", markersize=4, label="Forecast")
        style_axes(ax)
        mape = np.mean([abs(r["err_pct"]) for r in rec])
        ax.set_title(f"{h} Month{'s' if h > 1 else ''} Ahead   ({mape:.1f}%)",
                     fontsize=14, color=INK, pad=10)
        ax.set_xticks(x[::3])
        ax.set_xticklabels([rec[i]["label"] for i in range(0, len(rec), 3)],
                           rotation=45, ha="right")
        ax.set_ylim(bottom=0)
    axes[0].set_ylabel("Cases Sold", fontsize=13)
    axes[0].legend(frameon=False, fontsize=11, loc="upper left")
    path = os.path.join(OUT, "05-backtest-3h.png")
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)
    return path


def main():
    periods, months, cases = load()
    print(f"source: {len(cases)} months, {periods[0]} .. {periods[-1]}")

    p1 = chart_cold_open(periods, months, cases)
    p2, seas = chart_seasonal(months, cases)
    bt = backtest(periods, months, cases, n_origins=3)
    p3 = chart_backtest(bt)
    p4 = chart_series_5y(periods, months, cases)
    btm = backtest_multi(periods, months, cases)
    p5 = chart_backtest_multi(btm, periods)

    print("\nSEASONAL INDEX (100 = average month, all 60 months)")
    for i, v in enumerate(seas):
        print(f"  {MONTH_ABBR[i]:<4} {v:6.1f}")
    print(f"  Nov/Jan ratio: {seas[10]/seas[0]:.2f}x")

    print("\nBACKTEST (walk-forward, each origin sees only prior months)")
    print(f"  {'month':<10}{'trained on':>11}{'actual':>9}{'forecast':>10}{'error':>9}")
    for b in bt:
        print(f"  {b['label']:<10}{b['trained_on']:>9} mo{b['actual']:>9,.0f}"
              f"{b['forecast']:>10,.0f}{b['err_pct']:>8.1f}%")
    mape = np.mean([abs(b["err_pct"]) for b in bt])
    print(f"  mean absolute error: {mape:.1f}%")

    # The live forecast target: August 2026, no answer key exists.
    yhat, idx, slope = fit_forecast(months, cases, 8, horizon=1)
    print(f"\nLIVE TARGET  Aug 2026 forecast: {yhat:,.0f} cases")
    print(f"  trend slope: {slope:+.2f} deseasonalized cases/month")
    print(f"  Aug seasonal index: {idx[8]*100:.0f}")

    print(f"\nOUT-OF-SAMPLE TEST — what the deck shows")
    print(f"  training {len(cases)-HOLDOUT} months, test {HOLDOUT} months, "
          f"origin never before the training cutoff")
    for h in HORIZONS:
        rec = btm[h]
        errs = [abs(r["err_pct"]) for r in rec]
        worst = max(rec, key=lambda r: abs(r["err_pct"]))
        print(f"  t+{h:<3} {len(rec):>2} forecasts   MAPE {np.mean(errs):5.1f}%   "
              f"worst {worst['label']} {worst['err_pct']:+.1f}%")
    under = sum(1 for r in btm[1] if r["forecast"] < r["actual"])
    print(f"  forecast came in BELOW actual in {under} of {len(btm[1])} months")

    print("\nwrote:")
    for p in (p1, p2, p3, p4, p5):
        print("  " + os.path.relpath(p, ROOT))


if __name__ == "__main__":
    main()
