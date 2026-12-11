# Next Lot

**A purchasing desk for a considered next order.**

Import daily sales and availability, compare explicit demand baselines, then build a purchase proposal that respects your actual cash budget, case packs, supplier minimums and freight. Inspect each decision before changing or approving it.

[Explore the verified sample](https://semmalexx.github.io/next-lot/) · [Method](docs/METHOD.md) · [Input contract](docs/INPUTS.md) · [Scope](docs/PRODUCT_SCOPE.md)

![Actual local purchasing desk with reviewed quantities](docs/images/buying-desk.png)

This is an original, self-initiated project developed with AI assistance. The products, suppliers, people and public data are synthetic. It is a working **local application** for one buyer, one stocking location and USD purchasing. The public walkthrough is a read-only copy of an actual approved sample; it does not run Python or send orders.

## What you can do

- Import three real CSV files through file inputs or pasted text. Related references, dates, quantities, duplicate rows and availability states are validated atomically.
- Inspect missing observations and stockout days separately from known zero sales. Poor coverage and insufficient history block automatic buying for that product.
- Compare trailing mean, weekday mean and Croston-SBA using four rolling seven-day origins. Predictions see only earlier data; scoring excludes unknown availability.
- Generate 256 reproducible conditional demand paths and simulate stock receipts on their actual dates. A purchase cannot repair a shortage that happened before it arrived.
- Run a real HiGHS mixed-integer optimization through SciPy, choosing pack quantities under a shared budget, per-product MOQs, supplier merchandise minimums and fixed freight charges.
- Record constrained quantity overrides with reasons. Version conflicts and replaced source inputs block further approval. Approved proposals become immutable through the application.
- Download an approved purchasing CSV and hash-linked decision evidence. Source fingerprints, notes and saved proposals survive process restart. Nothing is sent to suppliers.

## Run locally

Requirements: Python 3.13+, Node.js 26+, npm 11+. Initial setup downloads the locked open-source dependencies; normal use needs no external accounts, AI model, paid API, Docker or hosting.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install --require-hashes -r requirements.lock
cd frontend
npm ci --ignore-scripts
npm run build
cd ..
.venv/bin/python -m nextlot
```

Open **http://127.0.0.1:8855**, then choose **Load example workspace** and **Build purchase proposal**. Alternatively, `./scripts/run.sh` performs these same setup steps and launches the desk on macOS/Linux. To use another port or a separate workspace:

```bash
.venv/bin/python -m nextlot --port 8860 --data .nextlot/another-workspace.sqlite
```

The server binds to loopback only. It has a same-origin CSRF session, **not a multi-user identity system**. Local source files and SQLite data stay outside version control. Do not expose this single-user server directly to the internet.

## The controlled example

The original inputs contain **8 products, 3 suppliers and 855 daily rows**, with a planning date of 11 December 2026. Two products are held for insufficient availability/history. Under a $2,400 budget, the solver proposal spends **$2,394 including $68 freight**. The actual buyer review holds one filter case, leaving an approved proposal of **$2,366** at revision 3.

These are computed results on this fixture, not customer savings or evidence of future demand accuracy. The screenshot and online walkthrough show the recorded review, not a generated mockup. Every displayed forecast and comparison comes from the source data.

![Actual forecast comparison and date-aware shortage explanation](docs/images/decision-evidence.png)

## Verification

The verified implementation passes **49 domain/workflow cases and 14 actual Chromium scenarios** in [the complete source run](https://github.com/SemmAlexx/next-lot/actions/runs/48846888157). The [release evidence](docs/RELEASE_VERIFICATION.json) records scope, and [native checks](docs/NATIVE_VERIFICATION.json) record the actual approved sample, restart and responsive results.

The local domain and workflow suite currently passes **49 cases**, including 15 exhaustive small-instance solver comparisons, causal leakage checks, receipt timing, stale-input rejection, concurrent approval, atomic import, spreadsheet-formula neutralization and persisted evidence. Actual native-browser review and a real process restart were also checked. The repository's **Source checks** workflow runs the complete browser suite, including three actual file uploads and real downloads.

```bash
.venv/bin/python -m pip install --require-hashes -r requirements-dev.lock
.venv/bin/python -m pytest -q
cd frontend
npm run check
npm run build
npx playwright install --with-deps chromium
npm run test:e2e
```

Run browser checks against a fresh test workspace with port 8855 free. CI uses Ubuntu 22.04 with Chromium's sandbox enabled. Browser verification is recorded separately from the numerical tests; passing one does not imply the other passed.

## What this deliberately does not claim

Residual resampling supplies model-conditional sensitivity paths, not calibrated service-level guarantees. Model-selection fold scores are not an independent estimate of the winning model's future accuracy. Causal filling of masked days is a fitting assumption, not lost-sales reconstruction. Margin is a supplied shortage weight, not realized profit.

There is no annual-seasonality model, variable lead-time distribution, promotion model, multi-location transfer optimization, bundles, expiry, FBA economics, container planning, production ERP/Shopify connection or supplier messaging. Limits are 24 SKUs, 366 historical days and 128 positive pack candidates per eligible SKU. A larger candidate range is held explicitly rather than silently truncated.

**Stack:** React · TypeScript · Python · FastAPI · NumPy · SciPy/HiGHS · SQLite · Playwright.

Original source and fixtures: MIT. Third-party packages retain their own licenses, including NumPy/SciPy wheel runtime notices; see [dependency review](docs/DEPENDENCIES.md) and [complete notices](THIRD_PARTY_NOTICES.txt).
