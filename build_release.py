"""
build_release.py — assemble the public download bundle and the Pages site.

Produces docs/, which GitHub Pages serves:

    docs/index.html                     landing page with the download button
    docs/sbaic-forecasting-webinar.zip  everything the audience was promised
    docs/.nojekyll                      stop Pages ignoring files it shouldn't

Run from the project root, AFTER rendering the slides and both handouts:

    cd slides   && quarto render webinar.qmd
    python3 handout/build_handouts.py
    cd handout  && quarto render handout.qmd && quarto render claude-code.qmd
    python3 build_release.py

The zip is rebuilt from scratch every run. Nothing is copied that was not just
verified to exist, so a stale or missing render fails the build rather than
shipping a bundle with a hole in it.
"""

import os
import re
import shutil
import sys
import zipfile
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.abspath(__file__))
DOCS = os.path.join(ROOT, "docs")
ZIP_NAME = "sbaic-forecasting-webinar.zip"
PAGES_URL = "https://ljkelly3141.github.io/sbaic-forecasting"

# (source path, name inside the zip)
BUNDLE = [
    ("slides/webinar.html",
     "slides/No-AI-Cant-Predict-Your-Sales-slides.html"),
    ("handout/handout.pdf",
     "handouts/The-Written-Procedure.pdf"),
    ("handout/claude-code.pdf",
     "handouts/Repeat-This-Analysis-With-Claude-Code.pdf"),
    ("demo/General_Ledger_Driftless_Pantry_Aug2021_Jul2026.CSV",
     "data/General_Ledger_Driftless_Pantry_Aug2021_Jul2026.csv"),
]

README = """No, AI Can't Predict Your Sales
Sales forecasting and inventory planning for small business owners

Small Business AI Center
Capital Readiness Program & SSBCI · Office of Business & Entrepreneurship
Delivered 21 August 2026 by Dr. Logan Kelly and Taylor Mueller


WHAT IS IN HERE
---------------

slides/
    The full slide deck as a single web page. Double-click it. It works
    offline and needs nothing installed. Arrow keys move between slides,
    and the charts respond to hovering.

handouts/
    The-Written-Procedure.pdf
        The whole method, written out, with every prompt ready to paste.
        Start here.

    Repeat-This-Analysis-With-Claude-Code.pdf
        The same analysis done on your own machine with Claude Code, so
        you finish with a script you can rerun rather than an answer you
        have to trust.

data/
    The complete five-year general ledger for Driftless Pantry, LLC, the
    sample business from the session. Five products, 60 months, exported
    the messy way on purpose. Practise on this before you use your own.


A NOTE ON THE SAMPLE DATA
-------------------------

Driftless Pantry is not a real company. The ledger is synthetic, generated
so that the answers are known and the forecasts can be scored honestly.
It is deliberately untidy: the header is not the first row, twenty account
sections are stacked in one column, wholesale is booked in cases while
retail is booked in jars, and Accounts Receivable mirrors every wholesale
sale. Those are the traps the session is about. Do not clean it first.


WHERE TO START
--------------

1. Open The-Written-Procedure.pdf.
2. Export twelve months of your own sales. Do not tidy the export.
3. Work through Step 1. Ask for sales by month, and say what a unit is.
4. Forecast a month you already know the answer to, and score it.

The first run is the worst one you will ever do. Run it again next month.


CONTACT
-------

Dr. Logan Kelly
Codirector, Small Business AI Center
Professor of Economics, UW-River Falls
logan.kelly@business.wisconsin.edu · logan.kelly@uwrf.edu · 715-425-3335

Taylor Mueller
Student AI Consultant, Small Business AI Center

Downloads: %(url)s
Built %(built)s
"""

INDEX = """<title>No, AI Can't Predict Your Sales</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="description" content="Slides, written procedure, Claude Code walkthrough and sample data from the Small Business AI Center forecasting session.">
<style>
  :root {
    --red: #BE0F34; --ink: #1a1a1a; --muted: #5c5c5c;
    --bg: #ffffff; --card: #f6f6f6; --line: #e2e2e2;
  }
  @media (prefers-color-scheme: dark) {
    :root:not([data-theme="light"]) {
      --red: #FF5570; --ink: #f2f2f2; --muted: #a8a8a8;
      --bg: #141414; --card: #1e1e1e; --line: #333;
    }
  }
  :root[data-theme="dark"] {
    --red: #FF5570; --ink: #f2f2f2; --muted: #a8a8a8;
    --bg: #141414; --card: #1e1e1e; --line: #333;
  }
  * { box-sizing: border-box; }
  body {
    margin: 0; background: var(--bg); color: var(--ink);
    font: 16px/1.6 -apple-system, BlinkMacSystemFont, "Segoe UI", Arial, sans-serif;
    padding: 3rem 1.25rem 4rem;
  }
  .wrap { max-width: 46rem; margin: 0 auto; }
  .kicker {
    font-size: .78rem; letter-spacing: .12em; text-transform: uppercase;
    color: var(--muted); margin-bottom: .6rem;
  }
  h1 {
    font-size: clamp(1.9rem, 5.5vw, 3rem); line-height: 1.1;
    margin: 0 0 .4rem; color: var(--red);
  }
  .sub { font-size: 1.12rem; color: var(--muted); margin: 0 0 2rem; }
  .cta {
    display: block; text-align: center; text-decoration: none;
    background: var(--red); color: #fff; padding: 1.1rem 1.5rem;
    font-size: 1.15rem; font-weight: 700; border-radius: 6px;
    margin: 0 0 .6rem;
  }
  .cta:hover { filter: brightness(1.08); }
  .cta .size { display: block; font-size: .8rem; font-weight: 400; opacity: .85; margin-top: .2rem; }
  .direct { font-size: .9rem; color: var(--muted); text-align: center; margin: 0 0 2.5rem; }
  .direct a { color: var(--red); }
  h2 { font-size: 1.05rem; margin: 2rem 0 .8rem; }
  ul { list-style: none; padding: 0; margin: 0; }
  li {
    background: var(--card); border: 1px solid var(--line);
    border-radius: 6px; padding: .9rem 1.1rem; margin-bottom: .6rem;
  }
  li b { display: block; }
  li span { color: var(--muted); font-size: .93rem; }
  footer {
    margin-top: 3rem; padding-top: 1.2rem; border-top: 1px solid var(--line);
    font-size: .88rem; color: var(--muted);
  }
  footer a { color: var(--red); }
</style>

<div class="wrap">
  <p class="kicker">Small Business AI Center</p>
  <h1>No, AI Can&rsquo;t Predict Your Sales</h1>
  <p class="sub">But it can help you build a forecast you can defend. Everything
  from the 21 August 2026 session, in one download.</p>

  <a class="cta" href="%(zip)s">
    Download everything
    <span class="size">ZIP &middot; %(size)s &middot; slides, both handouts, sample data</span>
  </a>
  <p class="direct">Or grab just the
    <a href="%(zip)s">bundle</a> and open <code>slides/</code> in any browser.</p>

  <h2>What&rsquo;s inside</h2>
  <ul>
    <li><b>The slide deck</b><span>A single web page. Works offline, charts
      respond to hover, nothing to install.</span></li>
    <li><b>The Written Procedure</b><span>The whole method with every prompt
      ready to paste. Start here.</span></li>
    <li><b>Repeat This Analysis With Claude Code</b><span>The same analysis on
      your own machine, so you end up with a script instead of an answer.</span></li>
    <li><b>The sample ledger</b><span>Five years, five products, sixty months,
      exported the messy way on purpose.</span></li>
  </ul>

  <h2>Where to start</h2>
  <ul>
    <li><b>1. Export twelve months of your own sales</b><span>Whatever your
      system gives you. Do not tidy it first.</span></li>
    <li><b>2. Ask for it by month, and say what a unit is</b><span>That one
      sentence catches most of what goes wrong.</span></li>
    <li><b>3. Forecast a month you already know</b><span>Then score it. Ten
      minutes tells you whether to trust it.</span></li>
  </ul>

  <footer>
    <p><b>Dr. Logan Kelly</b> &middot; Codirector, Small Business AI Center
    &middot; Professor of Economics, UW&ndash;River Falls<br>
    <a href="mailto:logan.kelly@business.wisconsin.edu">logan.kelly@business.wisconsin.edu</a>
    &middot;
    <a href="mailto:logan.kelly@uwrf.edu">logan.kelly@uwrf.edu</a></p>
    <p><b>Taylor Mueller</b> &middot; Student AI Consultant, Small Business AI Center</p>
    <p>Driftless Pantry, LLC is a synthetic business. The ledger is generated
    data, built so the answers are known and the forecasts can be scored.</p>
  </footer>
</div>
"""


# The rendered deck carries every speaker note inside it, and any viewer can
# read them with the S key or by opening the source. Those notes are stage
# direction, not audience material: what not to say, which line is reserved,
# what to cut when running long, how to recover when a live run fails.
#
# The public copy therefore ships with them stripped. Set KEEP_SPEAKER_NOTES to
# True to publish the deck exactly as presented instead. Publishing less is
# reversible; un-publishing is not, which is why this defaults to False.
KEEP_SPEAKER_NOTES = False

NOTES_RE = re.compile(r'<aside class="notes">.*?</aside>', re.S)


def strip_notes(html_path):
    """Return deck HTML with the speaker-note asides removed, plus a count."""
    html = open(html_path, encoding="utf-8").read()
    if KEEP_SPEAKER_NOTES:
        return html, 0
    stripped, n = NOTES_RE.subn("", html)
    if n == 0:
        print("  ! no speaker notes matched — check the aside markup "
              "before assuming the public deck is clean")
    return stripped, n


def human(n):
    return f"{n/1e6:.1f} MB" if n >= 1e6 else f"{n/1e3:.0f} KB"


def main():
    missing = [src for src, _ in BUNDLE
               if not os.path.exists(os.path.join(ROOT, src))]
    if missing:
        sys.exit("missing, render first:\n  " + "\n  ".join(missing))

    shutil.rmtree(DOCS, ignore_errors=True)
    os.makedirs(DOCS)
    open(os.path.join(DOCS, ".nojekyll"), "w").close()

    built = datetime.now(timezone.utc).strftime("%d %B %Y")
    zip_path = os.path.join(DOCS, ZIP_NAME)
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for src, arc in BUNDLE:
            full = os.path.join(ROOT, src)
            if src.endswith("webinar.html"):
                html, removed = strip_notes(full)
                z.writestr(arc, html)
                note = f"({removed} speaker notes removed)" if removed else ""
                print(f"  + {arc:<58}{human(len(html.encode())):>9}  {note}")
                continue
            z.write(full, arc)
            print(f"  + {arc:<58}{human(os.path.getsize(full)):>9}")
        z.writestr("README.txt", README % dict(url=PAGES_URL, built=built))
        print(f"  + {'README.txt':<58}")

    size = os.path.getsize(zip_path)
    with open(os.path.join(DOCS, "index.html"), "w") as fh:
        fh.write(INDEX % dict(zip=ZIP_NAME, size=human(size)))

    print(f"\n  docs/{ZIP_NAME}  {human(size)}")
    print(f"  docs/index.html")
    print(f"\n  will serve at {PAGES_URL}")


if __name__ == "__main__":
    main()
