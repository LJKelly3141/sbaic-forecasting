"""
benchmark_models.py — is the session's hand-arithmetic method good enough?

The webinar teaches a deliberately simple forecast: a straight-line trend on the
deseasonalized series, times a ratio-to-average seasonal index. Someone with a
statistics background will ask why not a seasonal ARIMA. This script answers
that with numbers instead of an opinion.

Run from the project root:

    python3 data-pipeline/benchmark_models.py

DESIGN
------
Identical evaluation for every model: rolling origin, refit at every origin,
the fit for target month t ends at t-h, horizons 1 / 6 / 12, scored over the
last `hold` months. ALL ERRORS ARE REPORTED IN LEVELS (cases), including for
models estimated on transformed data, so the comparison is like for like.

Significance is a paired test on per-forecast absolute percentage errors, which
is the right unit: the same twelve target months, same origins, two methods.

WHAT IT FOUND (2026-08-21, 60-month series)
-------------------------------------------
Seasonal AR with drift and the session's method are indistinguishable. The
differences are fractions of a percentage point and the sign flips with the
test window. Every paired p-value on the 12-month window exceeds 0.4.

What DOES matter is the drift term. Seasonal AR WITHOUT drift is significantly
worse at six and twelve months ahead. That is the empirical case for the
session's framing: the two things that matter are the trend and the seasonal
variation, and a model that drops either one pays for it.

A log transform was tested separately and also made no reliable difference.
"""

import warnings
from math import erf, sqrt

import numpy as np

warnings.filterwarnings("ignore")
from statsmodels.tsa.statespace.sarimax import SARIMAX

from make_charts import load, fit_forecast, HORIZONS, HOLDOUT

REJECTED = {}


def ours(cases, months, target_month, h):
    """The method the session teaches. Trend x seasonal index, in levels."""
    return fit_forecast(months, cases, target_month, horizon=h)[0]


def logged(cases, months, target_month, h):
    """Same two-part structure, estimated in logs, reported back in levels."""
    y = np.log(cases)
    r = y - y.mean()
    idx = np.zeros(13)
    for m in range(1, 13):
        sel = months == m
        if sel.any():
            idx[m] = r[sel].mean()
    idx[1:] -= idx[1:].mean()
    des = y - idx[months]
    t = np.arange(len(y))
    b, a = np.polyfit(t, des, 1)
    return float(np.exp(a + b * (len(y) - 1 + h) + idx[target_month]))


def sarima(order, sorder, trend, tag):
    """SARIMAX with stationarity and invertibility enforced.

    Enforcement matters. With it switched off, the airline specification found
    explosive optima and returned forecasts on the order of 1e10 cases, which
    would have made this comparison meaningless in our favour.
    """
    def f(cases, months, target_month, h):
        for method in ("lbfgs", "powell"):
            try:
                res = SARIMAX(cases, order=order, seasonal_order=sorder,
                              trend=trend).fit(disp=False, method=method,
                                               maxiter=1000)
                yhat = float(res.forecast(steps=h)[-1])
                if np.isfinite(yhat) and 0 < yhat < 10 * cases.max():
                    return yhat
            except Exception:
                pass
        REJECTED[tag] = REJECTED.get(tag, 0) + 1
        return np.nan
    return f


MODELS = {
    "ours (trend x seasonal index)": ours,
    "ours, estimated in logs":       logged,
    "seasonal AR(1) + drift":        sarima((1, 0, 0), (1, 1, 0, 12), "c", "SAR1"),
    "seasonal AR(2) + drift":        sarima((2, 0, 0), (1, 1, 0, 12), "c", "SAR2"),
    "seasonal AR(1), no drift":      sarima((1, 0, 0), (1, 1, 0, 12), "n", "SAR1n"),
    "airline (0,1,1)(0,1,1)":        sarima((0, 1, 1), (0, 1, 1, 12), "n", "AIR"),
}

BASELINE = "ours (trend x seasonal index)"


def errors(fn, cases, months, h, hold, min_fit=24):
    """Absolute percentage errors, in levels, for one model and horizon."""
    n = len(cases)
    fc, act = [], []
    for i in range(n - hold, n):
        cut = i - h + 1
        if cut < min_fit:
            continue
        fc.append(fn(cases[:cut], months[:cut], months[i], h))
        act.append(cases[i])
    fc = np.array(fc, float)
    act = np.array(act, float)
    ok = np.isfinite(fc)
    return np.abs(fc[ok] - act[ok]) / act[ok] * 100


def paired_p(a, b):
    """Two-sided paired test on the error differences. Returns (mean diff, p)."""
    d = a - b
    if len(d) < 2 or d.std(ddof=1) == 0:
        return float(d.mean()), 1.0
    t = d.mean() / (d.std(ddof=1) / sqrt(len(d)))
    return float(d.mean()), 2 * (1 - 0.5 * (1 + erf(abs(t) / sqrt(2))))


def main():
    periods, months, cases = load()
    print(f"series: {len(cases)} months, {periods[0]} .. {periods[-1]}")
    print("rolling origin, refit each origin through t-h, errors in levels\n")

    for hold in (HOLDOUT, 24, 36):
        print(f"=== test window {hold} months — MAPE (%) ===")
        print(f"{'model':<32}" + "".join(f"{'t+'+str(h):>9}" for h in HORIZONS))
        store = {}
        for name, fn in MODELS.items():
            store[name] = {h: errors(fn, cases, months, h, hold) for h in HORIZONS}
            print(f"{name:<32}"
                  + "".join(f"{store[name][h].mean():>8.1f}%" for h in HORIZONS))

        print(f"\n  paired vs {BASELINE} (positive pp = benchmark worse)")
        for name in MODELS:
            if name == BASELINE:
                continue
            parts = []
            for h in HORIZONS:
                d, p = paired_p(store[name][h], store[BASELINE][h])
                flag = "*" if p < 0.05 else " "
                parts.append(f"t+{h}:{d:+6.1f}pp p={p:.3f}{flag}")
            print(f"    {name:<30}" + "  ".join(parts))
        print()

    print("fits rejected as non-finite or explosive:",
          REJECTED if REJECTED else "none")
    print("\n* marks p < 0.05. Absence of a mark means the two methods are not")
    print("  distinguishable on this data, which is the headline result.")


if __name__ == "__main__":
    main()
