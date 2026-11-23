# Course implementation status

For the November 30 requirements, evidence and open gates, see the [course acceptance matrix](course/overview.md). This page inventories implemented capabilities.

The course scope covers deterministic workflows, a Kaggle QLoRA pilot and offline local inference. The native desktop uses React/TypeScript with a Python webview shell.
Application and domain modules stay independent of presentation.

## Implemented foundations

- Installable Python package, locked environment, structured logging and local checks.
- In-memory instruments/universe revisions; captured price normalization/quality checks.
- SQLite immutable snapshot/run metadata, local content-addressed artifacts and replay.
- Bounded BIST schedule, explicit missing-OHLC quarantine and provenance.
- Stored catch-up, weekday and lower-Bollinger reversal pilots.
- KAP evidence/facts/margins, disclosure reaction pilot, source-reported issuer metrics.
- Strict local issuer transcription import and read-only replay verification.
- Explicit unverified issuer/time attachments with strict/cutoff exclusion gates.
- Executed11-disclosure TUPRS conditional price windows and11 standalone issuer source
  packets;33 price outcomes independently match stored closes. Comparable period changes,
  independent leverage in the retained results and historical source eligibility remain
  unresolved. [Separate statutory reconciliation](../domains/market-data/issuer-metrics.md#independent-annual-net-debt--ttm-ebitda-checks)
  reproduces FY2024 and FY2025 annual leverage.

The [executed fixed-cohort readiness check](course/data-readiness.md) covers all 30
declared stocks: technical/weekday calculations and 2026 OOS A paths execute for all;
21 series retain the same missing scheduled observation, so only 9 full A paths complete.
Source availability does not establish historical eligibility or comparable fundamentals.
Bounded single-session/wider-window requeries retain the April9 gaps for two sampled
affected stocks, with a complete control; provider-versus-SDK cause remains unresolved.
The inspected2026 partition is chronological OOS, not a certified untouched holdout.

The [product checklist](product-checklist.md) records dated verification evidence.
The release verification path exercises the SQLite core and desktop on macOS.

The [deterministic acceptance boundary](course/deterministic-acceptance.md) records the executed
five-question rehearsal, strategy/portfolio checks and remaining source/integration gates.

## Active scope

The [five sample-question contracts](course/question-contracts.md) fix calculation
definitions and acceptance boundaries. Catch-up explicitly distinguishes inclusive
selected-group medians from target-excluded peer medians; their rates are separate.
Stored report views expose technical sample/unknown-condition diagnostics and declared
split alignment without certifying an untouched holdout. Retained package exports preserve
their pinned rendering bytes.
Optional catch-up chronology separates IS/OOS selection and boundary-censored outcomes,
with nominal completed-event intervals. Executed retail proofs cover both reference
definitions; strict source eligibility remains blocked.
Optional disclosure horizon summaries preserve completed/excluded counts and descriptive
mean/median stock, benchmark and peer differences; comparable fundamental grouping is
not inferred. Unrequested summaries preserve existing source-report bytes.
Explicit [index-reference conditions](../domains/research/evaluation/market-regimes.md) group reproduced A–D daily
returns by prior trend and volatility, retaining unknown contexts and source gates.
Executed38-source checks do not certify full market/liquidity/macro regimes.
Fixed-capital [sleeve portfolios](../domains/research/backtesting/portfolio-risk.md) sum verified net wealth
without missing-member fill or cash transfers. The30-stock full path is unavailable;
all 30 inspected 2026 paths aggregate. The portfolio command can replay verified A–D signals with
shared cash, signal exits, stops, optional partial fills and opening/closing risk checks.

Harness integration is active through a durable lifecycle foundation following the
five-question rehearsal. Registered [retained-scenario reviews](../domains/harness/scenario-recipes.md)
reproduce five source kinds through fixed tools and stop at human review, preserving
quality blocks and conservative descriptive assessments. A [controlled weekday request](../domains/research/events/weekday-analysis.md)
originates a new study from retained snapshots with a standalone report and resumable
financial publication. The [HARNS-owned runtime design](../domains/harness/runtime.md) stages domain
recipes, evidence/review, the local-model loop and external coding-agent clients. LLM
training remains separate. Deterministic source coverage and acceptance gates persist.
The [course source decision](course/data-readiness.md#project-decision-for-the-course-delivery) freezes the descriptive use of two Fed items and the strict historical exclusions. [Native desktop delivery](../domains/desktop/bridge.md) includes a frozen
macOS arm64 weekday UI proof and controlled origination for the supported scenarios.

[Local SQLite storage](../domains/market-data/sqlite-workspace.md) supports immutable snapshot/result publication,
transactional lifecycle history and the same research/inspection commands without a
database service. The desktop direction preserves the existing React interface, with a
Python webview shell and bounded bridge to these services. Workspace catalogs, price capture, explicit missing-OHLC derivatives, controlled FX-stock, disclosure reaction, catch-up, weekday and
technical origination, five registered retained-scenario reviews and verified lifecycle/report
inspection are implemented. Markets opens the 30-stock declared course catalog and
charts retained sources with explicit date ranges, quality markers and links into research.
Markets provides a dated price screener, watchlist and saved filters. Portfolio provides
descriptive holding valuation against an explicit retained close.
Chat, Sources, New study, History and Settings share the same workspace.
Local chat uses runtime SSE, incremental native-bridge delivery, Stop and completed-only model history. Actual MLX streaming and cancellation are verified; model claims remain unverified.
History commits and reopens typed supporting and contradicting FX-stock measurements.
The [structured claim verifier](../domains/harness/ai-policy.md) checks exact values, provenance and
required caveats against that saved evidence. The CLI, desktop bridge and History generate
bounded descriptive FX-stock, weekday, technical, catch-up and disclosure reaction
interpretations through an isolated MLX worker and replay their recorded outcomes without
inference. macOS History records device-authenticated reviews against verified results and
can explicitly close the lifecycle using the latest review. Free-form publication remains
open.

## Capability status

The proposed ordered product work packets and acceptance checkboxes are in
[Product TODO](product-checklist.md). The table below records implementation coverage and
remaining source/model gates; it is not a second task-completion checklist.

| Order | Deliverable | State / acceptance |
|---|---|---|
| 1 | Issuer period changes | Implemented guarded prior-year differences and optional artifacts; real-source comparability remains unresolved |
| 2 | Macro/context inputs | FX, policy/Fed and temporal CPI selection plus verified macro composition and D admission implemented. Controlled FX-stock takes matching retained FX and macro evidence. Actual release/vintage evidence remains unresolved. |
| 3 | News and speech | Local news/WebVTT import, exact read-only reproduction, desktop catalog and bounded temporal observed selection implemented with genuine Fed proof. The delivery allowlist binds the two exact Fed manifests. The EREGL report with this source pair withholds historical E performance. |
| 4 | Scenario completion | Stored indicators, exact frozen course peers and complete22-family causal technical catalogue implemented; historical identity and comparable fundamentals remain gated. Strict and descriptive report packages each contain four scenario views |
| 5 | Statistical evaluation | Wilson/Holm primitives, technical IS/OOS censoring/nominal bounds/nonoverlap sensitivity, catch-up chronology, reproduced strategy Newey–West diagnostics and prior index trend/volatility groups implemented; quarter-deletion sensitivity on five question pairs and lagged activity diagnostics over 38 performance sources executed. Causal macro/liquidity claims remain unavailable |
| 6 | Strategy backtests | A–D, buy-and-hold, A/index, reproduced-ledger diagnostics and fixed-capital sleeves with closing risk checks implemented. Shared-cash portfolio replay covers entries, exits, stops, partial fills and session risk checks. Real C/D checks retain missing-input gates. E context admission is reported separately from historical strategy returns. |
| 7 | Harness and MCP | In-process pinned tools, context admission audit, transactional lifecycle journal, five retained-scenario reviews and controlled FX-stock, disclosure reaction, catch-up, weekday and technical origination implemented. Four pinned coding clients exercised stdio discovery, invalid input and lost-response retry. The CLI and desktop History record and replay verified structured interpretations for all five study types. Authenticated permissions and free-form AI publication remain open. |
| 8 | Review and memory | macOS History appends device-authenticated reviews for verified interpretations of all five study types, closes eligible runs and links explicit FX-stock follow-ups. The CLI lists and replays verified closed episodes of every registered evidence policy at a declared cutoff. Symbol, policy and closure-date filtering plus temporal, episodic and procedural recall verified. |
| 9 | Local LLM data/evaluation | [Frozen synthetic pilot](../domains/harness/model-training-and-evaluation.md#unchanged-base-results), 160/40/85 scenario rows, 18/85 exact base responses and 85/85 identical repeated transcripts; five retained desktop studies replay separately |
| 10 | Model fine-tuning | [Kaggle QLoRA pilot](../domains/harness/model-training-and-evaluation.md#measured-pilot) completed; CUDA base/tuned exact answers 16/85 and 56/85; trained adapter exercised offline on macOS MLX |
| 11 | End-to-end experiments | The real TUPRS five-arm strategy and MCP study, quarterly release study, EREGL harness experiment and held-out model comparisons are recorded in the [delivery report](course/delivery-report.md). |
| 12 | Delivery | Source-pinned four-scenario/performance stored views, coverage diagnostics and packaged data dictionary implemented; [technical report, narrated demonstration and offline packet](course/delivery-report.md) available. Classroom attendance and formal submission require presenter confirmation |
| 13 | Desktop application | Bounded native bridge, weekday UI, controlled multi-source and disclosure origination, and retained FX-stock evidence and structured interpretation in History. Frozen macOS arm64 DMG integrity and mounted empty-workspace startup verified. Windows x64 has a pinned offline CPU study path and build procedure. Native Windows execution, Developer ID signing and notarization remain open. |

## Source and completion gates

Actual publication/revision history, corporate-action semantics, historical identity and
full source coverage are incomplete. Explicit descriptive assumptions do not upgrade
strict eligibility. Missing external evidence is reported, not invented. Source documents,
private financial values, weights and generated artifacts remain outside Git.

A module is complete only with executed validation and inspectable output. A full-course
claim additionally requires real coverage, actual training/evaluation evidence and the
required reports/demo; tests or adapters alone do not prove these.
