# A cash-constrained buy, with decisions left visible

## Problem

A buyer has a finite cash budget, three suppliers with different order minimums, and product demand histories that include stockouts and a new launch. A spreadsheet forecast alone does not decide which pack quantities form a feasible combined buy.

## Implemented approach

Next Lot combines strict three-file inputs, availability quality gates, rolling-origin baseline selection, explicit conditional scenarios, daily stock/receipt flow, an actual finite mixed-integer purchasing model and a versioned human review. The interface is a buying sheet, source room and plan journal rather than a general-purpose KPI dashboard.

## Actual controlled result

On the original 8-SKU/3-supplier fixture, a $2,400 cash cap produces a $2,394 solver proposal including $68 freight. The example buyer holds one ten-unit filter case after checking the current shelf count. This valid override reduces the final proposal to $2,366 without violating supplier minimums. Approval records revision 3; the entire saved snapshot and hash-linked events remain identical after a real process restart.

The sparse new product and availability-constrained jar receive no automatic purchase quantity. Their evidence remains visible. The kettle forecast shows unavoidable pre-arrival shortages instead of implying that an order placed today fixes earlier missing stock.

The numerical suite compares the optimizer against exhaustive enumeration on 15 small instances. These controlled checks substantiate the implementation, not a claim of production customer impact or universal forecast superiority.

## Commercial relevance

This case can support discussions about a paid assessment of source availability, a baseline forecasting/backtesting milestone, a bounded replenishment optimizer or a source-system adapter. It does not establish prior production deployment for a client. Integrating an actual retailer requires their data contract, source accuracy checks, operational constraints and deployment requirements.

The market signal was a public [Upwork demand-planning software posting](https://www.upwork.com/jobs/~022107178651022212091?utm_campaign=LLM_chatgpt_MCP_jobpost&utm_content=jobpost&utm_medium=LLM&utm_source=chatgpt), published 5 October 2026 and retrieved 11 December 2026, with a **$25,000 working placeholder** budget and a **20–50 proposal tier**. The broader inventory search also returned non-development and low-budget work; it is not a measure of market frequency. This signal supports relevance, not low developer supply, a guaranteed project value or any relationship with that client. No confidential client requirements or data were used.
