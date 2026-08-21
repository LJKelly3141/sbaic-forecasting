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


def prompts_from_deck():
    """Return the fenced blocks from the deck, in slide order."""
    src = open(DECK).read()
    blocks = re.findall(r"```(?:markdown)?\n(.*?)```", src, re.S)
    if len(blocks) < 7:
        sys.exit(f"expected 7 fenced blocks in the deck, found {len(blocks)}")
    return [b.rstrip() for b in blocks]


def verbatim(text):
    """A fenced block for the PDF. Quarto renders these as shaded verbatim."""
    return "```\n" + text.rstrip() + "\n```"


PREAMBLE = r"""---
title: "%(title)s"
subtitle: "%(subtitle)s"
author: "Dr. Logan Kelly & Taylor Mueller | Small Business AI Center"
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
    bare, extract, method, rerun, test, buying = p[1], p[2], p[3], p[4], p[5], p[6]
    return (PREAMBLE % dict(
        title="No, AI Can't Predict Your Sales",
        # No backslash escapes here: YAML double-quoted strings reject them.
        # Pandoc escapes the ampersand for LaTeX on its own.
        subtitle="The Written Procedure: Sales Forecasting and Inventory Planning",
    )) + f"""
\\section{{A guess is a number. A forecast is a method.}}

Nobody can predict your sales, and neither can an AI. What you can build is a
**procedure**: something you run the same way every month, score against what
actually happened, and improve. That is what a lender is asking to see when they
ask for projections.

A forecast **is** a prediction. The difference is not that one sees the future.
The difference is that one of them leaves a trail.

**Four things make it a forecast rather than a guess.**

- **Repeatable.** Written down as steps, so someone else runs it and gets your answer.
- **Scoreable.** Tested on months you already know, so you know how wrong it usually is.
- **Improvable.** Rerun next month with new data. The first run is the worst one you will ever do.
- **Defensible.** When the bank asks how you got the number, you hand them the steps.

\\section{{Before you start}}

- **Twelve months of sales history, minimum.** Two years or more is better, because
  you need to see each calendar month at least twice to know what is seasonal.
- **Whatever your system exports.** A general ledger, a sales report, a spreadsheet.
  It does not need to be clean. Do not tidy it first.
- **An AI assistant that accepts file uploads.**

The single most common reason people never start is waiting until the data is
tidy. Skip that. The mess is the normal case and the procedure below is built
for it.

\\section{{Step 1 --- What did we actually sell?}}

\\subsection{{The prompt you would normally type}}

{verbatim(bare)}

There is nothing wrong with that as a question. The problem is that it leaves
three decisions to the AI, silently:

- Which rows count as a sale?
- What unit is each row measured in?
- Do the mirror entries in Accounts Receivable count?

It will answer all three for you, it will not tell you which way it went, and
the answer will look exactly as confident as a correct one.

\\subsection{{C.O.R.E. --- four parts of a prompt you can check}}

- **Context.** What the AI cannot know about your business, because it is not in the file.
- **Objective.** The one question, stated so that exactly one kind of answer satisfies it.
- **Reasoning.** The method you want used, named. This is the part people leave out.
- **Evaluation.** How you will know it worked, and how you are going to check.

A vague prompt is not a shorter prompt. It is a prompt that hands your method to
the model.

\\subsection{{The same question, asked so you can check it}}

{verbatim(extract)}

**Change the Context and Reasoning blocks to match your own books.** Your account
names will differ. The three traps usually do not: double-counted mirror
accounts, mixed units, and non-sales rows sitting in the same file.

\\subsection{{What to check before you go on}}

- Do the monthly totals look like your business? Compare two or three months you remember.
- Did it state the unit conversion it used?
- Does the annual total roughly match your tax return?

If a number looks wrong, say so and ask it to show the rows behind that month.

\\section{{Step 2 --- What will we sell next month?}}

Two things drive next month, and you already know both of them.

- **Trend.** When it keeps doing something generally. Up, down, or flat, underneath the seasons.
- **Seasonal variation.** When the time of year tells you how sales will vary. Every year, in the same direction.

Neither is exotic. You already sense both. What you do not have is the number,
and the number is what turns a feeling into a method.

\\subsection{{Build the method and write it down}}

{verbatim(method)}

The two lines doing the work are *"pretend the last few months have not happened
yet"* and *"write each step as a numbered instruction."* The first makes the test
in the next section possible. The second is repeatability, in plain English.

\\subsection{{Run it again without touching it}}

{verbatim(rerun)}

Change only the dates. If you find yourself editing the method to get a better
answer, you have stopped forecasting and started curve-fitting.

\\subsection{{Test it the honest way}}

{verbatim(test)}

\\subsection{{Reading the score}}

**MAPE** is mean absolute percentage error, and it is simpler than it sounds.
Take each forecast, ask how far off it was as a percent, throw away whether you
were high or low, and average those percentages.

- **Percent, not units,** because a 30-case miss in your slowest month is much
  worse than a 30-case miss in your busiest one.
- **Absolute,** because if you keep the signs a month you overshot cancels a
  month you undershot, and the average tells you the method is perfect when it
  is not.

**A number to hold on to.** On the sample business in this session, the method
misses by roughly 9 to 11 percent, and it gets worse the further ahead you look.
That is what an honest method looks like. If yours comes back at 2 percent, you
have almost certainly let the test see the answer.

\\section{{Step 3 --- What do we buy, and when?}}

{verbatim(buying)}

Everything in that Context block came from the owner, not the file. What a
stockout costs you, what holding extra costs you, how long each input lasts. The
AI cannot know any of it and it will not ask.

\\subsection{{The order quantity is not the forecast}}

This is the part that costs people money.

A forecast lands in the middle of what might happen. That means roughly half the
time, reality comes in above it. Order exactly the forecast and you run short
every other month.

**Order the forecast plus a cushion, and size the cushion from how wrong the
method usually is.** On the sample business, a 783-case forecast becomes an order
of about 907 once you want to be short only about one month in ten instead of
one in two.

How big a cushion is a business decision, not a statistical one. Ask which
mistake hurts more: an empty shelf in your best month, or cash tied up in stock
that is not moving.

\\subsection{{Sort by shelf life first, then by price}}

The sample business shows this cleanly. Cranberries swing 100 percent in price
across the year, blueberries only 78 percent. The bigger discount belongs to
cranberries, and it is taken zero times in five years, because cranberries last
21 days and blueberries last a year.

The bigger discount is the one you can never take. The column that decides your
buying calendar is not the price column.

\\section{{Monday}}

1. **Export twelve months of sales.** Whatever your system gives you. Messy is fine.
2. **Ask for it by month, and say what a unit is.** That one sentence catches most of it.
3. **Forecast a month you already know,** then score it. Ten minutes tells you whether to trust it.

Then put a recurring reminder on the first of the month. The whole point is the
rerun.

\\section{{Files}}

Slides, this procedure, the Claude Code walkthrough, and the full sample ledger:

\\begin{{center}}
\\Large\\textbf{{\\href{{https://{ZIP_URL}}}{{{ZIP_URL}}}}}
\\end{{center}}

\\vspace{{0.5em}}

\\noindent\\textbf{{Dr. Logan Kelly}} · Codirector, Small Business AI Center · Professor of Economics, UW--River Falls\\\\
logan.kelly@business.wisconsin.edu · logan.kelly@uwrf.edu · 715-425-3335

\\noindent\\textbf{{Taylor Mueller}} · Student AI Consultant, Small Business AI Center
"""


def build_claude_code(p):
    extract, method, test, buying = p[2], p[3], p[5], p[6]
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
difference between "the AI said 783" and "here is the procedure, here is what it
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
    print(f"\nprompts mirrored verbatim from slides/webinar.qmd ({len(p)} blocks)")


if __name__ == "__main__":
    main()
