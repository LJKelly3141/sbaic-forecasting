#!/usr/bin/env python3
"""
Generate a synthetic QuickBooks-style General Ledger export for the webinar
case study (Friday, August 21, 2026).

SYNTHETIC DATA. Driftless Pantry, LLC is fictional. No real company, customer,
vendor, or transaction is represented. Regional place names are real; the
businesses using them are invented.

Business : small-batch preserves and granola producer, western Wisconsin.
           Woman-owned. Wholesale (co-ops, independent grocers) + retail
           (farmers markets, holiday fairs, online).
Period   : Aug 2021 - Jul 2026, 60 complete months.
Demand   : compounding growth x calendar seasonality x AR(1) noise.
           NO structural break, per the 2026-08-19 design decision.

DELIBERATE DEPARTURE FROM A REAL EXPORT (requested 2026-08-19):
  A genuine QuickBooks General Ledger carries no quantity or rate columns;
  those live on Sales by Item Detail. This file carries QTY, UOM, UNIT PRICE
  and AMOUNT on every item line, for purchases as well as sales, plus shelf
  life and expiration. That is not what QuickBooks emits. It is what the
  session needs, and the tradeoff was made with eyes open.

  Simplification worth knowing: EXPIRES on a sales line is the transaction
  date plus the item's full shelf life, not the true remaining life of the
  lot that shipped. Lot-level expiry IS tracked internally for the spoilage
  engine; it just is not threaded back onto individual invoices.

Prices  : both input costs and output prices carry calendar seasonality.
          Fruit is the loud one. Wild blueberries run ~26% under annual
          average at harvest and ~32% over it in early spring; Wisconsin
          cranberries bottom out in the October/November harvest.

Spoilage: finished goods are tracked as monthly production lots and consumed
          FIFO. Anything still on hand past its date is written off to
          5300 COGS - Spoilage & Waste at lot cost. Granola carries a 180-day
          life against 540 days for preserves, so granola is where the money
          burns.

Determinism: demand draws come from their own generator, seeded separately,
so the monthly case series is stable no matter how the transaction, pricing,
or spoilage detail is revised. The seed is fixed, so a rebuild reproduces the
same series exactly. Changing the demand innovation sd DOES move the series,
and did on 2026-08-21; every figure on the slides was recomputed after.

Outputs (written next to this script):
  General_Ledger_Driftless_Pantry_Aug2021_Jul2026.CSV   the artifact shown live
  _truth_monthly.csv                                    presenter answer key

The truth file is OURS. Beat 6 scores forecasts against it. Do not show it.
"""

import csv
import math
import os
import random
from datetime import date, timedelta

DEMAND_SEED = 20260821      # never change: pins the case series
DETAIL_SEED = 4417          # transaction, pricing and spoilage detail

rng_d = random.Random(DEMAND_SEED)
rng = random.Random(DETAIL_SEED)

HERE = os.path.dirname(os.path.abspath(__file__))
GL_PATH = os.path.join(HERE, "General_Ledger_Driftless_Pantry_Aug2021_Jul2026.CSV")
TRUTH_PATH = os.path.join(HERE, "_truth_monthly.csv")

COMPANY = "Driftless Pantry, LLC"

# ---------------------------------------------------------------- calendar ---

def month_seq(y, m, n):
    out = []
    for _ in range(n):
        out.append((y, m))
        m += 1
        if m == 13:
            m, y = 1, y + 1
    return out

MONTHS = month_seq(2021, 8, 60)

def dim(y, m):
    nxt = date(y + (m == 12), 1 if m == 12 else m + 1, 1)
    return (nxt - date(y, m, 1)).days

def weekday_in(y, m):
    while True:
        d = date(y, m, rng.randint(1, dim(y, m)))
        if d.weekday() < 5:
            return d

def saturdays_in(y, m):
    first = date(y, m, 1)
    d = first + timedelta(days=(5 - first.weekday()) % 7)
    out = []
    while d.month == m:
        out.append(d)
        d += timedelta(days=7)
    return out

def mdy(d):
    return d.strftime("%m/%d/%Y")

# ------------------------------------------------------------ demand model ---
# Consumes rng_d only. Call order is frozen.

BASE_CASES = 372.0
MONTHLY_GROWTH = 1.14 ** (1.0 / 12.0)

_RAW = {1: 0.62, 2: 0.68, 3: 0.78, 4: 0.85, 5: 0.98, 6: 1.10,
        7: 1.15, 8: 1.18, 9: 1.12, 10: 1.28, 11: 1.62, 12: 1.40}
_MEAN = sum(_RAW.values()) / 12.0
SEASON = {k: v / _MEAN for k, v in _RAW.items()}

RETAIL_SHARE = {1: 0.22, 2: 0.22, 3: 0.24, 4: 0.27, 5: 0.34, 6: 0.44,
                7: 0.47, 8: 0.47, 9: 0.42, 10: 0.33, 11: 0.26, 12: 0.28}

# One-off shocks, added 2026-08-21. AR(1) noise alone produced a series that
# still looked too regular: every month sat on the same smooth envelope, which
# made the forecasts look better than a real small producer's ever would.
# These are ordinary business events, not disasters. Keyed by month index from
# 2021-08 = 0. Three land in the training window, two in the twelve-month
# holdout, so the backtest has to miss on something it could not have known.
SHOCKS = {
     9: (0.85, "washed-out farmers market season"),
    22: (1.18, "new co-op chain opening order"),
    34: (0.86, "regional grocer delisted for a month"),
    50: (1.16, "holiday gift-guide feature"),
    56: (0.88, "co-packer breakdown capped production"),
}


def build_demand():
    rows, e = [], 0.0
    for i, (y, m) in enumerate(MONTHS):
        # Innovation sd raised 0.075 -> 0.100 on 2026-08-21. At 0.075 the
        # backtest came in at 6.1% average error, which read as too good for a
        # five-SKU food producer and undercut the "an honest method misses"
        # point the session is built on. At 0.100 it lands near 8%.
        e = 0.35 * e + rng_d.gauss(0.0, 0.100)
        shock = SHOCKS[i][0] if i in SHOCKS else 1.0
        total = int(round(BASE_CASES * (MONTHLY_GROWTH ** i) * SEASON[m]
                          * math.exp(e) * shock))
        share = min(0.60, max(0.15, RETAIL_SHARE[m] + rng_d.gauss(0.0, 0.02)))
        retail = int(round(total * share))
        rows.append({"year": y, "month": m, "total_cases": total,
                     "wholesale_cases": total - retail, "retail_cases": retail})
    return rows

DEMAND = build_demand()

# ----------------------------------------------------------- item master -----
# Finished goods. share = base volume weight, q4 = holiday lift.

_STEADY = {1: 1.00, 2: 1.00, 3: 1.00, 4: 1.00, 5: 1.00, 6: 1.00,
           7: 1.00, 8: 1.00, 9: 1.02, 10: 1.06, 11: 1.10, 12: 1.05}
# Chutney is a holiday item, not a pantry staple. It barely moves Feb-Aug and
# then does most of its year in ten weeks. That is what strands inventory: you
# run it once in the fall, and whatever misses the season sits until the next.
_HOLIDAY = {1: 0.35, 2: 0.30, 3: 0.30, 4: 0.30, 5: 0.35, 6: 0.40,
            7: 0.45, 8: 0.55, 9: 0.90, 10: 1.80, 11: 2.60, 12: 2.20}

FG = {
    "WBP": {"name": "Wild Blueberry Preserves 9 oz", "share": 0.30, "profile": _STEADY,
            "life": 540, "jar": "JAR-9", "fruit": "FRT-BLU"},
    "DCC": {"name": "Door County Cherry Preserves 9 oz", "share": 0.22, "profile": _STEADY,
            "life": 540, "jar": "JAR-9", "fruit": "FRT-CHR"},
    # Artisan granola carries oil and no preservative. Four months is the honest
    # shelf life, not the six a shelf-stable preserve gets.
    "MPG": {"name": "Maple Pecan Granola 11 oz", "share": 0.20, "profile": _STEADY,
            "life": 120, "jar": "JAR-11", "fruit": None},
    "HOG": {"name": "Honey Oat Granola 11 oz", "share": 0.16, "profile": _STEADY,
            "life": 120, "jar": "JAR-11", "fruit": None},
    "CRC": {"name": "Cranberry Chutney 9 oz", "share": 0.12, "profile": _HOLIDAY,
            "life": 365, "jar": "JAR-9", "fruit": "FRT-CRN"},
}
FG_ORDER = ["WBP", "DCC", "MPG", "HOG", "CRC"]

# Minimum co-pack run, in cases. A small producer cannot ask a co-packer for
# 80 cases; there is a floor per SKU, and that floor is the real reason small
# food businesses end up holding stock long enough for it to date out. Slow
# months are where it bites: demand says 60 cases, the kettle says 250.
MIN_RUN = {"WBP": 300, "DCC": 275, "MPG": 300, "HOG": 300, "CRC": 200}

FLAT = {m: 1.0 for m in range(1, 13)}

# Inputs. life=None means non-perishable (packaging, services).
INPUTS = {
    "FRT-BLU": dict(name="Wild Blueberries, IQF", uom="lb", cost=4.20, life=365, acct="5000",
                    vendor="Midwest Fruit Supply", lot=25,
                    season={1: 1.22, 2: 1.30, 3: 1.32, 4: 1.28, 5: 1.18, 6: 1.02,
                            7: 0.80, 8: 0.74, 9: 0.82, 10: 0.95, 11: 1.06, 12: 1.14}),
    "FRT-CHR": dict(name="Door County Cherries, IQF", uom="lb", cost=3.85, life=365, acct="5000",
                    vendor="Midwest Fruit Supply", lot=25,
                    season={1: 1.20, 2: 1.26, 3: 1.28, 4: 1.24, 5: 1.12, 6: 0.98,
                            7: 0.76, 8: 0.78, 9: 0.90, 10: 1.02, 11: 1.10, 12: 1.16}),
    "FRT-CRN": dict(name="Cranberries, fresh", uom="lb", cost=2.35, life=21, acct="5000",
                    vendor="Midwest Fruit Supply", lot=25,
                    season={1: 1.15, 2: 1.25, 3: 1.35, 4: 1.40, 5: 1.40, 6: 1.35,
                            7: 1.28, 8: 1.15, 9: 0.95, 10: 0.72, 11: 0.70, 12: 0.88}),
    "SUG": dict(name="Cane Sugar", uom="lb", cost=0.62, life=730, acct="5000",
                vendor="Badger Ingredient Co.", lot=50, season=FLAT),
    "PEC": dict(name="Pectin", uom="lb", cost=8.40, life=730, acct="5000",
                vendor="Badger Ingredient Co.", lot=5, season=FLAT),
    "OAT": dict(name="Rolled Oats", uom="lb", cost=0.88, life=270, acct="5000",
                vendor="Badger Ingredient Co.", lot=50, season=FLAT),
    "PCN": dict(name="Pecan Halves", uom="lb", cost=9.60, life=180, acct="5000",
                vendor="Northwoods Nut & Syrup", lot=10,
                season={1: 0.92, 2: 0.98, 3: 1.04, 4: 1.08, 5: 1.12, 6: 1.14,
                        7: 1.14, 8: 1.12, 9: 1.06, 10: 0.96, 11: 0.86, 12: 0.88}),
    "MPL": dict(name="Grade A Maple Syrup", uom="gal", cost=38.00, life=730, acct="5000",
                vendor="Northwoods Nut & Syrup", lot=5,
                season={1: 1.10, 2: 1.12, 3: 1.02, 4: 0.84, 5: 0.82, 6: 0.88,
                        7: 0.94, 8: 0.98, 9: 1.02, 10: 1.06, 11: 1.08, 12: 1.10}),
    "HNY": dict(name="Wildflower Honey", uom="gal", cost=27.50, life=730, acct="5000",
                vendor="Northwoods Nut & Syrup", lot=5,
                season={1: 1.08, 2: 1.10, 3: 1.12, 4: 1.10, 5: 1.04, 6: 0.98,
                        7: 0.92, 8: 0.86, 9: 0.86, 10: 0.92, 11: 1.00, 12: 1.06}),
    "JAR-9": dict(name="9 oz Glass Jar", uom="ea", cost=0.42, life=None, acct="5100",
                  vendor="Clearwater Packaging", lot=240, season=FLAT),
    "JAR-11": dict(name="11 oz Glass Jar", uom="ea", cost=0.48, life=None, acct="5100",
                   vendor="Clearwater Packaging", lot=240, season=FLAT),
    "LID": dict(name="Lug Lid, 63mm", uom="ea", cost=0.11, life=None, acct="5100",
                vendor="Northline Glass", lot=1000, season=FLAT),
    "LBL": dict(name="Label Set, front/back", uom="ea", cost=0.16, life=None, acct="5100",
                vendor="Clearwater Packaging", lot=1000, season=FLAT),
    "CS-12": dict(name="12-Count Shipper Case", uom="ea", cost=1.05, life=None, acct="5100",
                  vendor="Clearwater Packaging", lot=100, season=FLAT),
    "COPACK": dict(name="Co-Pack Run", uom="hr", cost=145.00, life=None, acct="5200",
                   vendor="Rivertown Co-Pack", lot=1, season=FLAT),
}

# Bill of materials, per finished CASE (12 jars).
# COPACK is in HOURS per case. A co-pack line runs on the order of 50 cases an
# hour, so the coefficient is ~0.02, not 0.2. An earlier draft had it ten times
# too high, which put build cost above the wholesale price and made the business
# lose money on every wholesale case sold.
BOM = {
    "WBP": {"FRT-BLU": 4.2, "SUG": 2.6, "PEC": 0.09, "JAR-9": 12, "LID": 12, "LBL": 12, "CS-12": 1, "COPACK": 0.022},
    "DCC": {"FRT-CHR": 4.2, "SUG": 2.6, "PEC": 0.09, "JAR-9": 12, "LID": 12, "LBL": 12, "CS-12": 1, "COPACK": 0.022},
    "CRC": {"FRT-CRN": 3.6, "SUG": 1.9, "PEC": 0.06, "JAR-9": 12, "LID": 12, "LBL": 12, "CS-12": 1, "COPACK": 0.020},
    "MPG": {"OAT": 5.2, "PCN": 1.1, "MPL": 0.10, "JAR-11": 12, "LID": 12, "LBL": 12, "CS-12": 1, "COPACK": 0.018},
    "HOG": {"OAT": 5.6, "HNY": 0.08, "JAR-11": 12, "LID": 12, "LBL": 12, "CS-12": 1, "COPACK": 0.018},
}

COST_ESCALATION = 1.04          # per year on input base cost
CASE_PRICE = {2021: 40.50, 2022: 42.00, 2023: 43.75, 2024: 45.50, 2025: 47.25, 2026: 49.00}
JAR_PRICE = {2021: 9.00, 2022: 9.50, 2023: 10.00, 2024: 10.50, 2025: 11.00, 2026: 11.50}

# output price seasonality: discount the slow months, hold firm for the holidays
WS_SEASON = {1: 0.94, 2: 0.94, 3: 0.96, 4: 0.98, 5: 1.00, 6: 1.01,
             7: 1.02, 8: 1.02, 9: 1.03, 10: 1.05, 11: 1.06, 12: 1.05}
RT_SEASON = {1: 0.96, 2: 0.96, 3: 0.97, 4: 0.98, 5: 1.00, 6: 1.00,
             7: 1.00, 8: 1.00, 9: 1.02, 10: 1.06, 11: 1.12, 12: 1.12}

def input_cost(code, y, m):
    spec = INPUTS[code]
    base = spec["cost"] * (COST_ESCALATION ** (y - 2021))
    return round(base * spec["season"][m] * rng.uniform(0.985, 1.015), 4)

def ws_price(y, m):
    return round(CASE_PRICE[y] * WS_SEASON[m], 2)

def rt_price(y, m):
    return round(JAR_PRICE[y] * RT_SEASON[m], 2)

def case_cost(y, m):
    """Weighted average build cost of one finished case, current month prices."""
    tot = 0.0
    for code, bom in BOM.items():
        c = sum(qty * input_cost(k, y, m) for k, qty in bom.items())
        tot += c * FG[code]["share"]
    return round(tot / sum(FG[c]["share"] for c in FG), 4)

# --------------------------------------------------------------- customers ---

CUSTOMERS = ["Willow Creek Co-op", "Hilltop Grocery", "Kickapoo Market",
             "Prairie Table Foods", "Northfield Provisions", "Bergstrom Family Market",
             "Lake Pepin Mercantile", "St. Croix Natural Foods", "Cedar & Sage Grocery",
             "Driftless Food Hub", "Ellsworth Village Store", "Chippewa Valley Co-op",
             "Menomonie Corner Market", "Stone Barn Provisions", "Maiden Rock Trading Co.",
             "Bluff Country Grocers"]

VARIANTS = {
    "Willow Creek Co-op": ["Willow Creek Co-op", "Willow Creek Coop", "WILLOW CREEK CO-OP"],
    "Kickapoo Market": ["Kickapoo Market", "Kickapoo Mkt"],
    "Chippewa Valley Co-op": ["Chippewa Valley Co-op", "Chippewa Valley Co op"],
    "Bergstrom Family Market": ["Bergstrom Family Market", "Bergstrom Family Mkt"],
    "Hilltop Grocery": ["Hilltop Grocery", "Hilltop Grocery LLC"],
}

def spell(c):
    return rng.choice(VARIANTS.get(c, [c]))

# ------------------------------------------------------------------ ledger ---

ACCOUNTS = [("1000", "Checking - Community First"), ("1200", "Accounts Receivable"),
            ("1400", "Inventory Asset"), ("2000", "Accounts Payable"),
            ("4000", "Sales - Wholesale"), ("4100", "Sales - Retail"),
            ("4200", "Shipping Income"), ("4900", "Returns & Allowances"),
            ("5000", "COGS - Ingredients"), ("5100", "COGS - Packaging"),
            ("5200", "COGS - Co-Packing Fees"), ("5300", "COGS - Spoilage & Waste"),
            ("6000", "Advertising & Promotion"), ("6100", "Market Fees & Booth Rent"),
            ("6200", "Insurance"), ("6300", "Rent - Commercial Kitchen"),
            ("6400", "Payroll Expense"), ("6500", "Office Supplies"),
            ("6600", "Bank & Merchant Fees"), ("6700", "Vehicle & Delivery")]

ledger = {a: [] for a, _ in ACCOUNTS}
_doc = {"INV": 1000, "SR": 500, "CM": 100, "JE": 20, "BILL": 300, "CHK": 2000, "IA": 700}

def docnum(k):
    _doc[k] += 1
    return str(_doc[k])

def post(acct, d, ttype, num, name, item, memo, qty, uom, unit, amount, life, expires, split):
    ledger[acct].append(dict(date=d, type=ttype, num=num, name=name, item=item, memo=memo,
                             qty=qty, uom=uom, unit=unit, amount=round(amount, 2),
                             life=life, expires=expires, split=split))

def allocate(total, weights):
    """Split an integer total across buckets by weight, exactly."""
    s = sum(weights)
    raw = [total * w / s for w in weights]
    out = [int(x) for x in raw]
    rem = total - sum(out)
    order = sorted(range(len(raw)), key=lambda i: raw[i] - out[i], reverse=True)
    for i in range(rem):
        out[order[i % len(order)]] += 1
    return out

def chunk(total, n, lo, hi):
    n = max(1, min(n, max(1, total // max(1, lo))))
    parts = [lo] * n
    left = total - lo * n
    guard = 0
    while left > 0 and guard < 20000:
        i = rng.randrange(n)
        room = hi - parts[i]
        if room > 0:
            take = min(room, left, rng.randint(1, max(1, hi // 3)))
            parts[i] += take
            left -= take
        guard += 1
    if left:
        parts[rng.randrange(n)] += left
    return [p for p in parts if p > 0]

def money(x):
    s = f"{abs(x):,.2f}"
    return f"-{s}" if x < 0 else s

def qfmt(x):
    if x is None:
        return ""
    return f"{x:,.2f}".rstrip("0").rstrip(".") if isinstance(x, float) else f"{x:,}"

# -------------------------------------------------------- inventory + build --

# Product split for every month, precomputed so a production run can look back
# at recent months the way an owner actually projects.
SPLITS = []
for _row in DEMAND:
    _m = _row["month"]
    _w = [FG[c]["share"] * FG[c]["profile"][_m] for c in FG_ORDER]
    _per = dict(zip(FG_ORDER, allocate(_row["total_cases"], _w)))
    _ws, _rt = {}, {}
    for c in FG_ORDER:
        r = int(round(_per[c] * _row["retail_cases"] / max(1, _row["total_cases"])))
        _rt[c] = min(r, _per[c])
        _ws[c] = _per[c] - _rt[c]
    SPLITS.append(dict(per=_per, ws=_ws, rt=_rt))

fg_lots = {c: [] for c in FG}          # [expiry_date, qty_cases, unit_cost]
truth = []

for i, row in enumerate(DEMAND):
    y, m = row["year"], row["month"]
    m_start = date(y, m, 1)
    wsp, rtp = ws_price(y, m), rt_price(y, m)
    ccost = case_cost(y, m)
    per_prod, prod_ws, prod_rt = SPLITS[i]["per"], SPLITS[i]["ws"], SPLITS[i]["rt"]

    # ---- production runs ----------------------------------------------------
    # A co-packer runs a SKU every few months, not every month, so finished
    # goods sit long enough to age. The owner sizes each run off the last couple
    # of months, which is exactly the gut method this webinar argues against.
    # It overshoots hardest heading into January, so the spoilage in this file
    # is caused by the very error beat 6 exists to expose.
    produced = {}
    for c in FG_ORDER:
        on_hand = sum(l[1] for l in fg_lots[c])
        produced[c] = 0
        if on_hand >= 0.6 * per_prod[c]:
            continue
        cover = rng.randint(2, 3)
        naive = ((SPLITS[i - 1]["per"][c] + SPLITS[i - 2]["per"][c]) / 2.0
                 if i >= 2 else per_prod[c])
        qty = max(0, int(round(naive * cover * rng.gauss(1.05, 0.12) - on_hand)))
        if qty > 0:
            qty = max(qty, MIN_RUN[c])   # the co-packer will not run less
        produced[c] = qty
        if qty > 0:
            fg_lots[c].append([m_start + timedelta(days=FG[c]["life"]), qty, ccost])

    # ---- purchase the inputs those runs consume ----------------------------
    need_in = {}
    for c, qty in produced.items():
        for code, per in BOM[c].items():
            need_in[code] = need_in.get(code, 0.0) + per * qty
    for code, qty in sorted(need_in.items()):
        if qty <= 0:
            continue
        spec = INPUTS[code]
        unit = input_cost(code, y, m)
        cheap = spec["season"][m] < 0.90 and spec["life"] and spec["life"] >= 180
        buy = qty * (rng.uniform(1.45, 1.75) if cheap else rng.uniform(1.0, 1.12))
        lot = spec["lot"]
        buy = math.ceil(buy / lot) * lot
        for part in chunk(int(buy), rng.randint(1, 2), lot, max(lot, int(buy))):
            d = weekday_in(y, m)
            exp = mdy(d + timedelta(days=spec["life"])) if spec["life"] else ""
            memo = "Harvest buy, forward cover" if cheap else spec["name"]
            post(spec["acct"], d, "Bill", docnum("BILL"), spec["vendor"], code, memo,
                 part, spec["uom"], unit, part * unit,
                 spec["life"] or "", exp, "2000 Accounts Payable")

    # ---- wholesale invoices -------------------------------------------------
    ws_rev = 0.0
    for c in FG_ORDER:
        if prod_ws[c] <= 0:
            continue
        n = max(1, int(round(prod_ws[c] / 11.0)))
        for cases in chunk(prod_ws[c], n, 4, 34):
            d = weekday_in(y, m)
            cust = rng.choice(CUSTOMERS)
            num = docnum("INV")
            amt = round(cases * wsp, 2)
            ws_rev += amt
            post("4000", d, "Invoice", num, spell(cust), c, FG[c]["name"], cases, "cs",
                 wsp, amt, FG[c]["life"], mdy(d + timedelta(days=FG[c]["life"])),
                 "1200 Accounts Receivable")
            post("1200", d, "Invoice", num, spell(cust), c, FG[c]["name"], cases, "cs",
                 wsp, amt, "", "", "4000 Sales - Wholesale")
            if rng.random() < 0.35:
                ship = round(rng.uniform(18.0, 74.0), 2)
                post("4200", d, "Invoice", num, spell(cust), "", "Freight", "", "", "",
                     ship, "", "", "1200 Accounts Receivable")

    # ---- retail: markets, holiday fairs, online ----------------------------
    events = []
    if m in (6, 7, 8, 9, 10):
        events += [("Farmers Market", s) for s in saturdays_in(y, m)]
    if m in (11, 12):
        events += [("Holiday Fair", s) for s in saturdays_in(y, m)[:3]]
    events += [("Online Store", weekday_in(y, m)) for _ in range(rng.randint(3, 5))]
    rt_rev = 0.0
    for c in FG_ORDER:
        jars = prod_rt[c] * 12
        if jars <= 0:
            continue
        picks = rng.sample(events, k=min(len(events), rng.randint(2, 4)))
        for nm_d, q in zip(picks, chunk(jars, len(picks), 3, max(3, jars))):
            nm, d = nm_d
            amt = round(q * rtp, 2)
            rt_rev += amt
            memo = (f"{nm} {d.strftime('%m/%d')}" if nm != "Online Store" else "Web orders batch")
            post("4100", d, "Sales Receipt", docnum("SR"), nm, c, memo, q, "jar",
                 rtp, amt, FG[c]["life"], mdy(d + timedelta(days=FG[c]["life"])),
                 "1000 Checking - Community First")

    # ---- consume inventory FIFO, then expire what is left -------------------
    spoil_units, spoil_value = 0, 0.0
    spoil_by = {c: 0 for c in FG_ORDER}
    for c in FG_ORDER:
        want = per_prod[c]
        fg_lots[c].sort(key=lambda l: l[0])
        for lot in fg_lots[c]:
            if want <= 0:
                break
            take = min(want, lot[1])
            lot[1] -= take
            want -= take
        m_end = date(y, m, dim(y, m))
        keep = []
        for exp, q, uc in fg_lots[c]:
            if q <= 0:
                continue
            if exp <= m_end:
                spoil_units += q
                spoil_value += q * uc
                spoil_by[c] += q
                post("5300", m_end, "Inventory Adjustment", docnum("IA"), "",
                     c, f"Expired lot, past date {exp.strftime('%m/%d/%Y')}",
                     q, "cs", round(uc, 4), q * uc, FG[c]["life"], mdy(exp),
                     "1400 Inventory Asset")
            else:
                keep.append([exp, q, uc])
        fg_lots[c] = keep

    # ---- returns ------------------------------------------------------------
    for _ in range(1 if rng.random() < 0.55 else 0):
        d = weekday_in(y, m)
        c = rng.choice(FG_ORDER)
        q = rng.randint(1, 4)
        post("4900", d, "Credit Memo", docnum("CM"), spell(rng.choice(CUSTOMERS)), c,
             "Return, damaged in transit", q, "cs", wsp, -q * wsp,
             FG[c]["life"], "", "1200 Accounts Receivable")

    # ---- cash application ---------------------------------------------------
    for _ in range(rng.randint(9, 14)):
        d = weekday_in(y, m)
        amt = round(rng.uniform(400, 3400), 2)
        post("1000", d, "Deposit", "", "", "", "Customer payments", "", "", "",
             amt, "", "", "1200 Accounts Receivable")
        post("1200", d, "Payment", "", spell(rng.choice(CUSTOMERS)), "", "", "", "", "",
             -amt, "", "", "1000 Checking - Community First")

    # ---- operating expenses -------------------------------------------------
    post("6300", m_start, "Check", docnum("CHK"), "Falls Commercial Kitchen", "",
         "Monthly kitchen rent", "", "", "", 1450.00, "", "", "1000 Checking - Community First")
    post("6200", date(y, m, 5), "Check", docnum("CHK"), "Cedar Ridge Insurance", "",
         "Liability premium", "", "", "", 268.00, "", "", "1000 Checking - Community First")
    for _ in range(2):
        post("6400", weekday_in(y, m), "Check", docnum("CHK"), "Payroll", "",
             "Semi-monthly payroll", "", "", "", round(rng.uniform(2800, 4900), 2),
             "", "", "1000 Checking - Community First")
    if m in (6, 7, 8, 9, 10):
        post("6100", weekday_in(y, m), "Expense", "", "River Falls Farmers Market", "",
             "Booth fees", "", "", "", round(rng.uniform(120, 320), 2),
             "", "", "1000 Checking - Community First")
    for acct, vendor, memo, lo, hi in (("6000", "Social Ads", "Social ads", 60, 420),
                                       ("6500", "Office supply", "Shipping supplies, misc", 25, 190),
                                       ("6600", "Merchant services", "Card processing fees", 90, 460),
                                       ("6700", "Fuel & delivery", "Delivery route", 110, 540)):
        if rng.random() < 0.85:
            post(acct, weekday_in(y, m), "Expense", "", vendor, "", memo, "", "", "",
                 round(rng.uniform(lo, hi), 2), "", "", "1000 Checking - Community First")

    # ---- accountant reclass, twice a year -----------------------------------
    if m in (6, 12) and rng.random() < 0.7:
        d = date(y, m, dim(y, m))
        amt = round(rng.uniform(120, 900), 2)
        post("4000", d, "Journal Entry", docnum("JE"), "", "",
             "Reclass wholesale/retail cutoff", "", "", "", -amt, "", "", "4100 Sales - Retail")
        post("4100", d, "Journal Entry", docnum("JE"), "", "",
             "Reclass wholesale/retail cutoff", "", "", "", amt, "", "", "4000 Sales - Wholesale")

    truth.append(dict(period=f"{y}-{m:02d}", year=y, month=m,
                      total_cases=row["total_cases"],
                      wholesale_cases=row["wholesale_cases"],
                      retail_cases=row["retail_cases"],
                      cases_produced=sum(produced.values()),
                      wholesale_price=wsp, retail_jar_price=rtp,
                      unit_cost_per_case=round(ccost, 2),
                      wholesale_revenue=round(ws_rev, 2),
                      retail_revenue=round(rt_rev, 2),
                      spoiled_cases=spoil_units,
                      spoilage_cost=round(spoil_value, 2),
                      **{f"sold_{c}": per_prod[c] for c in FG_ORDER},
                      **{f"made_{c}": produced[c] for c in FG_ORDER},
                      **{f"spoiled_{c}": spoil_by[c] for c in FG_ORDER}))

# ------------------------------------------------------------------ output ---

COLS = ["DATE", "TRANSACTION TYPE", "NUM", "NAME", "ITEM", "MEMO/DESCRIPTION",
        "QTY", "UOM", "UNIT PRICE", "AMOUNT", "SHELF LIFE (DAYS)", "EXPIRES",
        "SPLIT", "BALANCE"]
W = len(COLS)

def pad(*cells):
    c = list(cells)
    return c + [""] * (W - len(c))

with open(GL_PATH, "w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh)
    w.writerow(pad(COMPANY))
    w.writerow(pad("General Ledger"))
    w.writerow(pad("August 1, 2021 - July 31, 2026"))
    w.writerow(pad("Accrual Basis"))
    w.writerow(pad())
    w.writerow(COLS)
    for num, label in ACCOUNTS:
        rows = sorted(ledger[num], key=lambda r: (r["date"], r["num"]))
        w.writerow(pad())
        w.writerow(pad(f"{num} {label}"))
        w.writerow(pad("", "", "", "", "", "Beginning Balance", "", "", "", "", "", "", "", "0.00"))
        bal = 0.0
        for r in rows:
            bal += r["amount"]
            amt = money(r["amount"])
            if r["amount"] < 0 and rng.random() < 0.30:
                amt = f"({money(-r['amount'])})"
            memo = r["memo"] + (" " if r["memo"] and rng.random() < 0.04 else "")
            unit = f"{r['unit']:,.4f}".rstrip("0").rstrip(".") if r["unit"] != "" else ""
            w.writerow([mdy(r["date"]), r["type"], r["num"], r["name"], r["item"], memo,
                        qfmt(r["qty"]) if r["qty"] != "" else "", r["uom"], unit,
                        amt, r["life"], r["expires"], r["split"], money(bal)])
        w.writerow(pad("", "", "", "", "", f"Total for {num} {label}", "", "", "", money(bal)))
    w.writerow(pad())

with open(TRUTH_PATH, "w", newline="", encoding="utf-8") as fh:
    cols = list(truth[0].keys())
    wr = csv.DictWriter(fh, fieldnames=cols)
    wr.writeheader()
    wr.writerows(truth)

n = sum(len(v) for v in ledger.values())
sp = sum(r["spoiled_cases"] for r in truth)
sv = sum(r["spoilage_cost"] for r in truth)
print(f"ledger lines     : {n:,}")
print(f"months           : {len(truth)}  ({truth[0]['period']} .. {truth[-1]['period']})")
print(f"cases first/last : {truth[0]['total_cases']:,} / {truth[-1]['total_cases']:,}")
print(f"spoiled cases    : {sp:,}   (${sv:,.0f} written off over 60 months)")
made = sum(r["cases_produced"] for r in truth)
print(f"spoilage rate    : {sp / max(1, made) * 100:.1f}% of cases produced")
for c in FG_ORDER:
    s = sum(r[f"spoiled_{c}"] for r in truth)
    mk = sum(r[f"made_{c}"] for r in truth)
    print(f"   {c} life {FG[c]['life']:>3}d  made {mk:>6,}  spoiled {s:>5,}  ({s / max(1, mk) * 100:>4.1f}%)")
print(f"GL               : {os.path.basename(GL_PATH)}")
print(f"truth            : {os.path.basename(TRUTH_PATH)}")
