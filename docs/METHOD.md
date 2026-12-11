# Method and decision boundaries

## Observations and fitting

Each series runs from its first dated input through the day before the planning date. Absent calendar rows, unknown availability and stockout days remain distinct from observed in-stock zero sales. At least 70 days are needed, including 42 initial training days and 28 validation days. At least 80% of all days, and 80% of the latest 28, must be known in-stock observations.

For fitting only, a masked day uses the mean of up to eight **earlier actually observed** days with the same weekday; otherwise it uses earlier observed days within 28 calendar days, or zero when none exists. Filled values never become observed donors for later filling. No later observation participates in an earlier fill. These assumptions do not recover latent lost demand.

## Three explicit baselines

1. Trailing mean: the mean of the latest 28 filled calendar days, constant over the horizon.
2. Weekday mean: the mean of up to eight matching weekday values in the fitted series.
3. Croston-SBA: α=0.1 smoothing of positive sizes and intervals, initial interval equal to the first positive index + 1, rate `0.95 × smoothed_size / smoothed_interval`. An all-zero series forecasts zero. It does not model obsolescence.

Four non-overlapping seven-day validation folds use expanding earlier training history. The last 28 calendar days supply the folds. Only known in-stock outcomes enter pooled MAE, signed bias and WAPE. WAPE is null when their total is zero. Lowest pooled MAE wins, with stable ties preferring trailing mean, then weekday mean, then SBA. This is **model selection**; the same scores must not be presented as an independent winner evaluation. There is no annual seasonality or feature tuning.

## Conditional paths and stock flow

Refit the chosen model on all available history. For lead time plus the review interval, generate 256 non-negative daily paths by adding independently sampled selected-fold residuals (`actual − predicted`) to the daily point forecast. The RNG seed derives from source fingerprint, SKU and horizon. This assumes exchangeable daily errors, ignores residual autocorrelation and uncertain lead times, and does not establish interval calibration. P10/P50/P90 remain model-conditional sensitivity summaries.

Daily stock starts at on-hand quantity. Existing inbound arrives at the beginning of its stated day. A new order arrives at the beginning of planning-date + lead-days. Stock serves that day's demand; excess demand is lost, not backordered. Expected pre-arrival losses are reported separately and cannot be fixed by the new order.

## Candidate menu and optimization

The planning-percentile quantile of zero-new-order **post-arrival lost units** bounds the buy menu, rounded up to a pack multiple and at least the SKU MOQ. The menu contains zero plus every positive pack multiple from MOQ to that bound. If the bound exceeds 128 packs, automatic buying for the SKU is blocked. A zero target has only a zero candidate.

For each candidate, simulate the same demand paths. Its benefit is the reduction in expected lost units × supplied unit margin in cents. One binary variable selects exactly one candidate for each eligible SKU. A binary supplier variable is one iff a positive quantity is selected. Constraints enforce supplier merchandise minimums and a global budget including one freight charge per active supplier. SKU pack/MOQ constraints are encoded in the candidate menu.

HiGHS maximizes weighted avoided shortage minus `0.000001 × total_spend_cents` as a small spend preference. This is a proxy objective, not profit or realized savings. A proven optimum applies only to this finite model and its assumptions. A solver timeout or non-optimal status returns a clear error and saves no draft. Chosen quantities are independently checked for candidate membership, supplier minimums and integer-cent budget feasibility before persistence.

Buyer overrides choose from the same menu and meet the same constraints. The original solver baseline is retained, but the overridden quantities are not claimed optimal. No supplier dispatch occurs.

## Evidence and concurrency

The SHA-256 source fingerprint covers sorted, normalized catalog, supplier and observation content and the planning date. It is a logical content hash, not a hash of CSV formatting or the dataset's friendly name. Byte-different files with identical logical records deduplicate. Transactions preserve earlier source snapshots and plans.

Every change checks the expected plan revision and current source fingerprint inside a SQLite immediate transaction. Concurrent approvals cannot both commit. An approved snapshot cannot be edited through the API. Events include previous hashes, action, revision, UTC time, attributed name, note and quantity changes. Hash checking detects inconsistent local exports; an owner who can rewrite the database and hashes remains outside that integrity boundary. Recorded buyer names are not authenticated identities.

## Primary references

- Hyndman & Athanasopoulos, [Forecasting: Principles and Practice](https://otexts.com/fpp3/toolbox.html): baseline comparison, accuracy and rolling-origin evaluation.
- [Practical forecasting issues](https://otexts.com/fpp3/practical.html): missing observations and intermittent-demand limitations.
- Syntetos & Boylan (2005), [On the stock control performance of intermittent demand estimators](https://www.sciencedirect.com/science/article/pii/S0925527305001507): approximate SBA correction.
- [SciPy `milp` reference](https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.milp.html): actual integer variables, bounds, constraints and solver status.

The methods above are a bounded implementation, not a reproduction or validation of every method in those sources.
