# HARNS — Open Questions

This register owns unresolved decisions. See [course acceptance](course/overview.md)
for the execution checklist and the [source decision](course/data-readiness.md#project-decision-for-the-course-delivery)
for the declared delivery scope.

## Course MVP

| ID | Remaining question / required decision | Resolve before |
|---|---|---|
| C1 | Which historical membership records and approved peer extensions support research beyond the [frozen cohort](course/cohort-and-index.md)? | Expanding the study universe |
| C3 | Which additional authoritative records are needed for exceptional closures and session-close timing outside the supported calendar coverage? | Expanding or certifying the calendar |
| C4 | The [TUPRS source matrix](../domains/market-data/issuer-metrics.md#official-presentation-availability-acquisition-inventory) records eleven periods. Can authoritative records establish first-release file identity, KAP clock semantics, revision histories and comparability? Which additional materials permit redistribution? The course delivery uses the bounded descriptive scope in the source decision. | Scenario 4 strict acceptance and course compliance |
| C5 | Which original macro releases and vintages cover the required FX, domestic rates, Fed policy and inflation series? | Strict macro admission |
| C6 | What parameters, split dates, minimum samples and uncertainty rules will be declared for new study cases? | New scenario evaluation |
| C7 | What sizing, tradability, costs, capital limits, stops and benchmark assumptions are appropriate for new strategy profiles? | New strategy evaluation |
| C9 | Can the pinned Qwen3.5-4B adapter select among the actual MCP tools and supply valid scopes on fresh questions? Which schema and context limits affect that choice? | Unseen routing rehearsal |
| C10 | Which presentation computer and submission format will the instructor accept, and who will administer unseen questions? | Final delivery rehearsal |
| C12 | How will source reliability be represented at source/item level, and who may override it? Which claim types/rounding tolerances and evidence-selection criteria are required by each scenario? | Context commitment and explanation verification |
| C13 | Do reviewers need additional dispositions beyond accept, reject and request more analysis? How would they fit the append-only and linked-run contract? | Expanding the review interface |
| C14 | What matched unseen inputs, model settings and rubric should be used to extend the [recorded harness A–E experiment](../domains/harness/harness-comparison.md)? | Broader harness evaluation |
| C15 | Does the instructor require the separate six-stock trading challenge as an additional HARNS deliverable? Its local assignment rules are verified, but inclusion in the integrated project is not established. | Course deliverable freeze; do not replace the 30-stock cohort |
| C16 | Are there receipt, retention or packaging requirements for handing off the verified workspace backup and exports? | Release handoff |
| C17 | Which additional source-grounded tasks and authorized corpora should extend the [frozen synthetic training pilot](../domains/harness/model-training-and-evaluation.md#measured-pilot)? | Expanding the training dataset |
| C18 | Can the presenters reproduce the recorded Kaggle QLoRA pilot from the retained training configuration, manifests and pinned checkpoint? | Model handoff |
| C19 | Confirm group-project rules for AI-assisted code, synthetic labels, attribution, retained prompts and individual explanation or modification of code. The individual quiz notices apply to quiz submissions. Record the instructor’s group-project guidance and attribute student, tool and delegated review work accurately. | Group submission and live assessment |
| C20 | How will both contributors reproduce the same pinned local inference revision and group adapter, including offline startup, resource limits and repeatable commands? | Group-model demonstration |
| C21 | The assignment screen shows November 30, 2026 at 23:59. What package format does the instructor accept, and what receipt confirms submission? | Hand-in |

Provider availability, data/model licenses, actual historical coverage, storage quotas, GPU access and current instrument/index membership have not been established merely by reading plans or model/dataset cards. Failed feasibility requires an explicit source/scope/configuration decision, not fabricated data or unsupported claims of model improvement.

## Post-MVP

| ID | Deferred question |
|---|---|
| P1 | Personal transactions: manual entry, statement import or later synchronization; how to link multiple actual actions to research without inferring trades from acceptance? |
| P2 | Portfolio/accounting: timing, multiple accounts, cash/cost basis, realized/unrealized performance, FX valuation, exposure and rebalancing analysis |
| P3 | Broker/exchange account integration: supported read-only sources, reconciliation/deduplication and paper-trading sequence; no broker abstraction now |
| P4 | ML: first justified problem, framework, feature/training/model versions and evaluation artifacts after deterministic baselines |
| P5 | Agent framework/runtime: whether it improves orchestration/tracing while retaining HARNS-owned state, permissions and gates |
| P6 | Which additional comparison views and financial screens justify expansion of the existing desktop workspace? |
| P7 | API/hosted mode: need, use cases and access controls; revisit earlier only if the minimal course UI requires it |
| P8 | Background/event processing: scheduling, durable events, retries and concurrency only when demanded; no standalone Kafka decision |
| P9 | Future storage scaling, retention, additional workers and hosted collaboration if needed |
| P10 | Optional analytical query engine: whether real Parquet query needs justify DuckDB rather than the selected first DataFrame path |
| P11 | Live and additional-market data: providers, licensing, latency/availability semantics and market-specific requirements |
| P12 | X/social media and broader context sources: access rights, curated sources, reliability, time precision and independently verifiable claims |
| P13 | Alerts: triggers, required research validation, channels and throttling |
| P14 | AI Research Outcome Evaluation: choose later scoring, scheduling and regime-aware review under [outcome semantics](../domains/harness/ai-policy.md#20-outcome-evaluation). Preserve original assessments and any explicit hypotheses now; never infer a directional prediction retrospectively from narrative text. |
| P15 | Public/open-source release: timing, license, permitted data/configuration publication and exclusion of personal components |
| P16 | Additional automatic fallback chains, alternative inference hosts and local speech-to-text only if justified by observed limitations; the existing provider-adapter/fallback policy in [data provenance](../domains/market-data/provenance.md#27-provider-failure) still applies to the course system. |
| P17 | Cross-market sector taxonomy and fuller historical membership: sources, mapping and coverage beyond the frozen course experiment |
| P18 | Automatic monitoring of approved YouTube channels/new uploads, lawful transcript or audio acquisition, timestamped claim tracking and later outcome comparisons; not necessary for the small course speech-ingestion example |
| P19 | More advanced retrieval (semantic/vector search, indexing and larger document corpora) only if basic source-aware search/filtering is insufficient; model fine-tuning is not a substitute for retrieval of fresh information |
