"""
build_handouts.py — generate both handouts, with prompts pulled from the deck.

The handouts promise the audience the exact prompts they watched run. If the
prompts were retyped here they would drift the first time a slide changed, and
nobody would notice until someone pasted one and got a different answer. So the
prompt bodies are EXTRACTED from slides/webinar.qmd at build time. Edit a prompt
on a slide, rerun this, and the handouts follow.

Run from the project root:

    python3 handout/build_handouts.py
    cd handout && quarto render handout.qmd && quarto render claude-code.qmd

Outputs (overwritten, do not hand-edit):
    handout/handout.qmd      the written procedure
    handout/claude-code.qmd  repeating the analysis in Claude Code
"""

import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DECK = os.path.join(ROOT, "slides", "webinar.qmd")

ZIP_URL = "ljkelly3141.github.io/sbaic-forecasting"


# Prompts are matched by their opening words, not by position. Position broke
# the first time a fenced block was added to a slide: the CSV view on slide 6
# silently shifted every index by one and the handouts would have shipped the
# wrong prompts under the right headings.
PROMPT_KEYS = {
    "loose":    "Here's my general ledger for the last five years",
    "extract":  "sold per month, by product",
    "method":   "Now build me a method I can reuse",
    "test":     "Now run a test on the forecasting method",
    "buying":   "Now turn the forecast into a buying plan",
}


def prompts_from_deck():
    """Pull each prompt out of the deck by matching its opening line."""
    src = open(DECK).read()
    blocks = [b.rstrip() for b in re.findall(r"```(?:markdown)?\n(.*?)```", src, re.S)]
    out = {}
    for key, needle in PROMPT_KEYS.items():
        hits = [b for b in blocks if needle in b]
        if len(hits) != 1:
            sys.exit(f"prompt '{key}': expected 1 block matching "
                     f"{needle!r}, found {len(hits)}. The deck changed; "
                     f"update PROMPT_KEYS.")
        out[key] = hits[0]
    return out


def verbatim(text):
    """A fenced block for the PDF. Quarto renders these as shaded verbatim."""
    return "```\n" + text.rstrip() + "\n```"


PREAMBLE = r"""---
title: "%(title)s"
subtitle: "%(subtitle)s"
author: "Logan Kelly, PhD & Taylor Mueller | Small Business AI Center | UW-River Falls"
date: "2026-08-21"
format:
  pdf:
    documentclass: article
    geometry:
      - margin=0.8in
    fontsize: 10pt
    colorlinks: true
    linkcolor: uwrfred
    urlcolor: uwrfred
    include-in-header:
      text: |
        \usepackage{booktabs}
        \usepackage{xcolor}
        \definecolor{uwrfred}{HTML}{BE0F34}
        \definecolor{shadecolor}{HTML}{F5F5F5}
        \usepackage{enumitem}
        \setlist{nosep, leftmargin=1.2em}
        \usepackage{titlesec}
        \titleformat{\section}{\large\bfseries\color{uwrfred}}{}{0em}{}[\vspace{-0.3em}\rule{\textwidth}{0.5pt}]
        \titleformat{\subsection}{\normalsize\bfseries}{}{0em}{}
        \titlespacing*{\section}{0pt}{1.1em}{0.4em}
        \titlespacing*{\subsection}{0pt}{0.7em}{0.2em}
        \usepackage{fancyhdr}
        \pagestyle{fancy}
        \fancyhf{}
        \fancyfoot[C]{\small\color{gray} Small Business AI Center}
        \fancyfoot[R]{\small\color{gray}\thepage}
        \renewcommand{\headrulewidth}{0pt}
---

\begin{center}
{\small Small Business AI Center · Capital Readiness Program \& SSBCI · Office of Business \& Entrepreneurship}
\end{center}

"""


def build_procedure(p):
    bare, extract, method, test, buying = (
        p["loose"], p["extract"], p["method"], p["test"], p["buying"])
    return (PREAMBLE % dict(
        title="No, AI Can't Predict Your Sales",
        # No backslash escapes here: YAML double-quoted strings reject them.
        subtitle="The Written Procedure: Sales Forecasting and Inventory Planning",
    )) + f"""
\\section{{What a forecast actually is}}

Nobody can predict your sales, and neither can an AI. What you can build is a
procedure.

\\begin{{quote}}
\\textbf{{A forecast is a prediction that comes from a repeatable process, stated
precisely enough to be scored, and improved over time.}}
\\end{{quote}}

A forecast \\textbf{{is}} a prediction. The difference is not that one sees the
future. The difference is that one of them leaves a trail.

- **Repeatable.** Written as steps, so someone else runs it and gets your answer.
- **Scoreable.** Stated precisely enough that you can check it against what happened.
- **Improvable.** Rerun next month with new data. The first run is the worst one you will ever do.

That is what a lender is asking for when they ask for projections. Not a number.
A number plus the method behind it.

\\section{{Before you start}}

- **Twelve months of sales history, minimum.** Two years or more is better. You
  need to see each calendar month at least twice to know what is seasonal.
- **Whatever your system exports.** A general ledger, a sales report, a
  spreadsheet. It does not need to be clean. Do not tidy it first.
- **One product line to begin with.** The session forecasts preserves, not the
  whole catalogue. Narrow first, generalise later.
- **An AI assistant that accepts file uploads.**

The most common reason people never start is waiting until the data is tidy.
Skip that. The mess is the normal case.

\\section{{Step 1 --- What did we actually sell?}}

\\subsection{{A prompt you might try}}

{verbatim(bare)}

It will answer. It will also decide three things for you, silently: which rows
count as a sale, whether the answer is in cases or jars, and whether the mirror
entries in Accounts Receivable count.

Is that acceptable? Sometimes. A loose prompt is a fine way to see what is in a
file. But then one of two things has to happen: you add a layer of checking, or
you write a prompt that specifies those answers yourself.

\\subsection{{C.O.R.E., four parts of a prompt you can check}}

- **Context.** What it cannot know but needs to. What you sell, in what units.
- **Objective.** One narrow question, stated so exactly one kind of answer satisfies it.
- **Reasoning.** The method you want used, named. This is the part people leave out.
- **Evaluation.** How you will know it worked.

One prompt, one job. A big question gets broken into several prompts.

\\subsection{{The same prompt, using C.O.R.E.}}

{verbatim(extract)}

**Change Context and Reasoning to match your own books.** Your account names
will differ. The three traps usually do not: double-counted mirror accounts,
mixed units, and non-sales rows sitting in the same file.

\\subsection{{How you will know if it is wrong}}

- **Does the annual total tie to something you already know?** Your tax return, your deposits.
- **Do two or three months you remember look right?** You lived through them.
- **Did it state the conversion it used?** If it did not say, it still made one.

Silence is not the absence of an assumption. If a number looks wrong, ask it to
show the rows behind that month.

\\section{{Step 2 --- What will we sell?}}

Two things drive next month, and you already know both.

- **Trend.** The general direction underneath the seasons. Up, down or flat.
- **Seasonal variation.** The time of year. Same direction every year.

Neither is exotic. What you do not have is the number, and the number is what
turns a feeling into a method.

\\subsection{{Build the method and document it}}

{verbatim(method)}

**This is the forecast, not the test.** It uses everything you have, holds
nothing back, and produces the twelve months you would actually plan against.
Testing is a separate job and it comes next. Confusing the two is the most
common mistake in this whole procedure.

The line doing the work is *"write each step as a numbered instruction I could
hand to someone else and have them get the same answer."* That is repeatability
in plain English, and it is the definition from page one.

\\subsection{{Read the three plots before you trust anything}}

- **Fitted against actual.** Does it track the shape of your history?
- **The seasonal index.** Does it match a business you already know? A deep
  January and a heavy Q4 should look right to you, or something is wrong upstream.
- **The forecast.** Is the level plausible?

\\section{{Testing it, the honest way}}

{verbatim(test)}

The load-bearing line is *"never let a fit see the month it is forecasting."*
Without it the test is worthless, and it will look **better**, not worse. That is
what makes it dangerous.

\\subsection{{Reading the score}}

**MAPE** is mean absolute percentage error. Take each forecast, ask how far off
it was as a percent, drop the sign, and average.

- **Percent, not units,** because a 30-case miss in your slowest month is far
  worse than a 30-case miss in your busiest.
- **Absolute,** because if you keep the signs, an overshoot cancels an
  undershoot and the average tells you the method is perfect when it is not.

On the sample business the method scores **9.2\\% one month ahead, 10.0\\% at six
months, and 10.5\\% at twelve.** Error growing with the horizon is the expected
shape. If yours comes back at 2\\%, you have almost certainly let the test see
the answer.

There are other measures. We use this one because it is easy to interpret.

\\section{{So how many do we make?}}

The forecast is not the answer. It lands in the middle of what might happen, so
roughly half the time reality comes in above it.

Put the forecast next to what actually happens in that month:

\\begin{{center}}
\\begin{{tabular}}{{lrrr}}
\\toprule
\\textbf{{Month}} & \\textbf{{Forecast}} & \\textbf{{Lowest seen}} & \\textbf{{Highest seen}} \\\\
\\midrule
Aug 2026 & 485 & 266 & 500 \\\\
Sep 2026 & 463 & 276 & 466 \\\\
Oct 2026 & 560 & 292 & 626 \\\\
Nov 2026 & 699 & 396 & 633 \\\\
Dec 2026 & 667 & 339 & 605 \\\\
Jan 2027 & 265 & 149 & 235 \\\\
\\bottomrule
\\end{{tabular}}
\\end{{center}}

**Nobody can tell you the buffer, and this handout will not try.** You know your
supplier, your shelf and which mistake hurts you more. What the table does is
put the forecast beside five years of reality for that same month so you can
decide with something in front of you.

Note what November says: the forecast is **higher than the best November on
record.** That is what growth looks like, and it is also worth a second thought
before you commit to it.

\\section{{Step 3 --- What do we buy, and when?}}

{verbatim(buying)}

Everything in that Context block came from the owner, not the file. What a
stockout costs, what holding extra costs, how long each input lasts, and how
much stock you already have. The AI cannot know any of it and it will not ask.

\\subsection{{Sort by shelf life first, then by price}}

The sample business shows it cleanly. Cranberries swing **100\\%** in price across
the year; blueberries only **78\\%**. The bigger discount belongs to cranberries,
and it is taken **zero times in five years**, because cranberries last 21 days
and blueberries last a year.

The bigger discount is the one you can never take. The column that decides your
buying calendar is not the price column.

\\section{{Monday}}

Three blocks of twenty minutes.

1. **Export your sales and get them by month.** Do not clean the export. Ask for
   it by month, and say what a unit is.
2. **Build the method and make it write the steps down.** Get your twelve months.
3. **Test it on months you already know.** Now you have a number *and* how wrong
   it usually is.

An hour. Then you have something a lender can read.

Put a reminder on the first of the month. The whole point is the rerun.

\\section{{Files}}

Slides, this procedure, the Claude Code walkthrough, and the full sample ledger:

\\begin{{center}}
\\Large\\textbf{{\\href{{https://{ZIP_URL}}}{{{ZIP_URL}}}}}
\\end{{center}}

\\vspace{{0.5em}}

\\noindent\\textbf{{Logan Kelly, PhD}} · Codirector, Small Business AI Center · Professor of Economics, UW--River Falls\\\\
logan.kelly@business.wisconsin.edu · logan.kelly@uwrf.edu · 715-425-3335

\\noindent\\textbf{{Taylor Mueller}} · Student AI Consultant, Small Business AI Center

\\vspace{{0.4em}}

\\noindent\\footnotesize Driftless Pantry, LLC is a synthetic business. The ledger is
generated data, built so the answers are known and the forecasts can be scored.
"""


def build_claude_code(p):
    extract, method, test, buying = (
        p["extract"], p["method"], p["test"], p["buying"])
    return (PREAMBLE % dict(
        title="Repeat This Analysis Yourself",
        subtitle="Step by step, using Claude Code",
    )) + f"""
\\section{{Why Claude Code and not a chat window}}

In the session we did this in a chat assistant, which is the right place to
start. Claude Code is the same idea with one difference that matters: it writes
and runs actual code on your own machine, on your own files.

That changes what you end up holding.

- A chat assistant gives you **an answer.** You have to trust it.
- Claude Code gives you **a script that produced the answer.** You can read it, rerun it next month, and hand it to your accountant.

For a forecast you intend to show a lender, the script is the point. It is the
difference between "the AI said 485" and "here is the procedure, here is what it
scored on the last twelve months, run it yourself."

\\section{{What you need}}

- **Claude Code.** Install instructions: \\href{{https://claude.com/claude-code}}{{claude.com/claude-code}}
- **Python 3.** macOS has it. On Windows, install from python.org.
- **The sample ledger** from the download bundle, or your own sales export.

\\section{{Set up a folder}}

Make an empty folder, put the data file in it, and start Claude Code there.

{verbatim('''mkdir forecasting-practice
cd forecasting-practice
# copy General_Ledger_Driftless_Pantry_Aug2021_Jul2026.CSV into this folder
claude''')}

Everything below is typed at the Claude Code prompt. It will ask permission
before it writes or runs anything. Read what it proposes and say yes.

\\section{{Step 0 --- Look before you leap}}

{verbatim('''Look at General_Ledger_Driftless_Pantry_Aug2021_Jul2026.CSV without
loading the whole thing. Show me the first 15 lines, then tell me:
how many rows, what the columns are, where the real header row is,
what account sections exist, and what units appear in the UOM column.
Do not write any analysis code yet.''')}

You should learn that the header is not row 1, that there are twenty account
sections stacked in one column, and that the units column mixes cases and jars.
That is a normal accounting export, not a broken file.

\\section{{Step 1 --- Extract monthly sales, as a script}}

Paste the same C.O.R.E. prompt from the session, with one sentence added at the
end so you get a script instead of a chat answer.

{verbatim(extract)}

\\noindent Then add:

{verbatim('''Write this as a Python script called extract_sales.py that saves
monthly_sales.csv, rather than doing the arithmetic in your reply.
Print the monthly table when it runs so I can see it.''')}

**Check it before moving on.** Ask for the guardrail explicitly:

{verbatim('''Add a check to extract_sales.py that fails loudly if the wholesale
row count does not equal the Accounts Receivable row count, or if any
sales row has a unit other than cases or jars. I would rather it stop
than quietly give me a wrong number.''')}

That check is the whole lesson from step 1, turned into code that will still be
protecting you in six months when you have forgotten why.

\\section{{Step 2 --- Build the method, then test it}}

{verbatim(method)}

\\noindent Then:

{verbatim('''Write this as forecast.py. It should read monthly_sales.csv, and
have one function that takes a history and a target month and returns
the forecast. Keep it to arithmetic I can follow. No forecasting
libraries.''')}

Now the part that matters. Paste the out-of-sample test:

{verbatim(test)}

\\noindent Then:

{verbatim('''Add this to forecast.py as a backtest function and print a table:
one row per horizon, with the MAPE and how many forecasts it is based on.
Then plot forecast against actual for each horizon and save it as a PNG.''')}

**Where this usually goes wrong.** The most common bug is letting the fit see
the month it is forecasting. If your MAPE comes back very low, say this:

{verbatim('''Prove the backtest is not leaking. For each horizon, print the last
month included in the fit and the month being forecast, for the first
and last forecast. I want to confirm the fit never sees its own target
or anything after it.''')}

\\section{{Step 3 --- Turn the forecast into a buying plan}}

{verbatim(buying)}

\\noindent Then:

{verbatim('''Write this as buying_plan.py. Pull the shelf life and unit prices
straight from the ledger rather than hard-coding them, and print which
inputs I can buy ahead and which I cannot.''')}

\\section{{Doing it again next month}}

That is the payoff. You now have three scripts and a folder.

{verbatim('''I have an updated export with one more month in it. Rerun the whole
pipeline, and tell me two things: what the new forecast is, and whether
the backtest error got better or worse than last month.''')}

If the error is drifting up, the method is going stale and something in the
business has changed. That is useful information, and you only get it because
you wrote the score down the first time.

\\section{{Two habits worth keeping}}

- **Make it fail loudly.** Anything that silently drops rows will eventually
  cost you money. Ask for hard errors, not warnings.
- **Never let it fill in missing data without telling you.** If a month is
  missing from your export, you want to know, not to receive a smoothed estimate
  that looks like a measurement.

\\section{{Files}}

\\begin{{center}}
\\Large\\textbf{{\\href{{https://{ZIP_URL}}}{{{ZIP_URL}}}}}
\\end{{center}}

\\vspace{{0.5em}}

\\noindent\\textbf{{Dr. Logan Kelly}} · Codirector, Small Business AI Center · Professor of Economics, UW--River Falls\\\\
logan.kelly@business.wisconsin.edu · logan.kelly@uwrf.edu · 715-425-3335
"""


def main():
    p = prompts_from_deck()
    for name, text in (("handout.qmd", build_procedure(p)),
                       ("claude-code.qmd", build_claude_code(p))):
        path = os.path.join(HERE, name)
        with open(path, "w") as fh:
            fh.write(text)
        print(f"  wrote handout/{name}")
    print(f"\nprompts mirrored verbatim from slides/webinar.qmd "
          f"({len(p)} matched by content)")


if __name__ == "__main__":
    main()
