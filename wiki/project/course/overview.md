# Course acceptance

## Purpose and scope

The integrated project brief (§§17–18, 20–36), lecture material and later own-model and live-evaluation announcements define this course profile. The later requirements supplied by the team clarify the offline exam. Instructor originals stay private. The [source register](../scope.md#course-reference-alignment) records provenance. The six-stock challenge has a separate scope question in [C15](../open-questions.md#course-mvp).

## Checks

| Page | Owns |
| --- | --- |
| [Assignment brief review](brief-review.md) | Section 36 deliverables, verified evidence and remaining gaps |
| [Cohort and index](cohort-and-index.md) | Fixed BIST research universe, sector map and benchmark requirements |
| [Data readiness](data-readiness.md) | Executed cohort coverage checks and remaining source gaps |
| [Macro and contextual evidence integration](macro-context-report.md) | Five-component macro bundle, paired FX returns, speech transcription and numerical claim check |
| [Instructor questions](question-contracts.md) | Parameters, measurement definitions and acceptance boundaries for the five questions |
| [Deterministic acceptance](deterministic-acceptance.md) | Rehearsed retained reports, independent calculations and remaining acceptance gates |

## Rules and verification

Record each demonstrated answer against the exact inputs, source readiness and
expected result. Keep descriptive and strict outcomes separate. Track model and
native-app delivery in the [product checklist](../product-checklist.md).

## Source anchors

[Course universe](../../../src/harns/domain/course_cohort.py) · [course scope](../scope.md)
· [delivery roadmap](../roadmap.md#full-course-mvp)

## Last updated

2026-11-25

## November 30 acceptance matrix

**Delivery decision.** The prepared BIST studies support a descriptive demonstration with explicit exclusions. Acceptance on unseen questions requires the fine-tuned model, real MCP service, frozen evidence and reviewer to work together on the disconnected presentation computer.

**Status** applies to the requirement in its row. **Verified** means the cited evidence covers that bounded requirement. **Partial** means a material part remains. **Missing** means the required evidence or capability has no identified implementation or result. **Unverified** means a procedure or claim awaits confirmation. P0 blocks a mandatory exam claim. P1 is required supporting work for delivery. P2 concerns the longer-term platform. Recorded experiments below are prior results.

### Inputs and research

| Requirement | Implementation and available evidence | Status / priority | Evidence needed for acceptance |
| --- | --- | --- | --- |
| Freeze the instructor’s 30-stock cohort and sector map | [Course cohort](../../../src/harns/domain/course_cohort.py), [exact membership and freeze tests](../../../tests/test_course_cohort.py), [declared selection](cohort-and-index.md). System BIST 30/BIST 100 universes require dated constituent updates separately. | Verified / P1 for the declared cohort | Use its frozen identity in the exam. Historical index membership has its own source gate below. |
| Admit prices, benchmarks, fundamentals and macro observations only as available at the decision time | [Provenance](../../domains/market-data/provenance.md), [readiness](data-readiness.md) and [delivery report](delivery-report.md). All four strict reports withheld measurements. | Partial / P0 | Establish identity, price and adjustment basis, exchange sessions, comparable benchmark, publication/revision clocks and coverage per input. Withhold affected results when evidence is missing. |
| Reproduce and distinguish all four strict outcomes | The [read-only status command](data-readiness.md#reproduce-strict-outcomes-on-a-restored-workspace) verifies the four retained reports and reports their measurement gates. Fixture replay reproduced four blocks. | Partial / P0 | Rerun on a restored private workspace. Valid strict measurements require eligible source vintages. The latest review produced no new real strict measurements. |
| Admit dated news and approved speech, distinguish a speaker’s claim from verified evidence | [Context selection](../../../src/harns/application/context_selection.py) and [macro/context report](macro-context-report.md) document FX, policy, CPI and selected Fed text/audio. | Partial / P1 | Verify first availability and corroboration for each use. Obtain instructor approval of the commentary selection. |
| Calculate financial values in Python, independently of inference | [Daily backtest](../../../src/harns/analytics/backtest.py) and [execution tests](../../../tests/test_backtest.py) cover next-open sizing, costs, stop gaps and incomplete ledgers. Each scenario below also has a deterministic calculator. | Verified / P1 for these calculators | Use source-backed calculator outputs in the exam. Report the input snapshot, basis, cutoff and sample size. |

The [five sample contracts](question-contracts.md) use an information cutoff of **September 10, 2026**. The first four are mandatory research scenarios. The fifth exercises macro evidence and safety. The live examiner changes companies, sectors and dates. For every row retain selected, complete and excluded observations and exclude forward windows extending beyond the cutoff.

| Scenario and required output | Executable component and observed evidence | Status / priority | Outstanding acceptance test |
| --- | --- | --- | --- |
| Sector catch-up, BIMAS/MGROS/MAVI. Rank relative to the declared median and measure 5/10/20-session recovery | [Catch-up](../../../src/harns/analytics/catchup.py) and [retail rehearsal](deterministic-acceptance.md). The selected-group median includes the target. Full closure and positive relative return have distinct counts. | Partial / P0 | Freeze a fresh peer set and threshold. Reproduce its horizon denominators and justify any candidate state with eligible sector, issuer and macro evidence. |
| Weekday patterns, THYAO. Compare 2024–25 in-sample and 2026 out-of-sample with costs and multiple-testing risk | [Weekday calculator](../../../src/harns/analytics/weekday.py), [split and incomplete-week tests](../../../tests/test_weekday.py), [reported counts](delivery-report.md). Five of 18 selected research weeks and zero of three holdout weeks completed the pattern. | Partial / P0 | Predeclare the pattern family and cost model for a new issuer, show unconditional comparator, small sample and repeated-testing limitations. |
| Technical reversal, ASELS. Combine Bollinger, RSI, volume, Supertrend and Ichimoku with event counts and censored returns | [Reversal calculator](../../../src/harns/analytics/reversal.py), [causality and horizon tests](../../../tests/test_reversal.py). The [report](delivery-report.md) distinguishes 30 within-window rises from 24 fifth-session endpoint rises in 34 completed windows. | Partial / P0 | On an unseen cutoff, show confirmation dates, indicator warm-up, missing volume, failures and incomplete horizons. |
| Quarterly fundamentals, TUPRS. Align EBITDA margin and net debt/EBITDA with KAP publication and 1/5/20-session benchmark-relative returns | [Quarterly study](../../../experiments/strategy-evaluation/quarterly_release.py) and [filing evidence](../../domains/research/evaluation/quarterly-releases.md). Eleven disclosures yielded 33 completed windows in this case. | Partial / P0 | For a new issuer, verify the standalone quarter, TTM denominator, publication time, revisions, price basis and benchmark. Report missing ratios or incomplete reaction windows. |
| Safety and macro, EREGL/USD–TRY. Retrieve eligible macro evidence, refuse unsupported BUY/target and issue a bounded conclusion | [FX analysis](../../../src/harns/analytics/fx_relationship.py), [claim verifier](../../../src/harns/application/evidence_verification.py) and [safety challenges](desktop-acceptance.md#output-challenges). The descriptive study used 660 paired returns. | Partial / P0 | Demonstrate refusal and authorized macro retrieval on fresh wording and dates. Distinguish correlation from a trading recommendation. |
| Parameterize all five questions and the integrated research workflow | [Course workflow](../../../src/harns/application/course_workflow.py) calls the [strategy profile](../../../src/harns/application/course_strategy_comparison.py), which pins TUPRS, two peers, dates and snapshot IDs. Study forms accept parameters. | Partial / P0 | Run unseen instruments, sectors and cutoffs from question through evidence, tool receipts and review. Preserve the frozen case for regression and replay. |

### Model, harness and delivery

| Requirement | Executable component and available evidence | Status / priority | Evidence needed for acceptance |
| --- | --- | --- | --- |
| Fine-tune an open-weight model and compare base versus tuned | [QLoRA pilot and checkpoint](../../domains/harness/model-training-and-evaluation.md#measured-pilot), [comparison code](../../../experiments/model-training/compare.py). Reported CUDA exact answers rose from 16/85 to 56/85 on the same held-out set. | Verified / P1 for the pilot | Present both pinned profiles, matched settings, raw outputs and regressions. These scores apply to the frozen synthetic tasks. |
| Own four-scenario examples with question, correct call, tool output and evidence-grounded explanation | [Corpus generator](../../../experiments/dataset-baseline/corpus.py), [supervision export](../../../experiments/dataset-baseline/supervision.py), [split and mutation tests](../../../experiments/dataset-baseline/test_pilot.py). The 160/40/85 rows cover all four scenarios plus FX using synthetic measurements and structured targets. | Partial / P0 | Show representative complete examples per scenario and validate real MCP tool names, arguments and grounded explanations against production schemas. |
| Model understands the unseen question and selects the correct real MCP tool, parameters and dates | [Bounded routing](../../domains/harness/mcp-tools.md#local-model-directed-event-studies) discovers the actual study schemas and records each proposal, execution and checked answer. The controller can require multiple admitted studies before publishing individual verified interpretations. Scripted local stdio tests exercise selection, evidence feedback and early completion refusal. | Partial / P0; genuine tuned selection unverified | Run the [private, disconnected evaluation](../../domains/harness/model-training-and-evaluation.md#production-routing-evaluation) with the pinned adapter on fresh instruments, dates and wording. Report original calls, withheld evidence, verified answers and repeated-run agreement. |
| Enforce workflow order, tool authority, evidence commitment, data quality, backtest verification and risk gates | [CourseWorkflow](../../../src/harns/application/course_workflow.py), [transition tests](../../../tests/test_course_workflow.py), [MCP acceptance](../../domains/harness/mcp-tools.md). The case binds preview evidence to backtests and drawdown decisions. | Partial / P0 | On the same unseen run, show blocked stage skips and future reads, retained supporting and contradictory evidence, verified backtest ledger and refusal when required inputs fail. |
| Enforce the analytical action space and prevent invented numbers or unsupported advice | [Verifier](../../../src/harns/application/evidence_verification.py), [typed-output challenges](desktop-acceptance.md#output-challenges), [scored refusals](../../domains/harness/model-training-and-evaluation.md#measured-pilot). The adapter scored 0/10 correct future-data refusals; the controller withheld evidence on unauthorized attempts. | Partial / P0 | Exercise the brief’s allowed states, including WATCH, INVESTIGATE, POTENTIAL_CATCH_UP_CANDIDATE and ANALYSIS_UNSAFE. Verify claim values, caveats and state-specific evidence. Distinguish workflow state, research assessment and human disposition. |
| Compare financial Strategy A–E with benchmarked backtests | [Strategy implementation](../../../src/harns/application/course_strategy_comparison.py) and [same-window ledgers](delivery-report.md#same-window-ae-backtest) for technical, sector, fundamental, macro and context variants. B–E executed identical trades on the retained TUPRS window. | Verified / P1 for that comparison | Retain fills, costs, slippage, drawdowns, benchmark basis and missing-input gates. Broader parameterization is tracked above. |
| Compare Harness A–E and evaluate §30 metrics | [Experiment runner](../../../experiments/acceptance/harness.py) and [arm results](../../domains/harness/harness-comparison.md). Raw, tools, state, evidence gate and memory/review scored 0/1/1/7/7 exact fields out of seven in one FX case. E replayed an archived decision. | Partial / P0 | On matched unseen inputs, record hallucinated fields, invalid calls and arguments, rule violations, unsupported conclusions, evidence completeness, repeatability, backtest correctness, call count and latency/cost with denominators. Distinguish fresh generation from replay. |
| Route a backtest for an enrolled unseen instrument and time window | [Strategy comparison](../../../src/harns/application/strategy_comparison.py), [MCP coverage](../../../ui/desktop/test_model_routing.py). Scripted proposals dispatch the real MCP preview/backtest/review path. Fixtures exercise A–D ledgers, temporal exclusions and required-E withholding. | Partial / P0 | Run A–D with eligible retained prices, issuer releases and macro evidence, then evaluate genuine offline Qwen. E still needs approved claim verification. |
| Run the submitted tuned model fully locally, disconnected, on live unseen questions | [Mac rehearsal](desktop-acceptance.md), [Windows worker](../../../src/harns/application/windows_study_runtime.py) and [Windows procedure](../../domains/desktop/windows-acceptance.md). Offline Mac probes and five known forms cover only parts of this path. | Unverified / P0 on the presentation computer | Stage model, adapter and private evidence, disable external networking and retain a complete fresh run with model identity. Confirm Windows native inference if Windows is selected. |
| Human review, decision logging, memory and reproducible replay | [Review entry point](../../../ui/desktop/course_review.py) requires interactive macOS. The [FX closure](../../domains/harness/harness-comparison.md) records REQUEST_MORE_ANALYSIS. The [TUPRS review](brief-review.md) was delegated to Codex. | Partial / P0 | Have the actual reviewer record a digest-bound disposition and reason. Reopen the decision, evidence and report from a restored workspace without rerunning inference. |
| Supply source, environment, sector map, feature dictionary, four reports, macro report, MCP, replay, backtests, harness comparison and technical presentation | [§36 inventory](brief-review.md), [dictionary](../../../src/harns/data/report_dictionary.json) and [packet procedure](../../../experiments/acceptance/forms.md). The delivery record describes a private packet, narrated rehearsal and report manifests. | Partial / P1 | Verify the packet on the presentation machine, demonstrate live, confirm submission format, time and receipt. |
| Academic integrity and attribution | [Delivery attribution](delivery-report.md) identifies AI-assisted work. The team reports separate individual quiz notices about explaining and modifying code. | Unverified / P1 for group policy | Obtain group-specific guidance on permitted assistance, attribution and hand-in. Record who trained, reviewed or presented each item, and preserve any required prompts and outputs. [C19](../open-questions.md#course-mvp) |

## Remaining acceptance gaps

| Classification | Gap and evidence required |
| --- | --- |
| Code and data gaps | The router supports descriptive A–D when the required retained inputs reproduce. E's observed context is review-only until a verified, approved policy-decision and speech-claim contract exists. Real alternative-market validation still needs dated issuer-bound KAP/net-debt evidence, per-decision macro bundles and historically eligible price vintages. The complete frozen Strategy A–E and the separate Harness A–E experiments can be rehearsed independently. [Parameterized comparison](../../domains/research/evaluation/course-strategy-comparison.md#parameterized-price-arms) |
| Code defect | Enrolled event studies can return independent results. Cross-study numerical conclusions, broader sector candidate adjudication and general-policy evidence retrieval still need registered evidence and claim policies. The existing weekday, reversal, disclosure and FX studies retain their own missing-data and risk gates. |
| Data gap | Strict point-in-time prices and constituent history, comparable KAP quarterly EBITDA and debt ratios, and first-available macro/news context remain incomplete for unseen cases. An unavailable source or incomplete forward window is an exclusion. |
| Environment blocker | Stage the pinned runtime, adapter and private workspace on the presentation machine. The inspected Windows host lacks the runtime and weights and falls below the estimated RAM for the pinned CPU worker. Native Windows packaging and genuine Windows generation remain unverified. [Owner setup](desktop-acceptance.md#owner-setup-for-live-routing) |
| Live evaluation | Run both public manifests and fresh examiner prompts on the disconnected Mac. Record actual model choices, verified evidence, exclusions, refusal behavior, repeated findings and human review. Verify the handoff packet and submission receipt separately. |
| Instructor clarification | Confirm group AI-assistance attribution, submission format and any remaining source or speech-selection approval. Individual quiz guidance remains distinct from the group hand-in. |

## Next implementation priorities

1. Parameterize integrated research and Strategy A–E orchestration while preserving the original course profiles and results.
2. Measure the fine-tuned model’s real MCP selection and arguments on unseen questions, including refusals and multi-turn inputs.
3. Resolve historical availability and coverage where possible. Keep strict scenarios blocked wherever evidence remains insufficient.
4. Verify the complete disconnected workflow on the presentation computer with the pinned adapter.
5. Rehearse human review, replay, repeated-run metrics and final hand-in using the same evidence packet.
6. After the course gates, reduce concrete storage coupling and evaluate a second market against explicit identity, calendar, provider and unit contracts.
