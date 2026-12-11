export type History = {
  date: string;
  units: number | null;
  availability: string;
};
export type Quality = {
  days: number;
  counts: Record<string, number>;
  eligible: boolean;
  reasons: string[];
  observed_fraction: number;
};
export type Supplier = {
  supplier_id: string;
  name: string;
  min_order_cents: number;
  freight_cents: number;
  merchandise_cents?: number;
  total_cents?: number;
};
export type Product = {
  sku: string;
  name: string;
  supplier_id: string;
  on_hand: number;
  on_order: number;
  arrival_date: string | null;
  lead_days: number;
  pack_size: number;
  min_order: number;
  unit_cost_cents: number;
  unit_margin_cents: number;
  quality: Quality;
  history: History[];
};
export type Flow = {
  quantity: number;
  merchandise_cents: number;
  expected_lost_units: number;
  pre_arrival_lost_units: number;
  end_stock_p10: number;
  end_stock_p50: number;
  end_stock_p90: number;
};
export type Line = Product & {
  eligible: boolean;
  reasons: string[];
  supplier_name: string;
  quantity: number;
  options: Flow[];
  chosen?: Flow;
  selected_model?: string;
  selected_label?: string;
  mae?: number;
  wape?: number | null;
  validation_days?: number;
  horizon?: number;
  daily_mean?: number;
  demand_p10?: number;
  demand_p50?: number;
  demand_p90?: number;
  target_quantity?: number;
  arrival_new: string;
  without_order?: Flow;
  forecast?: { date: string; mean: number; p10: number; p90: number }[];
  validation?: {
    model: string;
    label: string;
    observations: number;
    mae: number;
    wape: number | null;
    bias: number;
  }[];
};
export type Summary = {
  total_cents: number;
  merchandise_cents: number;
  freight_cents: number;
  remaining_cents: number;
  units: number;
  ordered_skus: number;
  blocked_skus: number;
  avoided_weighted_cents: number;
  expected_lost_units: number;
  pre_arrival_lost_units: number;
  suppliers: Supplier[];
};
export type Plan = {
  id: string;
  created_at: string;
  state: string;
  revision: number;
  dataset_name: string;
  dataset_fingerprint: string;
  as_of: string;
  parameters: { budget_cents: number; review_days: number; percentile: number };
  summary: Summary;
  lines: Line[];
  suppliers: Supplier[];
  source_is_current: boolean;
  solver: {
    status: string;
    engine: string;
    candidate_count: number;
    gap: number;
  };
  reviewed_override?: boolean;
  approval_note?: string;
  recorded_by?: string;
  events: {
    action: string;
    note: string;
    at: string;
    recorded_by: string;
    revision: number;
    hash: string;
  }[];
};
export type Dataset = {
  name: string;
  fingerprint: string;
  as_of: string;
  sales_rows: number;
  imported_at: string;
  catalog: Product[];
  suppliers: Supplier[];
};
export type Workspace = { dataset: Dataset | null; plans: Plan[] };
export type Source = {
  name: string;
  as_of: string;
  catalog_csv: string;
  suppliers_csv: string;
  sales_csv: string;
};
