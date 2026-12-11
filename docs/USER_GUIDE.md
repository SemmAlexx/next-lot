# Using the purchasing desk

## First proposal

1. Follow the repository's local setup and open http://127.0.0.1:8855.
2. Choose **Load example workspace**. The example is original synthetic data, with a fixed planning date and no external supplier accounts.
3. Set a cash cap, review interval and planning percentile. The cap includes supplier freight; the percentile is a conditional planning assumption, not a service guarantee.
4. Choose **Build purchase proposal**. The desk saves a new draft; it never sends anything to a supplier.
5. Select a product to inspect sales, availability gaps, the selected baseline and unfilled demand before/after the expected new receipt. A data hold requires better input history, not a forced quantity.
6. Use **Review quantities** to change the proposed buy. Quantities must use the displayed pack multiples, meet SKU/supplier minimums and stay within the candidate range and all-in budget. Enter a meaningful reason and a name for attribution. This name is not an authenticated identity.
7. Choose **Approve proposal**, record what was checked and confirm. The local proposal becomes immutable. A later plan starts a new draft.
8. Download **Purchase proposal CSV**. Merchandise is listed per product; supplier freight is charged on its first exported line only. Status explicitly says approved proposal, not sent.

## Your own source inputs

Open **Source room**. Choose the three CSV files or paste their contents, set a dataset name and planning date, then choose **Validate & import source**. Exact headers and ranges are in [INPUTS.md](INPUTS.md). An invalid file prevents the entire import. No imported row is silently dropped.

The source fingerprint identifies normalized logical content, not CSV whitespace or the friendly dataset name. Importing identical logical inputs retains the existing dataset; prior snapshots are reused. Changing actual inputs preserves old proposals but blocks further editing or approval of them. Build a new proposal for the current source.

## History and persistence

Open **Plan journal** to choose a saved proposal, inspect its attributed review notes and download decision evidence. Reloading or restarting the application does not clear the SQLite workspace. If another view changes a draft, an old revision cannot overwrite it; reload and review the current version.

The default private workspace is `.nextlot/workspace.sqlite`. Keep backups of this directory. To copy the database manually, stop the local server first so no write is in progress; do not publish the workspace or assume the exported purchasing CSV is a complete database backup. A fresh `--data` path starts a separate workspace without deleting the previous one.

## Public walkthrough

The GitHub Pages walkthrough starts from the actual approved fixture snapshot. Product selection, filters, forecasts, source inspection, notes and export files are available. Planning/import/review controls are disabled because no Python backend or database is hosted there. Follow **Run the full application** for those operations.

## Scope of a result

The system models one stocking location, USD, fixed lead times, one pending inbound receipt per SKU and daily lost sales. It does not recover latent demand, calibrate service levels, claim realized financial savings, create supplier orders or connect to an ERP. See [METHOD.md](METHOD.md) before using its assumptions with operational data.
