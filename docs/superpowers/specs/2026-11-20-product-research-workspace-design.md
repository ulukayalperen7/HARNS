# Product research workspace design

Status: Packet1 approved for implementation; subsequent work follows the staged checklist. This document does not amend accepted ADRs or claim planned capabilities exist.

## Intent

Deliver a usable local financial research assistant: a question and selected evidence lead to a controlled calculation, an inspectable result, and an evidence-based follow-up. The user requests one ordered TODO list and incremental closure before further implementation.

## Reference inspection

All48 supplied local files were accessible:44PNG screenshots and4HTML clipboard documents. Every image was visually inspected in labeled contact sheets and OCR-extracted; all four HTML documents were text-extracted. No remote page was opened or service entitlement tested. Exact source inventory, hashes, text and contact sheets stay private in `tmp/product-plan/`. The separate attached HARNS screenshot confirms the current two-tool conversation boundary.

| Supplied reference group | Observed content | HARNS consequence |
|---|---|---|
| HTML01; image02 | Logo discussion and selected Gated H; palette proposal | Keep the Gated H identity; unify supplied geometry across app/SVG/icon resources. Treat proposed colors as a design reference, not policy or a new approved brand decision. |
| HTML04/05/06; images03/07/11/12 | BlinkFin tool catalogs, connector and skill surfaces; BIST/US/crypto categories | Discoverable capability catalog with actual availability, parameters, provenance and permissions. Catalog labels/counts are reference claims, not verified services or HARNS capabilities. |
| Images08–10 | Account, vault and memory tabs requiring sign-in | Clear local settings and storage boundaries; a mandatory cloud account is not implied. |
| Images13–17 | Portfolio, market overview, artifacts, routines and chat | Research results as reusable artifacts; contextual chat; later watchlists/routines with explicit scope. Broker order placement is outside the course product. |
| Images18–26 | Asset chart, history, financials, earnings, holders, analyst/prediction panels | Asset-centered source-backed charts/tables and comparisons, with dates, units and source limitations. No model-generated target prices, buy/sell recommendations or implied data coverage. |
| Images27–35 | Alerts, app gallery, watchlists, screeners, calendars and market dashboards | Research presets, saved screens and later alerts; show only real connected datasets. US/crypto/prediction-market breadth is a separate expansion. |
| Images36–38 | Desktop conversation, sources, project/history navigation | Persistent local conversations, explicit evidence attachments and actionable citations. Incidental non-financial conversation content is excluded. |
| Images39–46 | Shortcuts, local model selection, local/hybrid explanations, privacy, browser/folder/file onboarding | Compact local-model setup and project/file boundaries; local course mode remains offline. General browser automation and hybrid/cloud routing are optional separate profiles. |
| Images47/48 | Similar account onboarding screens | Do not introduce account requirements without a real collaboration need; local use must remain available. |

The numerical market values and generated narratives in reference screenshots are not validated market evidence and must not become research fixtures or training truth. Provider entitlements, licenses, accuracy and historical vintages require independent checks before integration.

## Current implementation facts

The React desktop has Chat, Sources, New study, History and Settings, streamed local inference and Stop. The conversation adapter explicitly advertises and dispatches only `get_workspace` and `inspect_run`. The external stdio MCP adapter separately exposes seven application actions. MCP is an external adapter under ADR0005, not the internal path to expand the local model's authority.

Weekday and technical requests originate new controlled studies. Catch-up, disclosure-reaction and FX-stock review choices reproduce existing calculations. They are not origination APIs. Existing source gates and descriptive limitations remain authoritative. The current stream/session buffer is transient; it cannot recover financial write outcomes after restart. A first12-summary preview is insufficient for many requested family/cohort/horizon comparisons.

## Approaches

1. **Contextual form handoff:** connect selected evidence, existing validated forms and result cards to conversation. This delivers a usable complete journey with the current application services, but does not independently let the model originate research.
2. **Controlled conversational execution:** expose scenario-specific application actions with server-owned durable operation identities, validated parameters, pinned dependencies and recovery. This lets natural-language requests produce saved research, but requires financial write recovery before expanding the conversation allowlist.

Recommended sequence: ship approach1 as the first small product packet; introduce durable request/recovery and approach2 immediately after it. Expand one scenario at a time. This is a proposal, not a user-approved expansion of model permissions.

## User journey

```text
Question + selected snapshot/run + analysis cutoff
       |
resolve missing inputs and show an exact research request
       |
HARNS-owned request identity and pinned scenario workflow
       |
source -> quality -> calculation -> evaluation -> evidence/risk
       |
actual saved result card -> chart/table/report -> cited follow-up
```

A compact conversation shows selected evidence chips, live tool progress, and actual report/result cards. Context IDs/cutoff are frozen per submitted turn; changing selection affects subsequent turns without rewriting completed history. Rejected sources can be discussed for diagnostics but cannot originate a study. Source/run details are expandable. A secondary evidence panel opens the selected chart, report or source without losing the conversation. Market/source acquisition dates remain separate from the research cutoff.

## Boundaries

- Python owns arithmetic, source admission, mandatory tool order, retries, budgets and financial authority.
- Model inputs select typed actions; they cannot supply handlers, SQL, shell, authenticated roles or approvals.
- User intent may authorize an analysis. Extra confirmation is required only where an actual policy requires an explicit assumption or permission; ordinary calculations do not gain repetitive approval dialogs.
- Missing source, cutoff, split, costs or mode is requested or visibly resolved from an explicitly selected application preset. No silent descriptive fallback, missing-price fill or source approval.
- Stop before financial dispatch creates no study and prevents additional dispatch. Once dispatched, the financial handler finishes/reconciles under the existing lifecycle, honoring any independently recorded lifecycle cancellation. Stopping text does not kill or roll back a calculation. Show the actual running/retained outcome, including publication racing with Stop. Test pre-publication, financial commit before lifecycle acknowledgement, and lifecycle completion before chat acknowledgement. A separate financial cancellation control requires its own permission/lifecycle contract.
- Restart/retry resolves a stable request against authoritative receipts. Stream IDs and model tool-call IDs are not financial operation identities.
- Generated explanation, reproduced calculation and historically eligible evidence are distinct statuses. Numerical/provenance verification must precede a verified-explanation label.
- User-editable skills, uploaded files and source text remain untrusted context, never policy overrides.
- Local conversations are separate from temporal/episodic/procedural research memory and immutable research evidence.
- Preserve the existing Python modular monolith, SQLite desktop, React/native-host boundary and external MCP adapter.

## Delivery

`docs/PRODUCT_TODO.md` is the proposed ordered execution checklist. `IMPLEMENTATION_STATUS.md` retains the capability inventory and source limitations; `ROADMAP.md` retains course priorities. Start with one user-visible work packet, allow parallel work within its file ownership boundaries, and close it with tests plus a real native journey. Subsequent packets must preserve accepted contracts and retained reports.
