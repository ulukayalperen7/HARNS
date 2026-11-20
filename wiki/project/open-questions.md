# HARNS — Open Questions

**Status:** Reconciled unresolved-decision register; feasibility and external verification remain pending

This file owns unresolved decisions only. Current policy and planned architectural direction belong to the authoritative documents linked from [documentation ownership](../cross-cutting/development/local-development.md#documentation-ownership). An open item is not an implementation decision or a claim that a service, dataset or model is already working.

Time visibility, instrument identity, PriceBar semantics, immutable snapshot publication, initial return/corporate-action treatment, calendar/timezone policy and the frozen course cohort/sector-map policy are defined in [DATA_AND_PROVENANCE](../domains/market-data/provenance.md). Their concrete source coverage and implementation feasibility still need verification.

The course workspace uses local SQLite and immutable artifacts with a local model adapter. The **course-developed LLM** is in scope based on the user-reported October 27, 2026 announcement; its original wording remains unverified under [course-source alignment](scope.md#course-reference-alignment). Qwen3-4B-Instruct is the leading base-model candidate and BIST-Financial-Qwen-7B remains an alternative. These directions do not settle provider quotas, training data rights, available GPUs, model quality or deployment feasibility. See [architecture](../architecture/system.md), [AI/harness policy](../domains/harness/ai-policy.md#22-course-llm-development-and-future-machine-learning) and the [local model roadmap](roadmap.md#local-course-llm-track).

## Course MVP

| ID | Remaining question / required decision | Resolve before |
|---|---|---|
| C1 | What exact experiment period and first-slice subset will be used? Freeze the supplied 30-stock cohort/sector map for that period, record membership-check evidence and any explicit approved peer extensions; how will sparse peer groups limit conclusions? | Reference data and first scenario configuration |
| C2 | Which permitted sources can close scheduled BIST price gaps with verified historical identity, adjustment and volume bases? What exclusions or approved source alternatives are necessary? | Strict price and XU100 comparison acceptance |
| C3 | Which additional authoritative records are needed for exceptional closures and session-close timing outside the supported calendar coverage? | Expanding or certifying the calendar |
| C4 | The [TUPRS source matrix](../domains/market-data/issuer-metrics.md#official-presentation-availability-acquisition-inventory) records eleven periods. Can authoritative records establish first-release file identity, KAP clock semantics, revision histories and comparability? Will the instructor accept official/free alternatives to Fintables, and which source material may be retained or redistributed? | Scenario 4 strict acceptance and course compliance |
| C5 | Which exact macro series and releases are available with usable historical versions, including FX, domestic rates, Fed policy and inflation? | Macro integration |
| C6 | What scenario parameters, horizons, chronological split dates, peer/event-count criteria, uncertainty method and assessment-strength rules will be frozen? No universal statistical threshold is selected. | Each scenario's evaluation; first slice needs its own values |
| C7 | What first strategy rules/variants, sizing, tradability, stop/gap rules, capital limits, costs/slippage and benchmark portfolio assumptions will be used? | Position-based backtests; event-study-only M1 does not require these |
| C9 | Which exact training-ready base-model revision will the group use? First evaluate Qwen3-4B-Instruct; retain BIST-Financial-Qwen-7B as an alternative pending weight format, license/provenance, hardware and baseline checks. What output schema, context limits and model invocation contract can the chosen model actually support? | Model-training baseline and `LLMProvider` implementation |
| C10 | Which five-question demonstration and submission format will the instructor accept for the local Mac app? | Final delivery rehearsal |
| C11 | Which lawful news sources and **instructor-approved** video/segments will be used in the small course ingestion demonstration? How will available transcripts or permitted speech-to-text, video/segment timestamps, speaker/channel identity, extraction failure, deduplication, retention rights and time filtering be handled? Continuous YouTube-channel monitoring is post-course, not an assumed course requirement. | Context ingestion and evidence demonstration |
| C12 | How will source reliability be represented at source/item level, and who may override it? Which claim types/rounding tolerances and evidence-selection criteria are required by each scenario? | Context commitment and explanation verification |
| C13 | Which final human-review actions and notes are needed? How should optional modify/ignore actions map to the settled append-only/linked-run behavior? | Human-review interface |
| C14 | Which fixed questions, snapshots, model versions/settings and scoring rubric will be used for **harness experiments A–E**? How will these results remain distinct from **strategy variants A–E** and the **base-versus-fine-tuned model evaluation**? Which materially used prompts/outputs must be retained for the course appendix under the instructor's rules? | Harness experiment and final report work |
| C15 | Does the instructor require the separate six-stock trading challenge as an additional HARNS deliverable? Its local assignment rules are verified, but inclusion in the integrated project is not established. | Course deliverable freeze; do not replace the 30-stock cohort |
| C16 | Which workspace backup/restore and research-export checks are required for the course handoff? | Release rehearsal and workspace recovery |
| C17 | Which financial-language tasks and training examples are permitted and genuinely useful? Audit proposed Turkish KAP, FinGPT, FinQA and HARNS-authored sources for license, provenance, duplication and label quality; freeze document-/time-aware training, validation and held-out test splits. Do not assume example counts or model-generated labels are verified. | First training dataset and baseline evaluation |
| C18 | Which available GPU environment, trainable model format and SFT/LoRA/QLoRA configuration can complete a reproducible pilot without assuming continuously free compute? Where will versioned adapters/checkpoints and training manifests be stored privately? | First fine-tuning experiment |
| C19 | Obtain the original October 27 announcement: what training, adapter/submission, deployment and instructor-testing procedures are accepted? Does it restrict AI-assisted coding, cloud tools or synthetic training labels? Do not infer a ban or unrestricted permission. Freeze the held-out tasks and metrics in the [model protocol](../domains/harness/model-training-and-evaluation.md); no improvement or course compliance is assumed without evidence. | Policy clarification before dependent training; evaluation and submission protocol before experiments |
| C20 | How will both contributors reproduce the same pinned local inference revision and group adapter, including offline startup, resource limits and repeatable commands? | Group-model demonstration |
| C21 | Independently confirm the user-provided November 30, 2026 deadline, submission time and required submission format. Do not carry forward the old deadline's time without confirmation. | Submission planning and final packaging |

Use the [product checklist](product-checklist.md) to prioritize source, model and delivery questions before their dependent experiments.

Provider availability, data/model licenses, actual historical coverage, storage quotas, GPU access and current instrument/index membership have not been established merely by reading plans or model/dataset cards. Failed feasibility requires an explicit source/scope/configuration decision, not fabricated data or unsupported claims of model improvement.

## Post-MVP

| ID | Deferred question |
|---|---|
| P1 | Personal transactions: manual entry, statement import or later synchronization; how to link multiple actual actions to research without inferring trades from acceptance? |
| P2 | Portfolio/accounting: timing, multiple accounts, cash/cost basis, realized/unrealized performance, FX valuation, exposure and rebalancing analysis |
| P3 | Broker/exchange account integration: supported read-only sources, reconciliation/deduplication and paper-trading sequence; no broker abstraction now |
| P4 | ML: first justified problem, framework, feature/training/model versions and evaluation artifacts after deterministic baselines |
| P5 | Agent framework/runtime: whether it improves orchestration/tracing while retaining HARNS-owned state, permissions and gates |
| P6 | Rich UI/desktop workspace: frontend approach, charts, asset pages and natural-language assistant |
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

Watchlists, funds and other future capabilities remain in the [roadmap backlog](roadmap.md#post-course-capability-backlog); they are not current architecture obligations. The initial course needs real, cited news/speech ingestion where feasible; **continuous monitoring and advanced RAG infrastructure** are separate future capabilities.

## Maintenance

Review this register before dependent work, after contributor/instructor clarification and when a deferred capability becomes active. Once a decision is settled, record it in its authoritative document and remove or rewrite the open item. Follow the accepted [ADR records](../decisions/INDEX.md); this register does not silently supersede their decisions.

HARNS remains the working name. Naming is not an architecture blocker. Review scheduling is maintenance guidance, not a product question.
