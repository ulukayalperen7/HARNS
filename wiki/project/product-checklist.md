# HARNS Product TODO — Implementation Plan

**Status:** T01–T15 have scoped delivery evidence. T10–T11 carry explicit
historical source exclusions. T16 native acceptance and release verification are in progress.
Use the [wiki index](../README.md) for owning contracts.

## Working rules

- `[x]` means the stated acceptance evidence exists. A backend handler, passing unit tests or a visible button alone does not close a product milestone.
- Work on one product packet at a time. Parallel agents may implement independent parts of that packet with explicit file ownership.
- Record meaningful local checks, actual snapshot/run IDs where relevant, limitations and commit. Leave unknown external evidence open.
- Keep this file as the execution checklist. [Implementation status](implementation-status.md) is the capability inventory; [roadmap](roadmap.md) and accepted ADRs own scope/architecture.
- Financial controls, dates, quality and explicit assumptions stay in HARNS. No unrestricted SQL, shell, approval or broker tools.
- The course profile remains fully local. Training and verified AI explanations are separate deliverables from installing an unchanged base model.

## Review focus

- A reply interrupted after publication must recover the saved operation without duplicate calculation.
- Context selection/clearing/navigation/restart must not silently change source, cutoff or request parameters.
- Dataset preview limits must not masquerade as complete counts or missing comparison groups.
- Model prose, user skills, uploaded documents and tool results cannot alter mandatory financial policy.
- Attractive charts, provider responses and replicated calculations cannot certify historical eligibility or accounting comparability.

## Baseline

- [x] **T00 — Inspect supplied references and current implementation.** The reference set comprised 44 images and four HTML captures. UI direction lives in the [design system](../cross-cutting/ui/design-system.md). Source material stays outside Git.
- [x] Native desktop, Gated H app resources, compact navigation, source capture/inspection, SQLite history and controlled weekday/technical forms exist.
- [x] Local base-model streaming, Stop, interrupted-history exclusion and a separate MCP adapter exist. See [local chat](../domains/harness/local-chat.md) and [client validation](../domains/harness/mcp-client-validation.md).

## Packet 1 — Make the current research journey usable

### T01 — Select evidence in conversation

- [x] Add “Discuss” to actual source/run rows and removable snapshot/run context chips beside the composer.
- [x] Share selected evidence between Chat, Sources and History; freeze its bounded IDs and cutoff per submitted turn. Changes/clearing affect the next turn only; the current reply/receipts retain their original context. Bound context together with the conversation request.
- [x] Send explicit source/run IDs through a bounded validated context contract. Python resolves the records; never trust a client-provided textual summary as evidence.

**Files:** `ui/src/App.tsx`, `ui/src/components/chat-panel.tsx`, `ui/src/components/local-research.tsx`, `ui/src/lib/desktop.ts`; core `interfaces/desktop_api.py` and conversation request validation as required by the explicit context contract.
**Closes when:** selecting a real saved run and asking “what are its limitations?” retrieves that exact run without copying a UUID. Clearing removes the explicit selection from the next turn without rewriting completed history. A rejected snapshot can be discussed for diagnostics but cannot be used to originate a study. Verify changing/clearing selection during a stream, navigation, missing records and aggregate context/request limits.
**Dependencies:** T00.

### T02 — Open citations and results from chat

- [x] Render actual cited run IDs as local “Open report” actions outside model-generated Markdown.
- [x] Show bounded expandable tool receipts and an evidence/result panel, preserving the conversation and stream.
- [x] Display source, cutoff, calculation assessment and explanation status separately.

**Files:** same UI controller/components and typed bridge; reuse core `inspect_run` and sandboxed report rendering.
**Closes when:** a citation from returned metadata opens the exact retained report/lifecycle through inspect_run without publication. Invalid IDs or inspection errors preserve completed history and the active stream; failed/stopped prompt/partial pairs stay excluded. Model-authored Markdown URLs cannot impersonate trusted report actions.
**Dependencies:** T01.

### T03 — Complete a study from the conversation workspace

- [x] Open the existing validated weekday/technical form with selected evidence and explicit dates/mode; keep its authoritative submission handler and attempt ID.
- [x] Return a real saved-result card bound to the originating conversation/turn, exact submitted snapshot/parameters and returned run ID, with “Open report” and “Discuss result”.
- [x] Make “New calculation” and “Review retained calculation” visibly distinct; unavailable origination actions remain unavailable.

**Files:** `ui/` controller/research/chat components and typed state; existing core weekday/technical requests remain the financial authority.
**Closes when:** source selection -> chat -> weekday/technical form -> actual saved run -> report -> follow-up succeeds. Python revalidates source eligibility and source.start <= start < split <= as_of < source.end_exclusive. Selection never silently supplies a split or descriptive mode. Verify duplicate submit/unchanged-request retry and lost acknowledgement within the mounted app, navigation during execution, cancelled forms, changed inputs, blocked/failed saved runs and failed refresh. A blocked saved run is not presented as a successful calculation. Restart recovery belongs to T04; this handoff is not autonomous model execution.
**Dependencies:** T01,T02. **First product checkpoint:** demonstrate this complete native journey before expanding scope.

**Acceptance evidence:** Native verification exercised a selected source through the form, saved study, retained report and chat follow-up.

**Limits:** Base-model text remains unverified and can hallucinate issuer names. These descriptive studies do not establish historical source eligibility. Forms and per-message study settings supply explicit financial inputs. The course adapter has completed training. Developer ID signing and notarization remain open.

## Packet 2 — Let chat originate controlled research

### T04 — Durable research requests and recovery

- [x] Persist a server-owned request/attempt binding to canonical source IDs, parameters, recipe and conversation turn; keep it separate from transient stream/model-call IDs.
- [x] Resolve retries and uncertain outcomes from authoritative publication/lifecycle receipts, including app restart.
- [x] Stop generation prevents further action dispatch. An already-dispatched financial handler finishes/reconciles through its existing lifecycle, including any independently recorded lifecycle cancellation; it is not killed or rolled back by stopping text. Show its authoritative running/retained status. A separate “Cancel study” capability needs its own permission/lifecycle contract. Prevent concurrent/changed requests from reusing an identity.

**Files:** core application request/recovery service, existing lifecycle/research storage ports and SQLite adapter for the durable binding; desktop bridge and adversarial tests. Specify its minimal storage contract before editing schemas.
**Closes when:** test Stop before dispatch (no study), during calculation before publication, financial commit before lifecycle acknowledgement, and lifecycle completion before chat acknowledgement. Interruption/restart/retry preserves one result and any existing terminal state. Never report “nothing ran” solely because generation stopped. Changed parameters conflict; a stopped generation cannot hide/duplicate a committed study. A client role or tool-call ID cannot authorize execution.
**Dependencies:** T03. Gate for all model-triggered financial writes.

**Acceptance evidence:** Native interruption and restart verification recovered the same operation and report after durable publication.

**Limits:** dispatch records uncertainty rather than a live worker; retries can repeat CPU work while publication is idempotent. Prepared work requires explicit resume. Local model actions use this durable foundation under the T05 per-message scope.

### T05 — Weekday and technical tools in the local harness

- [x] Expose narrow typed scenario actions through the HARNS application dispatcher; the same handlers serve UI and MCP where appropriate.
- [x] Resolve missing inputs visibly; use application-owned versioned presets for verbose indicator settings. Keep mandatory dependencies fixed in code.
- [x] Add an actual capability catalog: name, purpose, availability/prerequisites and read/acquire/calculate scope. The model receives only the relevant allowed subset.

**Reuse:** `WeekdayRequest`, `TechnicalRequest`, `start_weekday_analysis`, `start_technical_analysis`, `study_analysis.py`; update local-chat advertisement/validation/dispatch consistently. Do not route the internal model through its external MCP server.
**Closes when:** scripted calls first, then the unchanged local model, create an actual study from a natural-language question; strict blocks remain blocked and explicit descriptive results remain inconclusive. Correct schema, cutoff, source, Stop/recovery and injection tests pass. The app/model catalog describes actual callable tools, not a desired tool count.
**Dependencies:** T04.

**Acceptance evidence:** Native local-model verification exercised scoped weekday and technical actions, a strict quality block and retained results after Stop.

**Limits:** This is one user-configured action per message; missing financial settings are not inferred from prose. Local model text remains unverified: native testing observed issuer-name hallucination and a long reply could fail its token budget after the study was safely retained. In the five paired native studies, the controller accepted three interpretations from each model. See the [course delivery report](course/delivery-report.md).

### T06 — Retrieve the exact evidence needed for an answer

- [x] Add bounded typed selectors/pages for original measurements by event family, cohort, period and horizon; preserve source/artifact references and full-catalog counts.
- [x] Connect selected measurements to the saved-report table and local model tool input. The asset chart is part of T07.

**Reuse:** verified source/run inspection and retained technical/weekday reports. Do not infer omitted rows from the first12-summary preview.
**Closes when:** ASELS1/3/5/10-session requested cohorts and THYAOIS/OOS comparisons can all be retrieved by the model and opened by the user. Unknown/warm-up/incomplete outcomes remain explicit; unsupported selectors/limits fail.
**Dependencies:** T05.

**Verification:** The official SDK returned 48 exact ASELS lower-band rows across
four cohorts, three periods and four horizons, plus both THYAO weekday periods,
from retained course reports. Tests exercised local model tool input over loopback,
bounded pages, stale digests, quality blocks and corrupt artifacts. Browser checks
opened the measurement table through the real desktop API.

## Packet 3 — Asset-centered financial workspace

### T07 — Real asset page, history, charts and comparisons

- [x] Add instrument search/selection for the declared cohort and a compact asset view with source-backed OHLCV/volume, date range, research cutoff and quality markers.
- [x] Overlay implemented indicators from deterministic results; show aligned comparison tables/charts and saved scenario-result cards.
- [x] Apply the Gated H consistently and support readable system light/dark appearance with semantic status colors; avoid explanatory page banners and fabricated dashboard data.

**Reuse:** canonical instrument/universe services, retained snapshots and analytics. Any new chart library needs compatibility/license checks; timestamps, units and adjusted-price semantics come from the source contract.
**Closes when:** the user opens THYAO/ASELS, selects a retained date range, inspects a real chart and starts/discusses a study on that same pinned source. Empty/stale/rejected/gapped data is visible; graphs do not bridge unavailable research windows or use later bars.
**Dependencies:** T03,T06. Use screenshots as interaction references, not copied financial content.

**Verification:** Retained THYAO and ASELS captures matched recorded closes and
preserved a missing scheduled session. The chart applies the selected range to
both sources and the study form receives the pinned snapshot and exact dates.
The Markets catalog covers the declared BIST course cohort and daily captures.

### T08 — Persist conversation and local model settings

- [x] Save/reopen/rename local conversations with selected evidence and actual result references, separate from immutable research and future research memory.
- [x] Persist only completed model-history pairs; stopped/failed attempts retain truthful UI status without entering future prompt history as completed answers.
- [x] Show installed model, size/revision, connection/start state and offline readiness; make first-run installation/download a bounded host action with clear progress and failure recovery.

**Closes when:** restart retains the right conversation/source links and a new conversation is independent; model start/download failure does not fabricate connection or completed work. No mandatory cloud sign-in, secrets in transcripts or untrusted executable/model paths.
**Dependencies:** T04 for durable research links. Define storage/retention and installation contracts before implementation.

**Verification:** SQLite upgrade, second-host lock ownership, persisted model preference,
stopped and interrupted turns, exact study links and completed-only model history are
covered by the desktop tests. Chromium reopened a real SQLite conversation across
native bridge instances using a controlled SSE runtime. Managed installation tests
exercise consent, pinned file integrity, transient failures and retry with bounded
fixtures. A full first-run model download is pending operational verification.

## Packet 4 — Complete the required research capabilities

### T09 — Controlled multi-source catch-up origination

- [x] Wrap the existing catch-up calculator in an explicit multi-snapshot lifecycle request and expose it through the shared controlled surfaces.
- [x] Support the instructor's selected-group median separately from target-excluded peers, 20-session ranking and 5/10/20-session outcomes and false-positive limitations.
- [x] Require actual comparable fundamental/macro evidence before structural/temporary lag adjudication or a candidate label.

**Reuse:** `application/research.py::run_catchup`; do not force multiple inputs into the single-snapshot study contract.
**Closes when:** BIMAS/MGROS/MAVI produces a reproducible new run and report with complete/incomplete counts, chosen reference and conditional conclusions. Full gap closure and positive relative return are not conflated.
**Dependencies:** T04–T06; source/evidence gates in T10/T11.

**Verification:** BIMAS, MGROS and MAVI produced new controlled runs over
2024-01-01 through 2026-09-10 with a 2026-01-01 split. The selected-group median
selected 22 in-sample and 5 out-of-sample events. Target-excluded medians selected
32 and 11. Reproduction and independent recomputation of the out-of-sample ranks
matched. The strict request retained a source-eligibility block. Both descriptive
reports preserve missing windows and leave cause and candidate status unclassified.

### T10 — Quarterly fundamentals and disclosure reaction

- [x] Build controlled origination over retained disclosure/issuer/index/peer inputs with local KAP import, catalog selection and explicit issuer manifest attachment.
- [x] Reproduce available standalone-quarter EBITDA margins and gate net debt/TTM EBITDA and period comparisons on source definitions, units, scope and inflation basis.
- [x] Reproduce 1/5/20-session stock/index/sector differences under explicit descriptive clocks. Exclude incomplete windows.
- [x] Record the [delivery scope](course/data-readiness.md#project-decision-for-the-course-delivery) for missing first vintages, publication clocks and independent leverage inputs. Strict results remain blocked.

**Reuse:** disclosure/issuer importers and `run_disclosure_reaction`; existing retained review is not origination.
**Closes when:** the requested TUPRS disclosures are enumerated with coverage/exclusions, traceable definitions and reproduced outcomes. Missing/comparability-unsafe evidence blocks the relevant claims. No invented quarterly facts or causal earnings-price conclusion.
**Dependencies:** T04,T06; authoritative source access and compatibility are explicit external gates.

The controlled TUPRS run covers 11 filings from 2023 year-end to 2026 half-year and 33 complete windows. Independent arithmetic over retained closes matches stock returns and both reference differences. Ten current standalone-quarter margins and ten current issuer-reported leverage multiples are available under explicit descriptive assumptions. All 22 independent leverage calculations and all numeric period changes remain unavailable. The strict run has no measurements. See [issuer source coverage](../domains/market-data/issuer-metrics.md#eleven-disclosure-tuprs-source-execution).
The [official eleven-period source matrix](../domains/market-data/issuer-metrics.md#official-presentation-availability-acquisition-inventory)
records distinct KAP HTML and PDF cover clocks, presentation dates and correction flags.
An archived Q3 2024 deck matches the Turkish file on the next day. The annual FY2024
and FY2025 leverage ratios reproduce from statutory line items at each year-end IAS 29
price level. First-release file identities, clock semantics, complete revision histories,
interim TTM inputs and the FY2023 price-level bridge remain open.

### T11 — FX, macro, news and approved speech context

- [x] Add controlled FX-stock origination and a retained macro/context catalog with exact cutoff, compatible mode and pinned availability assumptions.
- [x] Connect permitted local news and WebVTT imports as dated source claims. Preserve original references, source approval state, excluded claims and coexisting excerpts.
- [x] Diagnose the 30-stock cohort against the scheduled calendar. Twenty-one series have all four OHLC fields missing on the April 9, 2024 half-day.
- [x] Freeze the two project-selected Fed items and April 9 exclusion policy. Strict price replacement and historical commentary signals are outside the delivery scope.

**Reuse:** `run_fx_stock_relationship`, existing macro/context admission and source importers. The [course source decision](course/data-readiness.md#project-decision-for-the-course-delivery) selects the Fed press conference for provenance inspection.
**Closes when:** EREGL/FX question retrieves aligned actual evidence, reports pairing/missingness/assumptions and refuses advice/target prices; later releases are excluded. A genuine speech/news example retains its approval limitations. Strict source readiness is not declared while external evidence remains unresolved.
**Dependencies:** T04,T06. Code completion and external source approval are separate states.

The controlled EREGL/CBRT replay preserves 660 complete pairs and 13 exclusions. The same-cutoff descriptive macro bundle has four of five components, with inflation unavailable. The actual Fed written release contributes one unverified observed excerpt. The 1,149-cue transcript remains excluded for unknown availability. Strict pricing and context claim text remain gated. See [macro evidence](../domains/market-data/macro-context.md#controlled-fx-stock-studies) and [cohort readiness](course/data-readiness.md).
The [offline BIST bulletin importer and basis audit](../domains/market-data/bist-bulletins.md) preserve the
April 9 source ZIP and CSV and compare a selected exchange row with a pinned price
snapshot. The exchange file covers 20 affected symbols directly and the historical
KOZAL row for TRALT. Source identity, adjustment compatibility and original vintage
remain open for price replacement and strict analysis.

### T12 — Evidence verification, review, memory and remaining evaluation

- [x] Commit typed supporting/contradicting evidence and deterministically verify numerical/provenance claims before accepting an AI explanation.
- [x] Add authenticated, append-only human review and temporal/episodic/procedural memory with replay. Conversation persistence is not this memory.
- [x] Execute the scoped Strategy E admission check, shared portfolio risk and scenario/statistical evaluation; keep strategyA–E and harnessA–E experiments separate.

**Closes when:** modified numbers, omitted contradictions, stage skips, forged roles and stale/future context are rejected; measured assessment cannot be overwritten by review; replay preserves source/result/model/policy identity. Remaining strategy/risk gaps have real acceptance evidence or explicitly recorded external blocks.
**Dependencies:** T09–T11 and existing owning contracts in `AI_AND_HARNESS.md`/research policy. Split this packet into focused implementation plans before coding.

The registered FX-stock policy commits versioned supporting and contradicting
measurements and verifies structured claims against the saved evidence. The local
CLI and desktop History record bounded MLX interpretations with pinned inputs, model
provenance, explicit rejection outcomes and replay without inference. macOS
History records authenticated dispositions and explicit closure for this verified
interpretation policy. A closed request for more analysis can refer the same user to
the FX form for an explicitly changed, linked study. The episode CLI lists verified
closures and replays the closed study, evidence, interpretation and closing review
at an explicit visibility cutoff. The weekday policy uses the same evidence,
interpretation, review and closure path through the CLI and desktop bridge; it verifies
exact IS/OOS measurements, opposing outcome counts and required caveats. On the
retained THYAO run, the local MLX model reproduced all 34 measurements and the holdout
conclusion `not_observed` (0 of 3 completed holdout weeks), and an earlier FX
interpretation replayed unchanged. Technical (lower Bollinger), catch-up and
disclosure reaction policies follow the same path, and History shows evidence,
interpretation, review and closure for all five. Closed-episode listing and replay
cover every registered policy. On the retained ASELS, BIMAS/MGROS/MAVI and TUPRS runs
the unchanged local model copied all 67, 57 and 27 approved values exactly but was
rejected for its conclusion: `equal` instead of `within_window_more`, the measurement
key instead of `MAVI.IS`, and `some_horizons` instead of `no_horizon`. Scenario evidence covers bounded
technical summary scopes, complete descriptive catch-up records within the artifact
limit and descriptive disclosure price reactions. Disclosure issuer attachments stay
in the pinned source report. Fixed-capital portfolio replay can assess explicit risk
limits on verified closing marks. The portfolio command can replay A–D signals with
shared cash, next-open exits, protective stops, optional partial fills and
session-by-session opening and closing concentration checks.
The project-selected Fed pair supplies the Strategy E admission demonstration. The EREGL study with this source pair has no historical E return.

Verified closures support symbol, policy and closure-date retrieval plus temporal,
episodic and procedural views. [Scenario sensitivity](../domains/research/evaluation/statistics.md#course-scenario-sensitivity)
and [lagged activity conditions](../domains/research/evaluation/market-regimes.md#equity-activity-and-price-direction)
were exercised on ten retained scenario records and 38 performance sources.
Unavailable C/D inputs and E admission carry their explicit reasons.

## Packet 5 — Group model and external-client delivery

### T13 — Training data, baseline and held-out evaluation

- [x] Build scenario-derived question -> allowed call -> tool evidence -> grounded answer examples with licenses/provenance and negative/unsafe cases.
- [x] Freeze document/time/instrument-aware splits, unseen paraphrases/word-order permutations and genuinely held-out test questions before training.
- [x] Record unchanged-base numerical hallucination, invalid calls, unsupported conclusions, cutoff/rule violations, evidence completeness and repeatability.

**Closes when:** the dataset manifest/counts/splits and actual baseline results are reproducible; no near-duplicate train/test leakage, screenshot values as truth or invented tool outputs presented as real evidence.
**Dependencies:** supported deterministic contracts and T05/T06; final coverage follows T09–T12. This is a separately scoped model work packet.

The [local pilot and reproduction commands](../domains/harness/model-training-and-evaluation.md#reproduce-the-t13-pilot)
cover five deterministic calculators, 35 distinct synthetic source groups and
160/40/85 train/validation/test rows. A separate calibration independently reopens
the five retained desktop studies. Private sources and model outputs stay outside Git.

### T14 — QLoRA pilot, model comparison and offline inference

- [x] Run an isolated pinned LoRA pilot on permitted weights and the frozen training split; record settings, hardware, durations and artifacts outside Git.
- [x] Compare base/tuned versions on the untouched evaluation set and reordered/unseen questions, including regressions and known limits.
- [x] Load the actual group-tuned artifact into the same controlled local runtime and verify offline operation.

**Closes when:** real training logs, adapter identity, dataset counts and base-versus-tuned metrics exist and can be demonstrated. A downloaded base model or synthetic result is not completion.
**Dependencies:** T13 and feasible local hardware/model compatibility.

The [measured pilot](../domains/harness/model-training-and-evaluation.md#measured-pilot)
records CUDA base/tuned results, paired regressions and a network-denied macOS MLX probe.

### T15 — Actual coding-agent client profiles

- [x] Configure/test Claude Code, Codex, OpenCode and pi incrementally against the shared HARNS MCP authority, pinning actual client versions.
- [x] Verify discovery, source inspection, controlled invocation, reconnect/uncertain outcome and invalid-call behavior from each client.

**Closes when:** a real supported client session executes the bounded research journey and cannot bypass HARNS policy. Official SDK tests alone do not close an individual client profile. Cloud-backed external clients remain separate from the offline course profile.
**Dependencies:** T04/T05 and the existing MCP adapter; deeper scenarios follow their originators.

[Four version-pinned client profiles](../domains/harness/mcp-client-validation.md)
ran discovery, source inspection, controlled calls, invalid calls and explicit
reconnection after a lost response. Each retry resolved to one original run.

### T16 — Five-question acceptance and installable course release

- [x] Run all five [instructor contracts](course/question-contracts.md) through the app with actual pinned inputs, first scripted then base/tuned model; keep strict and descriptive outcomes distinct.
- [x] Vary stocks/sectors/dates and question ordering; verify cutoff, incomplete horizons, source citations, no unsupported numbers/advice and reproducibility.
- [x] Prepare four scenario reports, separate model/strategy/harness comparisons, reproduction instructions and limitations. Exercise the native offline model demonstration. See the [technical report](course/delivery-report.md).
- [x] Verify real model download into an empty macOS profile, research backup/restore, DMG integrity and mounted startup on an empty workspace.
- [ ] Exercise macOS setup on a clean machine and finish Developer ID Application signing and notarization.
- [ ] Install the packaged desktop app on a clean Windows machine, load the base model and trained adapter locally, and complete the five study questions offline. Record the Windows version, hardware, runtime and results.

**Partial evidence:** On an isolated copy of the retained workspace, the desktop
operation path (`prepare_study_operation` → `execute_study_operation` → `inspect_run`)
retained a strict and a descriptive run for each of the five questions. Same-submission
retries returned the same operation and run. All five strict runs are
`BLOCKED_BY_DATA_QUALITY` with explicit reasons. All ten reports are byte-identical to
the [deterministic rehearsal](course/deterministic-acceptance.md), including the
selected-group catch-up (27 events) and the 11-disclosure TUPRS bundle. Strict requests
that carried descriptive clocks or a descriptive macro context were rejected. The [native desktop rehearsal](course/desktop-acceptance.md) additionally exercises the React forms, reordered inputs and paired interpretations.

**Closes when:** the complete acceptance matrix has inspectable outcomes and all required course gates are satisfied or an explicit course scope/source decision is recorded. Passing tests or an installer alone does not establish course completion.
**Dependencies:** T09–T15 for the corresponding claims; run rehearsal early and repeat only when relevant changes require it.

## Post-course product backlog — retained, not silently required now

- [x] Save a workspace watchlist and reusable Markets filters for ticker/sector, price availability and watchlist membership.
- [x] Record dated, manually entered BIST holdings in a local research portfolio.
- [x] Screen an explicit BIST session for closing price, percentage change and volume
  with source references and unknown values retained.
- [x] Calculate descriptive holding valuation using an explicitly selected retained close
  and compatible share basis.
- [ ] Add saved deterministic screens with source-backed financial metrics.
- [ ] Scheduled routines and alerts after durable request/recovery, explicit triggers, source freshness and safe notification policies exist.
- [ ] Provider/connector management and versioned research skill presets; user skills never override policy. Verify provider credentials/access/license before displaying a connected capability.
- [ ] Bounded user-selected document/folder import and source-linked artifacts; general filesystem/browser automation needs its own permission and provenance design.
- [ ] US equities, crypto, ETFs/funds, ownership/earnings/social data and richer asset coverage after provider-specific contracts are verified. No prediction-market trading or generated price targets in the course profile.
- [ ] Optional cloud/hybrid research, collaboration/account synchronization and an app/preset gallery as separate product decisions; offline local use stays available.

## Next closure

T16 collects native form and model results, comparison reports, platform-specific
release checks and delivery instructions. The [source decision](course/data-readiness.md#project-decision-for-the-course-delivery)
defines strict exclusions. T13 and T14 model scores retain their own evaluation scope.
