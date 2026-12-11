import React, { useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  ArrowDown,
  ArrowRight,
  ArrowUpRight,
  ArrowClockwise,
  Check,
  CheckCircle,
  Clock,
  DownloadSimple,
  FileArrowUp,
  Leaf,
  Package,
  Scales,
  ShieldCheck,
  WarningCircle,
  X,
} from "@phosphor-icons/react";
import type {
  Dataset,
  History,
  Line,
  Plan,
  Product,
  Source,
  Workspace,
} from "./types";
import "./style.css";

const showcase = import.meta.env.VITE_PUBLIC_SHOWCASE === "true";
const money = (c: number) =>
  new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    maximumFractionDigits: 2,
  }).format(c / 100);
const number = (n: number | undefined, d = 1) =>
  n === undefined
    ? "—"
    : n.toLocaleString("en-US", { maximumFractionDigits: d });
const shortDate = (s: string) =>
  new Date(s.slice(0, 10) + "T12:00:00Z").toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    timeZone: "UTC",
  });
const timestamp = (s: string) =>
  new Date(s).toLocaleString("en-US", {
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
    timeZone: "UTC",
  }) + " UTC";
let csrf = "";
let snapshotPromise: Promise<{
  workspace: Workspace;
  plan: Plan;
  sample: Source;
}> | null = null;
async function api(path: string, method = "GET", body?: unknown): Promise<any> {
  if (showcase) {
    const s = await (snapshotPromise ??= fetch("./snapshot.json").then((r) =>
      r.json(),
    ));
    if (method !== "GET")
      throw new Error(
        "This is the verified sample walkthrough. Run Next Lot locally to create your own proposals.",
      );
    if (path === "/api/session") return { csrf: "" };
    if (path === "/api/workspace") return s.workspace;
    if (path === "/api/sample") return s.sample;
    if (path.startsWith("/api/plans/")) return s.plan;
    throw new Error("This operation requires the local application.");
  }
  const response = await fetch(path, {
    method,
    headers: {
      "Content-Type": "application/json",
      ...(method !== "GET" ? { "X-Nextlot-CSRF": csrf } : {}),
    },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const data = await response.json();
  if (!response.ok)
    throw new Error(
      typeof data.detail === "string"
        ? data.detail
        : "Check the input formats and allowed values, then try again.",
    );
  return data;
}
function Mark() {
  return (
    <span className="brand-mark" aria-hidden="true">
      <span />
      <span />
      <span />
    </span>
  );
}
function Spark({ history }: { history: History[] }) {
  const rows = history.slice(-28),
    max = Math.max(1, ...rows.map((r) => r.units ?? 0));
  return (
    <svg className="spark" viewBox="0 0 100 30" aria-hidden="true">
      {rows.map((r, i) => (
        <rect
          key={r.date}
          x={i * 3.55}
          y={28 - ((r.units ?? 0) / max) * 23}
          width="2.2"
          height={Math.max(2, ((r.units ?? 0) / max) * 23)}
          rx="1"
          fill={r.availability === "in_stock" ? "currentColor" : "#bb673e"}
        />
      ))}
    </svg>
  );
}
function DemandChart({
  product,
  line,
  asOf,
}: {
  product: Product;
  line?: Line;
  asOf: string;
}) {
  const history = product.history.slice(-56),
    future = line?.forecast ?? [],
    all = [...history.map((r) => r.units ?? 0), ...future.map((r) => r.p90)],
    max = Math.max(1, ...all) * 1.18;
  const w = 760,
    h = 210,
    left = 30,
    top = 17,
    bottom = 175,
    step = (w - left - 15) / (history.length + Math.max(14, future.length)),
    y = (v: number) => bottom - (v / max) * (bottom - top),
    x = (i: number) => left + step * i;
  const means = future
    .map((r, i) => `${x(history.length + i)},${y(r.mean)}`)
    .join(" ");
  const band = [
    ...future.map((r, i) => `${x(history.length + i)},${y(r.p90)}`),
    ...future.map((r, i) => `${x(history.length + i)},${y(r.p10)}`).reverse(),
  ].join(" ");
  return (
    <figure className="demand-figure">
      <div className="chart-legend">
        <span>
          <i className="legend-bar" />
          Observed sales
        </span>
        <span>
          <i className="legend-mask" />
          Unavailable / missing
        </span>
        {future.length > 0 && (
          <span>
            <i className="legend-band" />
            Scenario P10–P90 · conditional
          </span>
        )}
      </div>
      <svg
        viewBox={`0 0 ${w} ${h}`}
        role="img"
        aria-label={`Daily demand for ${product.name}: observed history${future.length ? ", mean forecast and conditional scenario band" : ""}`}
      >
        {[0, 0.5, 1].map((f) => (
          <g key={f}>
            <line
              x1={left}
              x2={745}
              y1={y(max * f)}
              y2={y(max * f)}
              stroke="#dce2d8"
              strokeDasharray="3 5"
            />
            <text
              x={22}
              y={y(max * f) + 4}
              textAnchor="end"
              className="chart-text"
            >
              {Math.round(max * f)}
            </text>
          </g>
        ))}
        <rect
          x={x(history.length) - step / 2}
          y={top}
          width={745 - x(history.length) + step / 2}
          height={bottom - top}
          fill="#edf0df"
        />
        {history.map((r, i) =>
          r.availability === "in_stock" ? (
            <rect
              key={r.date}
              x={x(i)}
              y={y(r.units ?? 0)}
              width={Math.max(2, step * 0.57)}
              height={Math.max(1, bottom - y(r.units ?? 0))}
              rx="1"
              fill="#8d9e8e"
            />
          ) : (
            <g key={r.date}>
              <rect
                x={x(i)}
                y={top}
                width={Math.max(2, step * 0.57)}
                height={bottom - top}
                fill="#f3e4d6"
              />
              <circle
                cx={x(i) + step * 0.3}
                cy={bottom - 4}
                r="2"
                fill="#b85f3e"
              />
            </g>
          ),
        )}
        {future.length > 0 && (
          <>
            <polygon points={band} fill="#c4d09e" fillOpacity=".65" />
            <polyline
              points={means}
              fill="none"
              stroke="#2d503f"
              strokeWidth="2.4"
            />
          </>
        )}
        <line
          x1={x(history.length) - step / 2}
          x2={x(history.length) - step / 2}
          y1={top}
          y2={bottom}
          stroke="#6a7e62"
          strokeDasharray="4 4"
        />
        <text x={left} y={200} className="chart-text">
          {shortDate(history[0].date)}
        </text>
        <text x={x(history.length) + 5} y={200} className="chart-text">
          {shortDate(asOf)} · plan starts
        </text>
        {future.length > 0 && (
          <text x={745} y={200} textAnchor="end" className="chart-text">
            {shortDate(future[future.length - 1].date)}
          </text>
        )}
      </svg>
      <figcaption>
        Units per day. Shaded historical gaps are excluded from validation;
        fitted values for those days are assumptions, not recovered demand.
      </figcaption>
    </figure>
  );
}
function Modal({
  title,
  close,
  children,
}: {
  title: string;
  close: () => void;
  children: React.ReactNode;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    ref.current?.showModal();
    return () => ref.current?.close();
  }, []);
  return (
    <dialog
      ref={ref}
      onCancel={(e) => {
        e.preventDefault();
        close();
      }}
      aria-labelledby="modal-title"
    >
      <div className="modal-heading">
        <h2 id="modal-title">{title}</h2>
        <button
          className="icon-button"
          aria-label="Close dialog"
          onClick={close}
        >
          <X size={20} />
        </button>
      </div>
      {children}
    </dialog>
  );
}
function App() {
  const [workspace, setWorkspace] = useState<Workspace | null>(null),
    [plan, setPlan] = useState<Plan | null>(null),
    [tab, setTab] = useState("desk"),
    [selected, setSelected] = useState(""),
    [search, setSearch] = useState(""),
    [supplier, setSupplier] = useState("all");
  const [error, setError] = useState(""),
    [notice, setNotice] = useState(""),
    [busy, setBusy] = useState(""),
    [fatal, setFatal] = useState(false),
    [budget, setBudget] = useState("2400"),
    [reviewDays, setReviewDays] = useState("14"),
    [percentile, setPercentile] = useState("90");
  const [source, setSource] = useState<Source>({
      name: "",
      as_of: "2026-12-11",
      catalog_csv: "",
      suppliers_csv: "",
      sales_csv: "",
    }),
    [reviewMode, setReviewMode] = useState<"quantities" | "approve" | null>(
      null,
    ),
    [quantities, setQuantities] = useState<Record<string, number>>({}),
    [note, setNote] = useState(""),
    [buyer, setBuyer] = useState("");
  async function load(prefer?: string) {
    const w: Workspace = await api("/api/workspace");
    setWorkspace(w);
    const id = prefer ?? w.plans[0]?.id;
    setPlan(id ? await api("/api/plans/" + id) : null);
    if (w.dataset && !selected) setSelected(w.dataset.catalog[0]?.sku ?? "");
  }
  useEffect(() => {
    (async () => {
      try {
        csrf = (await api("/api/session")).csrf;
        await load();
      } catch (e) {
        setError((e as Error).message);
        setFatal(true);
      }
    })();
  }, []);
  async function action(label: string, fn: () => Promise<void>) {
    setBusy(label);
    setError("");
    setNotice("");
    try {
      await fn();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy("");
    }
  }
  const dataset = workspace?.dataset ?? null;
  const usingCurrent = plan?.source_is_current ?? false;
  const products: Product[] = plan?.lines ?? dataset?.catalog ?? [];
  const visible = products.filter(
    (p) =>
      (supplier === "all" || p.supplier_id === supplier) &&
      `${p.name} ${p.sku}`.toLowerCase().includes(search.toLowerCase()),
  );
  const product = visible.find((p) => p.sku === selected) ?? visible[0];
  const line = plan?.lines.find((p) => p.sku === product?.sku);
  const suppliers = plan?.suppliers ?? dataset?.suppliers ?? [];
  const currentAsOf = plan?.as_of ?? dataset?.as_of ?? "";
  const mutable = !!plan && plan.state === "draft" && usingCurrent && !showcase;
  async function sample(importNow = false) {
    await action(importNow ? "Loading sample" : "Reading sample", async () => {
      const s: Source = await api("/api/sample");
      setSource(s);
      if (importNow) {
        await api("/api/datasets", "POST", s);
        setSelected("");
        await load();
        setNotice(
          "Original synthetic source files imported. Choose a cash budget and build a proposal.",
        );
      } else
        setNotice(
          "Sample files loaded into the form. Review them, then import.",
        );
    });
  }
  async function create() {
    await action("Solving proposal", async () => {
      if (!dataset) return;
      const b = Number(budget);
      if (!/^\d+(?:\.\d{1,2})?$/.test(budget.trim()) || !Number.isFinite(b))
        throw new Error(
          "Enter a non-negative budget with at most two decimal places.",
        );
      const p: Plan = await api("/api/plans", "POST", {
        dataset_fingerprint: dataset.fingerprint,
        budget_cents: Math.round(b * 100),
        review_days: Number(reviewDays),
        percentile: Number(percentile),
      });
      await load(p.id);
      setSelected(p.lines[0]?.sku ?? "");
      setNotice(
        "Proposal calculated and saved. Review the quantities and unresolved shortages before approval.",
      );
      setTab("desk");
    });
  }
  function beginReview(mode: "quantities" | "approve") {
    if (!plan) return;
    setReviewMode(mode);
    setQuantities(
      Object.fromEntries(plan.lines.map((l) => [l.sku, l.quantity])),
    );
    setNote("");
    setBuyer("");
    setError("");
  }
  async function saveReview() {
    await action("Saving review", async () => {
      if (!plan || !reviewMode) return;
      const mode = reviewMode;
      const p: Plan = await api(
        `/api/plans/${plan.id}/${mode === "approve" ? "approve" : "quantities"}`,
        mode === "approve" ? "POST" : "PUT",
        {
          revision: plan.revision,
          note,
          recorded_by: buyer,
          ...(mode === "quantities" ? { quantities } : {}),
        },
      );
      setReviewMode(null);
      await load(p.id);
      setNotice(
        mode === "approve"
          ? "Approved snapshot saved. The purchase proposal can now be exported; nothing has been sent to suppliers."
          : "Quantity changes recorded with your review note.",
      );
    });
  }
  const fileHref = (kind: "csv" | "evidence") =>
    showcase
      ? kind === "csv"
        ? "./purchase-proposal.csv"
        : "./evidence.json"
      : `/api/plans/${plan?.id}/${kind === "csv" ? "purchase-proposal.csv" : "evidence"}`;
  return (
    <>
      <header className="app-header">
        <a
          className="brand"
          href="#"
          onClick={(e) => {
            e.preventDefault();
            setTab("desk");
          }}
          aria-label="Next Lot buying desk"
        >
          <Mark />
          <span>
            next lot<span className="brand-period">.</span>
          </span>
        </a>
        <nav aria-label="Workspace">
          {[
            ["desk", "Buying desk"],
            ["sources", "Source room"],
            ["journal", "Plan journal"],
            ["method", "How it works"],
          ].map(([key, label]) => (
            <button
              key={key}
              className={tab === key ? "active" : ""}
              onClick={() => setTab(key)}
            >
              {label}
              {key === "journal" && (
                <span className="nav-count">
                  {workspace?.plans.length ?? 0}
                </span>
              )}
            </button>
          ))}
        </nav>
        <span className="local-mode">
          <span className="status-dot" />
          {showcase ? "Verified sample" : "Local workspace"}
        </span>
      </header>
      {showcase && (
        <div className="showcase-banner">
          A real approved sample, shown read-only. Explore the inputs, forecasts
          and decision history.{" "}
          <a href="https://github.com/SemmAlexx/next-lot#run-locally">
            Run the full application <ArrowUpRight size={14} />
          </a>
        </div>
      )}
      <main>
        <div className="workspace-line">
          <span>
            <span className="overline">
              {(
                dataset?.name.split("·")[0].trim() ?? "NEXT LOT WORKSPACE"
              ).toUpperCase()}
            </span>
            <span className="divider">/</span>
            {tab === "desk"
              ? "Purchasing"
              : tab === "sources"
                ? "Source inputs"
                : tab === "journal"
                  ? "Decision history"
                  : "Planning method"}
          </span>
          <span className="quiet">One stocking location · USD</span>
        </div>
        {error && !reviewMode && (
          <div className="alert error" role="alert">
            <WarningCircle size={19} />
            <span>{error}</span>
            <button
              className="icon-button"
              onClick={() => setError("")}
              aria-label="Dismiss error"
            >
              <X size={16} />
            </button>
          </div>
        )}
        {notice && (
          <div className="alert notice" role="status">
            <CheckCircle size={19} />
            <span>{notice}</span>
            <button
              className="icon-button"
              onClick={() => setNotice("")}
              aria-label="Dismiss notice"
            >
              <X size={16} />
            </button>
          </div>
        )}
        {!workspace && !fatal && (
          <div className="empty-state">
            <span className="working-dot" />
            Opening your workspace…
          </div>
        )}
        {fatal && (
          <div className="empty-state">
            <h1>Workspace unavailable</h1>
            <p>{error}</p>
            <button
              className="button primary"
              onClick={() => location.reload()}
            >
              Try again
            </button>
          </div>
        )}
        {workspace && tab === "desk" && (
          <>
            <section className="page-heading">
              <div>
                <p className="eyebrow">THE BUYING DESK</p>
                <h1>
                  {dataset || plan
                    ? "A considered next order."
                    : "Good buying starts with the source."}
                </h1>
                <p>
                  {plan
                    ? `${plan.dataset_name} · ${shortDate(plan.as_of)} planning date`
                    : dataset
                      ? `${dataset.name} · ${shortDate(dataset.as_of)} planning date`
                      : "Bring demand, availability and supplier terms into one purchasing decision."}
                </p>
              </div>
              <button
                className="button ghost"
                onClick={() => setTab("sources")}
              >
                <FileArrowUp size={17} />
                Source files
                <ArrowUpRight size={14} />
              </button>
            </section>
            {!dataset && !plan ? (
              <section className="welcome">
                <div className="welcome-art" aria-hidden="true">
                  <Package size={100} weight="thin" />
                  <span className="welcome-art-tag">THE NEXT LOT</span>
                </div>
                <div>
                  <p className="eyebrow">START WITH A WORKING EXAMPLE</p>
                  <h2>
                    Eight products. Three suppliers.
                    <br />A budget worth keeping.
                  </h2>
                  <p>
                    Load the original synthetic example, inspect what is known
                    about demand, then calculate a purchase proposal. No
                    accounts or paid services needed.
                  </p>
                  <button
                    className="button primary"
                    disabled={!!busy || showcase}
                    onClick={() => sample(true)}
                  >
                    {busy || "Load example workspace"}
                    <ArrowRight size={18} />
                  </button>
                  <button
                    className="text-button"
                    onClick={() => setTab("sources")}
                  >
                    Or import your own CSV files
                  </button>
                </div>
              </section>
            ) : (
              <>
                {plan && !usingCurrent && (
                  <div className="alert warning">
                    <WarningCircle size={20} />
                    <span>
                      This plan uses earlier source inputs. It remains available
                      as history; build a new proposal against the current
                      dataset to make changes.
                    </span>
                  </div>
                )}
                <div className="desk-layout">
                  <aside className="buying-brief">
                    <p className="eyebrow">01 / SET THE BUY</p>
                    <h2>
                      Keep the cash
                      <br />
                      in view.
                    </h2>
                    <label className="field-label" htmlFor="budget">
                      Cash budget <span>USD · includes freight</span>
                    </label>
                    <div className="money-input">
                      <span>$</span>
                      <input
                        id="budget"
                        type="number"
                        min="0"
                        max="100000"
                        step="0.01"
                        value={budget}
                        onChange={(e) => setBudget(e.target.value)}
                        disabled={showcase}
                      />
                    </div>
                    <div className="brief-fields">
                      <label>
                        Review interval
                        <select
                          value={reviewDays}
                          onChange={(e) => setReviewDays(e.target.value)}
                          disabled={showcase}
                        >
                          {[7, 14, 21, 28].map((n) => (
                            <option value={n} key={n}>
                              {n} days
                            </option>
                          ))}
                        </select>
                      </label>
                      <label>
                        Planning percentile
                        <select
                          value={percentile}
                          onChange={(e) => setPercentile(e.target.value)}
                          disabled={showcase}
                        >
                          {[80, 90, 95].map((n) => (
                            <option value={n} key={n}>
                              P{n}
                            </option>
                          ))}
                        </select>
                      </label>
                    </div>
                    <p className="brief-explanation">
                      A higher percentile permits more cover. It is a model
                      assumption, not a guaranteed service level.
                    </p>
                    <button
                      className="button primary build"
                      disabled={!!busy || showcase || !dataset}
                      onClick={create}
                    >
                      <Scales size={18} />
                      {busy === "Solving proposal"
                        ? "Calculating…"
                        : "Build purchase proposal"}
                      <ArrowRight size={17} />
                    </button>
                    <div className="brief-divider" />
                    <div className="brief-note">
                      <ShieldCheck size={23} />
                      <p>
                        Case packs, supplier minimums and freight are checked
                        together. Poor source coverage blocks automatic buying.
                      </p>
                    </div>
                    {plan && (
                      <div className="solver-status">
                        <span className="status-dot" />
                        <span>
                          {plan.reviewed_override
                            ? "Original solver baseline"
                            : plan.solver.status === "optimal"
                              ? "Candidate optimum proved"
                              : "No eligible items"}
                          <small>
                            {plan.solver.candidate_count} options · HiGHS solver
                          </small>
                        </span>
                      </div>
                    )}
                  </aside>
                  <section
                    className="order-sheet"
                    aria-label="Purchase proposal"
                  >
                    <div className="sheet-heading">
                      <div>
                        <p className="eyebrow">02 / REVIEW THE LOT</p>
                        <h2>
                          {plan ? "Purchase proposal" : "Product register"}
                          <span className="count-pill">{products.length}</span>
                        </h2>
                      </div>
                      {plan && (
                        <span className={`state-pill ${plan.state}`}>
                          <span className="status-dot" />
                          {plan.state === "approved"
                            ? "Approved snapshot"
                            : "Draft for review"}
                        </span>
                      )}
                    </div>
                    <div className="sheet-controls">
                      <label className="search-field">
                        <span className="sr-only">Search products</span>
                        <input
                          placeholder="Find a product or SKU…"
                          value={search}
                          onChange={(e) => setSearch(e.target.value)}
                        />
                      </label>
                      <div>
                        <label className="sr-only" htmlFor="supplier-filter">
                          Filter supplier
                        </label>
                        <select
                          id="supplier-filter"
                          value={supplier}
                          onChange={(e) => setSupplier(e.target.value)}
                        >
                          <option value="all">All suppliers</option>
                          {suppliers.map((s) => (
                            <option key={s.supplier_id} value={s.supplier_id}>
                              {s.name}
                            </option>
                          ))}
                        </select>
                      </div>
                      <span className="quiet results-count">
                        {visible.length} of {products.length}
                      </span>
                    </div>
                    <div className="table-scroll">
                      <table className="product-table">
                        <thead>
                          <tr>
                            <th>PRODUCT / LAST 28 DAYS</th>
                            <th>ON HAND</th>
                            <th>CASE</th>
                            <th>BUY UNITS</th>
                            <th>MERCHANDISE</th>
                            <th>REVIEW</th>
                          </tr>
                        </thead>
                        <tbody>
                          {visible.map((p) => {
                            const l = plan?.lines.find((x) => x.sku === p.sku),
                              blocked = l ? !l.eligible : !p.quality.eligible;
                            return (
                              <tr
                                key={p.sku}
                                className={
                                  product?.sku === p.sku ? "selected" : ""
                                }
                              >
                                <td>
                                  <button
                                    className="product-name"
                                    onClick={() => setSelected(p.sku)}
                                    aria-label={`Inspect ${p.name}`}
                                  >
                                    <span
                                      className={`product-glyph glyph-${p.sku.slice(-1)}`}
                                    >
                                      <Package size={25} weight="light" />
                                    </span>
                                    <span>
                                      <strong>{p.name}</strong>
                                      <small>
                                        {p.sku}{" "}
                                        <span>
                                          · {money(p.unit_cost_cents)} / unit
                                        </span>
                                      </small>
                                    </span>
                                    <Spark history={p.history} />
                                  </button>
                                </td>
                                <td>
                                  {p.on_hand}
                                  <small>
                                    {p.on_order
                                      ? `+${p.on_order} inbound`
                                      : "No inbound"}
                                  </small>
                                </td>
                                <td>
                                  {p.pack_size}
                                  <small>Min {p.min_order}</small>
                                </td>
                                <td className="quantity-cell">
                                  {l ? l.quantity : "—"}
                                </td>
                                <td>
                                  {l
                                    ? money(l.quantity * p.unit_cost_cents)
                                    : "—"}
                                </td>
                                <td>
                                  <span
                                    className={`review-pill ${blocked ? "blocked" : l?.quantity ? "buy" : "hold"}`}
                                  >
                                    {blocked
                                      ? "Data hold"
                                      : l?.quantity
                                        ? "Buy"
                                        : l
                                          ? "Hold"
                                          : "Ready"}
                                  </span>
                                </td>
                              </tr>
                            );
                          })}
                        </tbody>
                      </table>
                      {visible.length === 0 && (
                        <div className="no-results">
                          No products match these filters.{" "}
                          <button
                            className="text-button"
                            onClick={() => {
                              setSearch("");
                              setSupplier("all");
                            }}
                          >
                            Clear filters
                          </button>
                        </div>
                      )}
                    </div>
                    {plan ? (
                      <>
                        <div className="purchase-total">
                          <div>
                            <span>MERCHANDISE</span>
                            <strong>
                              {money(plan.summary.merchandise_cents)}
                            </strong>
                          </div>
                          <span className="total-operator">+</span>
                          <div>
                            <span>SUPPLIER FREIGHT</span>
                            <strong>{money(plan.summary.freight_cents)}</strong>
                          </div>
                          <span className="total-operator">=</span>
                          <div className="all-in">
                            <span>PROPOSED SPEND</span>
                            <strong>{money(plan.summary.total_cents)}</strong>
                          </div>
                        </div>
                        <div className="budget-track">
                          <span
                            style={{
                              width: `${plan.parameters.budget_cents ? (plan.summary.total_cents / plan.parameters.budget_cents) * 100 : 0}%`,
                            }}
                          />
                        </div>
                        <div className="budget-caption">
                          <span>
                            {money(plan.summary.remaining_cents)} unallocated
                            from {money(plan.parameters.budget_cents)}
                          </span>
                          <span>
                            {plan.summary.ordered_skus} products ·{" "}
                            {plan.summary.suppliers.length} suppliers
                          </span>
                        </div>
                        <div className="sheet-actions">
                          <div>
                            <span className="plan-id">{plan.id}</span>
                            <span className="quiet">
                              Revision {plan.revision}
                              {plan.reviewed_override
                                ? " · buyer quantities"
                                : " · solver quantities"}
                            </span>
                          </div>
                          <div>
                            <button
                              className="button ghost"
                              disabled={!mutable || !!busy}
                              onClick={() => beginReview("quantities")}
                            >
                              Review quantities
                            </button>
                            <button
                              className="button primary"
                              disabled={
                                !mutable || !!busy || !plan.summary.units
                              }
                              onClick={() => beginReview("approve")}
                            >
                              <Check size={16} />
                              Approve proposal
                            </button>
                          </div>
                        </div>
                        {plan.state === "approved" && (
                          <div className="approved-download">
                            <CheckCircle size={20} />
                            <span>
                              Reviewed by {plan.recorded_by}. Nothing sent to
                              suppliers.
                            </span>
                            <a
                              className="text-link"
                              href={fileHref("csv")}
                              download
                            >
                              <DownloadSimple size={16} />
                              Purchase proposal CSV
                            </a>
                          </div>
                        )}
                      </>
                    ) : (
                      <div className="register-note">
                        <ArrowRight size={18} />
                        Set a budget and build a proposal to compare models and
                        calculate quantities.
                      </div>
                    )}
                  </section>
                </div>
                {product && (
                  <section
                    className="product-inspector"
                    aria-label="Product evidence"
                  >
                    <div className="inspector-heading">
                      <div>
                        <p className="eyebrow">03 / UNDERSTAND THE DECISION</p>
                        <h2>
                          {product.name}
                          <span className="quiet">{product.sku}</span>
                        </h2>
                      </div>
                      <span className="quality-score">
                        {product.quality.counts.in_stock} /{" "}
                        {product.quality.days} observed days
                      </span>
                    </div>
                    <div className="inspector-grid">
                      <div className="demand-panel">
                        <div className="section-subhead">
                          <h3>Demand, with the gaps left visible.</h3>
                          <span className="quiet">
                            {line?.horizon
                              ? `${line.horizon}-day protection window`
                              : "Historical observations"}
                          </span>
                        </div>
                        <DemandChart
                          product={product}
                          line={line}
                          asOf={currentAsOf}
                        />
                        <div className="receiving-strip">
                          <span>
                            <Package size={17} />
                            {product.on_hand} on hand
                          </span>
                          <ArrowRight size={15} />
                          <span>
                            {product.on_order
                              ? `${product.on_order} inbound · ${shortDate(product.arrival_date!)}`
                              : "No pending inbound"}
                          </span>
                          <ArrowRight size={15} />
                          <span>New lot · {product.lead_days} days lead</span>
                        </div>
                        {line?.chosen && (
                          <div className="risk-note">
                            <Clock size={19} />
                            <p>
                              <strong>
                                {number(line.chosen.pre_arrival_lost_units)}{" "}
                                expected unfilled units before the new lot
                                arrives.
                              </strong>{" "}
                              New orders cannot fix an earlier shortage. Total
                              modelled unfilled demand with this quantity:{" "}
                              {number(line.chosen.expected_lost_units)} units
                              over {line.horizon} days.
                            </p>
                          </div>
                        )}
                      </div>
                      <div className="decision-panel">
                        {line?.eligible ? (
                          <>
                            <div className="section-subhead">
                              <h3>Let the baselines compete.</h3>
                            </div>
                            <p className="muted-copy">
                              Four rolling 7-day origins. Each prediction sees
                              only earlier history; scores use{" "}
                              {line.validation_days} known in-stock days.
                            </p>
                            <table className="model-table">
                              <thead>
                                <tr>
                                  <th>MODEL</th>
                                  <th>MAE · UNITS</th>
                                  <th>WAPE</th>
                                </tr>
                              </thead>
                              <tbody>
                                {line.validation?.map((m) => (
                                  <tr
                                    key={m.model}
                                    className={
                                      m.model === line.selected_model
                                        ? "winner"
                                        : ""
                                    }
                                  >
                                    <td>
                                      {m.label}
                                      {m.model === line.selected_model && (
                                        <CheckCircle size={15} weight="fill" />
                                      )}
                                    </td>
                                    <td>{number(m.mae, 2)}</td>
                                    <td>
                                      {m.wape === null
                                        ? "Undefined"
                                        : number(m.wape * 100, 1) + "%"}
                                    </td>
                                  </tr>
                                ))}
                              </tbody>
                            </table>
                            <p className="fine-print">
                              Selection-fold scores, not independent accuracy
                              for the winning model. Lower MAE wins; stable ties
                              favor the simpler baseline.
                            </p>
                            <div className="decision-explanation">
                              <Leaf size={22} />
                              <p>
                                <strong>
                                  {line.quantity
                                    ? `Propose ${line.quantity} units`
                                    : "Hold this buy"}
                                  .
                                </strong>{" "}
                                {line.quantity
                                  ? `${line.quantity / product.pack_size} case packs · ${money(line.quantity * product.unit_cost_cents)} merchandise.`
                                  : "The cash-constrained candidate plan chose zero for this item."}{" "}
                                Conditional horizon demand P10 / P50 / P90:{" "}
                                {number(line.demand_p10)} /{" "}
                                {number(line.demand_p50)} /{" "}
                                {number(line.demand_p90)} units.
                              </p>
                            </div>
                          </>
                        ) : (
                          <>
                            <div className="data-hold">
                              <WarningCircle size={23} />
                              <h3>
                                {line
                                  ? "Automatic buy on hold"
                                  : "Source quality first"}
                              </h3>
                            </div>
                            {(line?.reasons ?? product.quality.reasons).map(
                              (r) => (
                                <p className="muted-copy" key={r}>
                                  {r}
                                </p>
                              ),
                            )}
                            {product.quality.eligible && !line && (
                              <p className="muted-copy">
                                This product has enough known availability to
                                compare the baselines. Build a proposal to see
                                the model evidence.
                              </p>
                            )}
                            <dl className="quality-list">
                              <div>
                                <dt>Known in stock</dt>
                                <dd>{product.quality.counts.in_stock} days</dd>
                              </div>
                              <div>
                                <dt>Stockout days</dt>
                                <dd>{product.quality.counts.stockout}</dd>
                              </div>
                              <div>
                                <dt>Unknown availability</dt>
                                <dd>{product.quality.counts.unknown}</dd>
                              </div>
                              <div>
                                <dt>Missing calendar rows</dt>
                                <dd>{product.quality.counts.missing}</dd>
                              </div>
                            </dl>
                            <p className="fine-print">
                              A stockout zero is not proof of zero demand.
                              Blocked products require better source history;
                              this application does not invent lost sales.
                            </p>
                          </>
                        )}
                      </div>
                    </div>
                  </section>
                )}
                {plan && (
                  <section className="supplier-section">
                    <div className="section-subhead">
                      <h2>What each supplier would receive.</h2>
                      <span className="quiet">
                        Purchasing proposals only · not sent
                      </span>
                    </div>
                    <div className="supplier-orders">
                      {plan.summary.suppliers.map((s) => (
                        <article key={s.supplier_id}>
                          <p className="eyebrow">{s.supplier_id}</p>
                          <h3>{s.name}</h3>
                          <div className="supplier-math">
                            <span>
                              {money(s.merchandise_cents ?? 0)} merchandise
                            </span>
                            <span>+ {money(s.freight_cents)} freight</span>
                            <strong>{money(s.total_cents ?? 0)}</strong>
                          </div>
                          <p className="fine-print">
                            <Check size={14} /> {money(s.min_order_cents)}{" "}
                            merchandise minimum met
                          </p>
                        </article>
                      ))}
                      {!plan.summary.suppliers.length && (
                        <p className="muted-copy">
                          No supplier orders fit this proposal. Check your
                          budget, data quality and minimums.
                        </p>
                      )}
                    </div>
                  </section>
                )}
              </>
            )}
          </>
        )}
        {workspace && tab === "sources" && (
          <>
            <section className="page-heading">
              <div>
                <p className="eyebrow">THE SOURCE ROOM</p>
                <h1>Know what went into the buy.</h1>
                <p>
                  Three related CSV files, one planning date, one reproducible
                  source fingerprint.
                </p>
              </div>
              <button
                className="button ghost"
                onClick={() => sample(false)}
                disabled={!!busy}
              >
                Load sample into form
                <ArrowDown size={17} />
              </button>
            </section>
            {dataset && (
              <div className="source-summary">
                <div>
                  <p className="eyebrow">CURRENT INPUTS</p>
                  <h2>{dataset.name}</h2>
                  <p>
                    {dataset.catalog.length} products ·{" "}
                    {dataset.suppliers.length} suppliers ·{" "}
                    {dataset.sales_rows.toLocaleString()} daily rows · as of{" "}
                    {shortDate(dataset.as_of)}
                  </p>
                </div>
                <div>
                  <span className="eyebrow">NORMALIZED SHA-256</span>
                  <code>{dataset.fingerprint}</code>
                  <small>Imported {timestamp(dataset.imported_at)}</small>
                </div>
              </div>
            )}
            <form
              onSubmit={(e) => {
                e.preventDefault();
                action("Importing source", async () => {
                  await api("/api/datasets", "POST", source);
                  setSelected("");
                  await load();
                  setNotice(
                    "Source files validated and saved atomically. Earlier proposals remain in the journal.",
                  );
                });
              }}
            >
              <div className="source-form-heading">
                <label>
                  Dataset name
                  <input
                    value={source.name}
                    onChange={(e) =>
                      setSource({ ...source, name: e.target.value })
                    }
                    placeholder="e.g. Fieldwork Supply · December buy"
                    required
                    maxLength={100}
                    disabled={showcase}
                  />
                </label>
                <label>
                  Planning date
                  <input
                    type="date"
                    value={source.as_of}
                    onChange={(e) =>
                      setSource({ ...source, as_of: e.target.value })
                    }
                    required
                    disabled={showcase}
                  />
                </label>
              </div>
              <div className="csv-grid">
                {(
                  [
                    ["catalog_csv", "01", "Product catalog", "catalog.csv"],
                    ["suppliers_csv", "02", "Supplier terms", "suppliers.csv"],
                    ["sales_csv", "03", "Sales & availability", "sales.csv"],
                  ] as const
                ).map(([key, num, title, file]) => (
                  <section key={key} className="csv-panel">
                    <p className="eyebrow">
                      {num} / {file}
                    </p>
                    <h2>{title}</h2>
                    <label className="file-input-label">
                      <FileArrowUp size={17} />
                      Choose CSV file
                      <input
                        aria-label={`Upload ${title}`}
                        type="file"
                        accept=".csv,text/csv"
                        disabled={showcase}
                        onChange={async (e) => {
                          const f = e.target.files?.[0];
                          if (!f) return;
                          if (f.size > 3000000) {
                            setError("Each CSV must be smaller than 3 MB.");
                            return;
                          }
                          setSource((prev) => ({ ...prev, [key]: "" }));
                          try {
                            const value = await f.text();
                            setSource((prev) => ({ ...prev, [key]: value }));
                          } catch {
                            setError("Could not read this file.");
                          }
                        }}
                      />
                    </label>
                    <label className="sr-only" htmlFor={key}>
                      {title} CSV
                    </label>
                    <textarea
                      id={key}
                      value={source[key]}
                      spellCheck={false}
                      onChange={(e) =>
                        setSource({ ...source, [key]: e.target.value })
                      }
                      placeholder="Choose a file or paste its CSV text here."
                      disabled={showcase}
                    />
                    <small>
                      {source[key]
                        ? Math.max(
                            0,
                            source[key].trim().split("\n").length - 1,
                          ).toLocaleString() + " data rows ready"
                        : "Exact column headers are required."}
                    </small>
                  </section>
                ))}
              </div>
              <div className="import-footer">
                <p>
                  Replacing inputs preserves previous plans and blocks their
                  further approval until a new draft is built.{" "}
                  {showcase
                    ? "Run locally to import."
                    : "All data stays in this local workspace."}
                </p>
                <button
                  className="button primary"
                  disabled={
                    !!busy ||
                    showcase ||
                    !source.name ||
                    !source.catalog_csv ||
                    !source.suppliers_csv ||
                    !source.sales_csv
                  }
                  type="submit"
                >
                  <FileArrowUp size={18} />
                  {busy || "Validate & import source"}
                </button>
              </div>
            </form>
          </>
        )}
        {workspace && tab === "journal" && (
          <>
            <section className="page-heading">
              <div>
                <p className="eyebrow">THE PLAN JOURNAL</p>
                <h1>A decision you can return to.</h1>
                <p>
                  Source snapshots, quantity changes and review notes survive a
                  workspace restart.
                </p>
              </div>
            </section>
            <div className="journal-layout">
              <section className="journal-list">
                <h2>
                  Saved proposals{" "}
                  <span className="count-pill">{workspace.plans.length}</span>
                </h2>
                {workspace.plans.map((p) => (
                  <button
                    key={p.id}
                    className={`journal-item ${p.id === plan?.id ? "current" : ""}`}
                    onClick={() =>
                      action("Opening proposal", async () =>
                        setPlan(await api("/api/plans/" + p.id)),
                      )
                    }
                  >
                    <span className="journal-id">
                      {p.id}
                      <span className={`state-pill ${p.state}`}>{p.state}</span>
                    </span>
                    <strong>{p.dataset_name}</strong>
                    <span>
                      {money(p.summary.total_cents)} · {p.summary.ordered_skus}{" "}
                      products · revision {p.revision}
                    </span>
                    <small>{timestamp(p.created_at)}</small>
                  </button>
                ))}
                {workspace.plans.length === 0 && (
                  <p className="muted-copy">
                    Your first saved proposal will appear here.
                  </p>
                )}
              </section>
              <section className="journal-details">
                {plan ? (
                  <>
                    <div className="section-subhead">
                      <h2>{plan.id}</h2>
                      <button
                        className="text-button"
                        onClick={() => setTab("desk")}
                      >
                        Open on buying desk
                        <ArrowRight size={16} />
                      </button>
                    </div>
                    <dl className="journal-facts">
                      <div>
                        <dt>Source fingerprint</dt>
                        <dd>
                          <code>{plan.dataset_fingerprint}</code>
                        </dd>
                      </div>
                      <div>
                        <dt>Planning assumptions</dt>
                        <dd>
                          {money(plan.parameters.budget_cents)} budget ·{" "}
                          {plan.parameters.review_days}-day review · P
                          {plan.parameters.percentile}
                        </dd>
                      </div>
                    </dl>
                    <ol className="event-list">
                      {plan.events.map((e, i) => (
                        <li key={e.hash}>
                          <span className="event-marker">{i + 1}</span>
                          <div>
                            <strong>
                              {e.action.replaceAll("_", " ")}
                              <span>Revision {e.revision}</span>
                            </strong>
                            <p>{e.note}</p>
                            <small>
                              {e.recorded_by} · {timestamp(e.at)}
                            </small>
                          </div>
                        </li>
                      ))}
                    </ol>
                    <a
                      className="button ghost"
                      href={fileHref("evidence")}
                      download
                    >
                      <DownloadSimple size={17} />
                      Download decision evidence
                    </a>
                    <p className="fine-print">
                      Recorded names are buyer-provided attribution, not
                      verified identities. Hash-linked local events detect
                      inconsistent exports; a database owner can rewrite both
                      events and hashes.
                    </p>
                  </>
                ) : (
                  <p>Select a saved proposal to inspect its history.</p>
                )}
              </section>
            </div>
          </>
        )}
        {workspace && tab === "method" && (
          <>
            <section className="page-heading">
              <div>
                <p className="eyebrow">HOW THE DESK WORKS</p>
                <h1>Useful assumptions. Visible limits.</h1>
                <p>
                  A small, explicit planning model you can inspect and
                  challenge.
                </p>
              </div>
            </section>
            <div className="method-grid">
              {[
                [
                  "01",
                  "Observe before estimating",
                  "Only known in-stock sales score the models. Missing and censored days are filled causally for fitting, from earlier observed weekday or trailing means. This is not lost-sales reconstruction. Under 70 days or under 80% observed coverage puts a product on hold.",
                ],
                [
                  "02",
                  "Compare honest baselines",
                  "Trailing mean, weekday mean and Croston-SBA α 0.1 compete over four non-overlapping seven-day validation origins. Earlier history only; pooled MAE selects the model. WAPE is undefined when the observed total is zero. Selection scores are not independent winner evaluation.",
                ],
                [
                  "03",
                  "Explore conditional demand",
                  "256 seeded residual-resampling paths are simulated for lead time plus the review interval. These sensitivity paths assume exchangeable daily residuals and fixed lead times. P10–P90 is not a calibrated service guarantee.",
                ],
                [
                  "04",
                  "Choose feasible case packs",
                  "A real HiGHS mixed-integer solver chooses one quantity per eligible SKU, considering budget, freight, minimum supplier spend and SKU packs/MOQs. The objective reduces expected unfilled units weighted by the supplied unit margin, with a tiny spend tie-breaker. It is not realized profit.",
                ],
                [
                  "05",
                  "Respect arrival dates",
                  "Daily lost-sales stock flow receives existing inbound and new purchases on their stated dates. The simulation does not backorder missed sales. New buys never repair shortages before arrival. At most 128 positive case-pack candidates are modeled per SKU.",
                ],
                [
                  "06",
                  "Review, record, export",
                  "Quantity overrides obey the same constraints and require reasons. An approved proposal becomes immutable. Stale inputs and revision conflicts block edits. Exports are proposals only; the application never contacts suppliers. Local single-user scope, one location and USD.",
                ],
              ].map(([num, title, copy]) => (
                <article key={num}>
                  <span className="method-number">{num}</span>
                  <h2>{title}</h2>
                  <p>{copy}</p>
                </article>
              ))}
            </div>
            <div className="method-sources">
              <h2>Read the method and the source.</h2>
              <a
                href="https://otexts.com/fpp3/toolbox.html"
                target="_blank"
                rel="noreferrer"
              >
                Forecasting: Principles and Practice
                <ArrowUpRight size={16} />
              </a>
              <a
                href="https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.milp.html"
                target="_blank"
                rel="noreferrer"
              >
                SciPy mixed-integer programming
                <ArrowUpRight size={16} />
              </a>
              <a
                href="https://github.com/SemmAlexx/next-lot"
                target="_blank"
                rel="noreferrer"
              >
                Next Lot source & verification
                <ArrowUpRight size={16} />
              </a>
            </div>
          </>
        )}
        <footer className="app-footer">
          <span>
            <Mark />
            Next Lot · Purchasing, considered.
          </span>
          <span>
            {showcase ? "Original synthetic example" : "Local purchasing data"}{" "}
            ·{" "}
            {showcase
              ? "Read-only walkthrough"
              : "Single-user local application"}{" "}
            · v1.0
          </span>
        </footer>
      </main>
      {reviewMode && plan && (
        <Modal
          title={
            reviewMode === "approve"
              ? "Approve the purchase proposal"
              : "Review case-pack quantities"
          }
          close={() => {
            if (!busy) {
              setReviewMode(null);
              setError("");
            }
          }}
        >
          {error && (
            <div className="alert error" role="alert">
              <WarningCircle size={18} />
              {error}
            </div>
          )}
          <p className="modal-copy">
            {reviewMode === "approve"
              ? `${money(plan.summary.total_cents)} including freight, ${plan.summary.units} units across ${plan.summary.suppliers.length} suppliers. Approval freezes this version; no order is sent.`
              : "Zero means hold. Nonzero quantities must use the displayed case packs, meet minimums and stay within this plan’s candidate range. Supplier minimums and budget are checked together."}
          </p>
          {reviewMode === "quantities" && (
            <div className="review-lines">
              {plan.lines.map((l) => (
                <label key={l.sku}>
                  <span>
                    <strong>{l.name}</strong>
                    <small>
                      {l.eligible
                        ? `Case ${l.pack_size} · min ${l.min_order} · max ${l.options.at(-1)?.quantity ?? 0}`
                        : "Blocked by source quality / planning range"}
                    </small>
                  </span>
                  <input
                    aria-label={`${l.name} quantity`}
                    type="number"
                    min="0"
                    step={l.pack_size}
                    max={l.options.at(-1)?.quantity ?? 0}
                    disabled={!l.eligible}
                    value={quantities[l.sku] ?? 0}
                    onChange={(e) =>
                      setQuantities({
                        ...quantities,
                        [l.sku]: Number(e.target.value),
                      })
                    }
                  />
                </label>
              ))}
            </div>
          )}
          <label className="modal-label">
            Recorded by
            <input
              value={buyer}
              onChange={(e) => setBuyer(e.target.value)}
              maxLength={100}
              placeholder="Your name for the local record"
            />
          </label>
          <label className="modal-label">
            Review note
            <textarea
              value={note}
              onChange={(e) => setNote(e.target.value)}
              minLength={8}
              maxLength={100}
              placeholder={
                reviewMode === "approve"
                  ? "What did you check before approving?"
                  : "Why are you changing the quantities?"
              }
            />
          </label>
          <div className="modal-actions">
            <button
              className="button ghost"
              disabled={!!busy}
              onClick={() => setReviewMode(null)}
            >
              Cancel
            </button>
            <button
              className="button primary"
              disabled={!!busy || note.trim().length < 8 || !buyer.trim()}
              onClick={saveReview}
            >
              <Check size={17} />
              {busy ||
                (reviewMode === "approve"
                  ? "Approve & freeze snapshot"
                  : "Save quantity review")}
            </button>
          </div>
        </Modal>
      )}
      {busy && (
        <div className="busy-indicator" role="status">
          <ArrowClockwise size={16} />
          {busy}
        </div>
      )}
    </>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
