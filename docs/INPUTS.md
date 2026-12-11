# CSV input contract

Use UTF-8 (optional BOM), comma separators and exactly the listed header order. Files may be uploaded or pasted. An invalid related file rejects the complete import; no partial dataset becomes current. Total request ≤4 MB, each CSV ≤3 MB, at most 24 SKUs/suppliers and 8,784 daily rows.

## catalog.csv

`sku,name,supplier_id,on_hand,on_order,arrival_date,lead_days,pack_size,min_order,unit_cost_cents,unit_margin_cents`

- IDs: 1–40 alphanumeric characters with internal `.`, `_`, `-`; unique SKUs and known supplier references.
- Names: 1–100 printable characters. Names are ordinary text, not formulas; spreadsheet exports prefix risky text with an apostrophe.
- On-hand, on-order and minimum quantity: integers 0–1,000,000. Pack size: integer 1–10,000.
- Lead time: integer 1–42 calendar days. New receipt is at the beginning of planning date + lead time.
- Pending inbound uses one nonzero quantity and a YYYY-MM-DD arrival on/after the planning date, within one year. With zero on-order, arrival_date must be empty. Inbound outside the modeled protection window is not available for earlier demand.
- Costs/margins: integer USD cents 1–1,000,000. Margin is a supplied shortage-priority weight, not an asserted financial result.

## suppliers.csv

`supplier_id,name,min_order_cents,freight_cents`

One unique ID per supplier. Merchandise minimum: integer cents 0–100,000,000. Fixed freight: integer cents 0–1,000,000, paid once iff any positive quantity is chosen from that supplier. Freight does not count toward its merchandise minimum.

## sales.csv

`date,sku,units,availability`

One row per date/SKU, no duplicates, known SKU. Date must precede the planning date and be within its previous 366 days. Units: integer 0–10,000. Availability is `in_stock`, `stockout` or `unknown` (an empty value means unknown). At least one dated row is required per catalog SKU. An absent calendar row becomes missing, never an observed zero. Stockout rows may contain some recorded sales; this does not establish full-day uncensored demand.

## Planning controls

Budget: integer cents 0–10,000,000. Review interval: 7–28 days. Planning percentile: 50–99 via the API (the UI offers P80/P90/P95). The horizon is lead time + review interval. Only one stocking location and USD are modeled. New friendly names do not change an otherwise identical logical source fingerprint.

See [the committed original files](../fixtures/) and their [deterministic generator](../scripts/generate_fixtures.py).
