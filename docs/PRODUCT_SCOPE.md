# Next Lot 1.0 — purchasing desk

A self-initiated, AI-assisted reference implementation for one buyer, one stocking location and USD purchasing. It creates reviewed purchase **proposals**, not live purchase orders. Public inputs, products and suppliers are synthetic and original.

The complete local workflow is: import three related CSV files → inspect availability quality → compare three simple demand models using four rolling seven-day origins → generate reproducible model-conditional demand scenarios → choose case-pack quantities with a real mixed-integer solver → review quantity changes with reasons → approve a versioned snapshot → export a supplier-level purchasing proposal and evidence.

The solver must honor a single cash budget including fixed supplier freight, minimum supplier merchandise values, SKU minimum order quantities and pack multiples. Missing availability and stockout sales cannot be silently treated as observed zero demand. Insufficient history blocks automatic buying for that SKU. Existing inbound stock arrives on its stated date. New orders cannot repair shortages that occur before their lead time.

Saved datasets and plans survive restart. An imported dataset has a canonical SHA-256 fingerprint. Stale plan versions and approval against replaced source inputs fail explicitly. Approved plans are immutable; later planning starts a separate draft. CSV exports neutralize spreadsheet formulas in text fields. The app is a loopback-only, single-user workspace with a same-origin CSRF session; it does not claim multi-user authorization.

## Deliberate boundaries

- Three baselines: trailing mean, weekday mean, Croston-SBA (fixed alpha 0.1). Model selection uses observed held-out days; it is not an independent final evaluation of the selected winner.
- Masked historical days are filled causally for model fitting only, using earlier observed weekday means or earlier observed trailing means. This is an assumption, **not recovered lost sales**.
- Seeded empirical residual scenarios are conditional sensitivity estimates. They do not establish calibrated service levels, future forecast accuracy, revenue savings or causal uplift.
- Known fixed lead times, one pending inbound shipment per SKU, no bundles, transfers, promotions, perishability, annual seasonality, FBA fees, container loading or ERP/Shopify connectors.
- At most 24 SKUs, 366 calendar days and 128 candidate nonzero pack quantities per eligible SKU. A range that exceeds the bound blocks that SKU; it is never silently truncated.
- No customer accounts, external communications, live supplier orders, real payments, paid services or production deployment.

## Release gates

Meaningful parser, numerical, exhaustive solver-oracle, temporal leakage, inventory timing, stale-source, concurrent-edit, persistence and browser workflow checks; actual responsive product captures; clean source/history secret scan; exact dependency license inventory; bounded source archive without databases, environments, builds or large data; passing CI and verified public release bytes.
