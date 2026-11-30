# HARNS — AI and Harness

The harness owns state transitions, evidence admission, interpretation verification
and human review. The model can request a permitted operation. Python owns the
measurements and checks the response against the committed evidence.
[Runtime boundaries](runtime.md) · [Tool surface](mcp-tools.md#tool-surface)

## 5. Harness State Machine

Three independent axes must remain separate:

| Axis | Owner and meaning |
|---|---|
| Run lifecycle | This section: operational progress/termination |
| Research assessment | [DOMAIN_MODEL §37](../../architecture/domain-model.md#37-final-research-status): measured support, contradiction, uncertainty or data block |
| Human review/disposition | [Human Review](#19-human-review): a person's response to the result |

Reference normal lifecycle:

```text
CREATED
  -> QUESTION_VALIDATED
  -> PLAN_APPROVED
  -> DATA_ACQUIRED
  -> DATA_QUALITY_CHECKED
  -> ANALYSIS_EXECUTED
  -> HISTORICAL_EVALUATION_EXECUTED
  -> EVIDENCE_ASSEMBLED
  -> RISK_REVIEWED
  -> AI_EXPLANATION_GENERATED
  -> CLAIMS_VERIFIED
  -> HUMAN_REVIEW_PENDING
  -> CLOSED
```

`FAILED` and `CANCELLED` are terminal operational states, reachable from active stages under the rules below. Research `INCONCLUSIVE` and human `REJECT` are not lifecycle states.

Each recipe declares its required stages. The journal records omitted stages with
their skip reasons. Source-quality blocks prevent dependent work. Retrying an
unchanged operation reuses its retained identity. The course strategy workflow
has its own ordered stage receipts. [Workflow control](workflow-control.md) ·
[Course workflow](mcp-tools.md#course-mcp-and-state-machine-coverage)

## 11. Agent Output Contracts

Each study policy specifies the measurements, required caveats and conclusion the
model must return. Verification binds the response to the approved evidence for
that run. A rejected response leaves the measured assessment intact.
[Interpretation and verification](../../../src/harns/application/study_interpretation.py)

## 12. Evidence Model

[DOMAIN_MODEL](../../architecture/domain-model.md#canonical-terminology) owns Observed Context and Committed Evidence definitions, along with [EvidenceItem](../../architecture/domain-model.md#29-evidence-item) and [EvidenceBundle](../../architecture/domain-model.md#30-evidence-bundle).

The evidence service assembles candidates from deterministic results and verified context. The harness applies a versioned selection policy to commit evidence for an identified hypothesis/claim. Agents may propose selections, but cannot hide required contradictory findings or approve unsupported facts.

Record selection policy/version, selector, time and inclusion/exclusion rationale. The observed context remains inspectable; final factual/numerical claims require approved committed evidence. A source quote may establish that a speaker made a claim; it does not establish the financial claim's truth.

Structured evidence carries value, unit and period where applicable, plus source/artifact references and a locator into the relevant output. Material contradictory evidence must not be intentionally omitted because it weakens the conclusion.

Retrieved news and speech document what a source said. Admission retains provenance,
cutoff and approval status. Only the selected evidence can support a verified claim.
[Context selection](../market-data/context-ingestion.md)

## 14. Claim Verification

After AI generation and before accepting the explanation, deterministic verification checks the claims that can be verified:

- referenced evidence exists, is committed for the run and matches the claim/hypothesis;
- numerical values, units, rounding tolerance, period and sample counts match approved artifacts;
- source/snapshot/benchmark/universe references resolve to the recorded versions;
- required caveats and material contradictions remain represented;
- temporal eligibility was established by the underlying data/research gates.

A verifier does not infer truth from fluent prose or claim to validate every interpretation. Unsupported numerical/provenance claims prevent publication. A bounded regeneration can create a new output attempt with verification records; persistent failure leaves the measured result intact and produces a diagnostic/manual-review outcome without an approved AI explanation.

`CLAIMS_VERIFIED` records successful verification. When AI is legitimately omitted, its generation/verification stages are recorded as not applicable; data/evidence gates still apply.

### Registered FX-stock measurement evidence

History can commit the registered descriptive FX-stock evidence from a verified
completed lifecycle. The policy binds supporting and contradicting quadrant counts,
the available correlation and its limits to the exact report, stock snapshot, FX
context, analysis interval and clock assumptions. Observed news and speech remain
separate. A strict blocked report cannot commit measurement evidence.

```sh
uv run --locked harns commit-study-evidence --run-id LIFECYCLE_UUID
uv run --locked harns inspect-study-evidence --run-id LIFECYCLE_UUID
uv run --locked harns verify-study-claims --run-id LIFECYCLE_UUID --proposal claims.json
```

The commit and inspect responses include an exact structured proposal suitable for
checking the contract. Verification rejects changed claims, evidence identities,
values, units, dates, source references, measurement locators and omitted required
caveats or opposing evidence. Reads reproduce the financial report and compare the
saved evidence reference with the derived bundle. The original measured assessment
and lifecycle history retain their identities.

### Registered weekday measurement evidence

The same commands and desktop bridge actions commit the registered descriptive weekday
evidence from a verified completed lifecycle. The policy keeps every summary field of
both the discovery and holdout periods. Nonzero `full_pattern_matches` and `positive`
endpoint counts are supporting evidence. Nonzero `full_pattern_failures` and
`nonpositive` endpoint counts are contradicting evidence. Zero counts remain context,
as do all other summary fields. The report warnings, exclusions, selection, outcome
and cost policy are required context.
Verification requires the complete committed bundle. Strict blocked weekday runs cannot
commit evidence. A review closure keeps the run reproducible, so its evidence and
interpretation remain readable after closing.

### Registered technical measurement evidence

The shared CLI and desktop bridge actions commit the lower Bollinger touch evidence
from a reproduced descriptive technical study. The template selects completed-session
lows at or below the calculated lower band for any instrument. It requires the
1/3/5/10-session horizons and keeps the full-period all-events, high-volume,
confirmed RSI trough with high volume, and bearish Supertrend below the displayed
cloud cohorts. Other configured horizons, split summaries and event records remain
available in the bound report.

Each cohort and horizon retains its exact summary, including positive endpoint
counts, return statistics, completed and incomplete windows with unavailable-outcome
reasons, unknown conditions and the small-sample flag. Supporting rows record
positive within-window counts. Contradicting rows record nonpositive endpoints.
Rows retain zero counts, the completed-window denominator, financial run and snapshot
IDs, the report reference and an exact JSON Pointer. The bundle also pins the
indicator settings, unavailable-feature day counts covering warm-up, and report
and measurement warnings. The event records retain RSI pivot and confirmation
timing. Strict or blocked runs cannot commit this evidence.

The claim proposal binds the whole bundle by digest and requires every evidence
ID, the exact approved counts and the warning indexes. The compact proposal avoids
duplicating report summaries and provenance in the 64 KiB evidence artifact.
The interpretation supplies 67 integers to keep exact copying practical for the
4B local model and fit the 16 KiB request limit. It sends completed, incomplete,
positive within-window and positive endpoint counts per cohort and horizon, plus
one unknown-condition count per conditioned cohort since that count is horizon
independent. Completed minus the corresponding positive count gives the failures
for either outcome definition. Return decimals and small-sample flags remain in
the evidence. Required caveat indexes follow the combined warning lists in
first-occurrence order.

### Registered disclosure reaction evidence

The same commands and desktop bridge actions commit policy
`disclosure_reaction_descriptive_measurement:1` from a verified completed descriptive
[disclosure reaction](../research/commands.md#controlled-disclosure-studies) lifecycle of
any issuer. Strict or blocked runs cannot commit evidence.

- Windows start at each filing's availability time, not at the reporting period end. In
  descriptive mode that time and the session close clocks are explicit assumptions.
- One summary-level row covers each 1, 5 and 20-session measurement: event, completed
  and incomplete counts, every exclusion reason count, and positive and nonpositive counts
  plus mean and median for the stock return and its differences from the benchmark and
  the declared peer median. Nonpositive counts are `completed` minus the positive count
  and name that derivation; other rows point to their exact report field. Each row binds
  the financial run, report, snapshot IDs and a digest of the pinned disclosure references.
- Positive counts support and nonpositive counts contradict the descriptive
  positive-reaction hypothesis. Incomplete and excluded windows are censored context and
  never count as nonpositive outcomes.
- Required caveats are the report and measurement warnings followed by the assumed
  publication timezone and full and half close clocks. Context keeps each filing's
  availability basis, time and anchor session.
- Issuer EBITDA margin and leverage are outside this price-reaction policy and recorded
  as omitted with the reason, including when unverified issuer evidence is attached.
  The bundle makes no causal earnings or price claim.

The committed bundle is itself the exact proposal. Verification rejects any changed or
missing row, so omitting the nonpositive side fails. Bundles above 64 KiB fail closed.

### Registered catch-up measurement evidence

The same CLI and desktop bridge actions commit the registered evidence for a
reproduced, completed descriptive catch-up analysis. The bundle pins the 20-session
ranking gaps to the declared median reference. `selected_group` includes the target
and `other_peers` excludes it. Each row retains its period, session lookback or
horizon, sample count, role, financial run, report artifact, snapshots and exact
report locator. Gaps are exact return fractions (0.01 is one percentage point).
Each ranking row describes one observed lookback window.

For each symbol and 5/10/20-session horizon, the bundle keeps completed and
incomplete counts, closed and unclosed gaps, and positive and nonpositive relative
returns. Outcome counts use completed windows as their sample; the availability
counts use all selected windows. Positive relative return and full gap closure
measure distinct outcomes. Nonclosure concerns completed selected events and
supplies no population false-positive rate. Missing fundamental and macro evidence
leaves candidate and temporary or structural classification unresolved.

Verification binds the exact measurement map, reference and required context to
the bundle ID. The ID covers each row's provenance, role and locator. Split reports
retain the two periods separately when the complete summary bundle fits the 64 KiB
commit limit. Any study over that limit retains its reproducible report. Strict and
blocked runs cannot commit evidence. Authenticated review closure preserves read
access to the committed bundle and interpretation.

The 4B model receives the latest period's ranking gaps and six counts per horizon
for up to three symbols. The selection follows ranking order, then symbol order
when ranking is unavailable. Split studies use the out-of-sample period for the
model request. This provides all six counts for each of the three retail symbols
(57 values with a complete ranking) and caps the map at 62 values for groups of up
to eight. The request limit is 16 KiB. The answer copies counts as JSON integers,
gaps as exact strings and the integer indices of all report and measurement
warnings, deduplicated in report-first order.

Catch-up interpretation (`catchup-study-largest-lag/2`) illustrates extracting the exact
symbol and exchange suffix from a measurement key. Replay binds the original
prompt version and bytes of each recorded attempt. The controller requires
`largest_lag_symbol` to be the symbol with the smallest strictly negative gap,
breaking ties by symbol order. It is JSON `null` when no negative gap is available.

### Study interpretation and replay

The local CLI and desktop bridge accept an explicitly committed descriptive FX-stock,
weekday, lower-band technical, disclosure reaction or catch-up bundle. Desktop History
offers the action for each of them. The selected study runtime receives the approved measurements and required caveat
indexes. Each attempt pins its model profile and output schema.
[macOS setup](../../project/course/desktop-acceptance.md#owner-setup-for-live-routing) ·
[Windows study runtime](../desktop/windows-acceptance.md) ·
[Remote study runtime](runtime.md#study-model-selection)

In History, open the run and commit its study evidence. **Generate interpretation**
starts a model attempt. The evidence panel shows the latest attempt and its saved
outcome across app restarts. **Refresh status** checks that record without inference.

```sh
uv run --locked harns interpret-study-evidence --run-id LIFECYCLE_UUID --attempt-id ATTEMPT_UUID
uv run --locked harns inspect-study-interpretation --run-id LIFECYCLE_UUID --attempt-id ATTEMPT_UUID
```

Successful verification requires each registered measurement, exact decimal
strings, every required caveat index and a policy conclusion derived from the
measurements. For FX-stock the direction agrees with the measured coefficient, and an
absent correlation yields an explicit unavailable result. For weekday studies
(`weekday-study-holdout/1`) `holdout_pattern` is `unavailable` without a completed
holdout week, `observed` when a holdout week matched the full pattern and
`not_observed` otherwise. For technical studies (`technical-study-endpoint-vs-window/1`),
`endpoint_vs_window` uses the all-events cohort across the four course horizons.
It is `unavailable` when none has a completed window, `within_window_more` when
any completed horizon has a higher within-window positive count than endpoint
positive count, and `equal` when every horizon with completed windows has equal
counts. The comparison uses each horizon individually. Integers stay numbers
and fractions stay exact strings where supplied.
For disclosure reactions (`disclosure-reaction-benchmark-majority/1`) the model copies
only the integer counts, at most 48 values; means and medians stay in the committed
bundle because exact 28-digit strings are a copying risk for a 4B model. Of the horizons
with completed windows, `majority_above_benchmark` is `all_horizons` when each has more
positive than nonpositive benchmark differences, `no_horizon` when none has, and
`some_horizons` otherwise; it is `unavailable` without a completed window. The published
structure contains the verified conclusion, a bounded summary and the verification
reference. Altered
values, missing caveats, unsupported fields and truncated generation are retained
as rejected outcomes. Strict source eligibility and the measured assessment remain
as recorded.

HARNS reserves the attempt before model execution and appends one outcome. The
request pins the evidence artifact, runtime-specific model profile, prompt,
schema and settings. The response artifact preserves the model text and finish
reason in the worker envelope. Replay validates the saved response and its evidence
without calling the runtime. Repeating the same attempt ID replays that attempt. A reservation
without an outcome remains unresolved and repeats of its ID do not dispatch it.
Supply a known UUID when an attempt must be recoverable after interruption.
Each attempt records its evidence policy and replays only against that policy.
Free-form chat text has no verified study status.

---

## 17. Memory

Temporal memory retrieves measurements under their original cutoff. Episodic memory
identifies the closed request, interpretation and review. Procedural memory exposes
the pinned workflow, rules and settings. Each uses the closure's possession cutoff.
[Recall views](#recall-measurements-decisions-and-methods)

## 18. Decision Log and Replay

The log preserves pinned snapshots, publication/availability metadata, scenario/strategy/tool/configuration versions, approved inputs, tool outputs, observed and committed evidence, gates, assessment, original AI response and human reviews.

Three operations have different guarantees:

| Operation | Contract |
|---|---|
| VIEW REPLAY | Show exactly the stored historical artifacts/results and associated review history. No refetch or model call. Missing artifacts are reported. |
| DETERMINISTIC RECOMPUTE | Re-run calculations with the original snapshots, parameters, versions and environment where available. Store a separate recomputation record and compare outputs; unavailable versions/dependencies limit the guarantee. |
| NEW AI REINTERPRETATION | Ask a current model to interpret historical approved evidence. Store a new linked interpretation; this does not reproduce the historical AI answer. |

Store original approved AI input and output, provider/model, relevant model settings, prompt/schema versions and verification results. For a fine-tuned model, also reference the exact base model and adapter/checkpoint version. Version names alone are insufficient to recover an original response.

Current models may contain hindsight knowledge. Even with time-filtered evidence, new reinterpretation is not equivalent to original-time reasoning and cannot establish historical predictive skill. Later outcome evidence must remain separate from original-time inputs.

Neither recomputation nor reinterpretation rewrites a completed run. Re-fetching produces a new snapshot, not a replacement input for the old result.

---

## 19. Human Review

A reviewer records disposition and reason/notes separately from the measured assessment. Human rejection cannot rewrite the assessment.

In macOS History, the reviewer selects a disposition and adds a note beneath a
verified descriptive FX-stock interpretation. History and the desktop bridge apply the same
review and closure contract to verified weekday, technical, disclosure reaction and
catch-up interpretations. The native host requests device-owner authentication and
records the active macOS account. Each review pins
the exact interpretation outcome and, when present, the review it supersedes.
Authentication cancellation leaves the review history intact. Up to 20 of the newest reviews
are inspectable in History without authentication or inference.

The review surface appends a disposition independently of the measured assessment.
For a pending descriptive FX-stock, weekday, technical, disclosure reaction or catch-up
run, the reviewer can explicitly close the run using its latest verified review. The macOS
account recorded on that review
authenticates the closure. SQLite checks the latest review and lifecycle revision
in the transaction that writes the closing event and updates the run header.
The event pins a copy of the closing review. Later review notes and dispositions
append to the history.

The local application and desktop bridge can prepare a linked FX-stock follow-up
from a verified closed run whose closing review requests `REQUEST_MORE_ANALYSIS`.
The caller supplies a fresh submission identity and an explicitly changed complete
FX-stock request. The operation retains the parent run, closing review and exact
closure artifact in its immutable origin; dispatch and stored inspection reverify
the link. The existing financial contract validates the child inputs and creates
an independent run. Unchanged inputs, other closing dispositions, substituted
review identities and damaged parent evidence fail closed. Later appended reviews
do not replace the closing review pinned by the child. Preparation uses the
closing review's retained authorization and does not record a new disposition;
external tools receive no additional permission.

History offers the linked follow-up referral for the exact closing review when it
is present in the bounded review history. The referral opens the existing FX form
with no retained source, start, close-clock or pair-threshold selection; the user
explicitly selects the child inputs. Its parent run/review remains visible, and
cancelling the link or choosing another study mode clears the referral. The normal
immutable submission, dispatch and History recovery controls retain the parent
closure references. Stored operation details expose those references alongside
the child request. Referrals do not load parent defaults or widen source eligibility.

The supported dispositions are `ACCEPT`, `REJECT` and `REQUEST_MORE_ANALYSIS`.
Saving a disposition and closing the review are separate operations.
[Review service](../../../src/harns/application/study_review.py)

## 20. Outcome Evaluation

**AI Research Outcome Evaluation** is distinct from course-critical [Strategy Backtesting](../research/methodology.md#16-backtest-purpose). It may be a small optional prototype or post-course capability; it is not a second required simulation engine.

Preserve the original assessment, evidence/snapshot references, model/prompt versions and assessment time. If an explicit outcome hypothesis is made, freeze its target, horizon in trading sessions, observation/benchmark basis, success criterion and any stated probability **before** observing the outcome. Record the absence of a prediction explicitly; a narrative, WATCH/HOLD label or reversal-candidate assessment must not be retroactively converted into a directional forecast.

Later evaluations append records referencing the original assessment/hypothesis, outcome snapshots and scoring version; corrections do not overwrite earlier assessments or evaluations. Unmatured or unavailable outcomes remain pending or unscorable with reasons. Without an explicit prediction, evaluate evidence fidelity and research usefulness rather than price-direction accuracy. Correctness, calibration where probabilities exist, observed returns and strategy profitability are separate measures.

The conceptual record is owned by [DOMAIN_MODEL](../../architecture/domain-model.md#38-outcome-evaluation); future horizons, scoring and scheduling remain in [P14](../../project/open-questions.md#post-mvp). These safeguards do not imply that outcome evaluation is implemented.

---

## 22. Course LLM Development and Future Machine Learning

The course model interprets admitted evidence under the same financial gates as
the base model. Training inputs, checkpoint identity, measured results and live
routing requirements belong to [model training and evaluation](model-training-and-evaluation.md).

## 23. LLM Provider Abstraction

Study interpretation pins the selected runtime profile, prompt, settings and
response. An unavailable runtime or rejected output leaves the study's
financial result intact. Local chat uses a separate conversational interface.
[Study runtime](runtime.md#study-model-selection) · [Chat](local-chat.md)

## 28. Course Harness Experiments

The [harness comparison](harness-comparison.md) holds the model and question fixed
while varying the available tools, state, evidence and review. The weaker controls
are isolated experiment configurations. The [model evaluation](model-training-and-evaluation.md)
compares base and tuned weights.

### Closed study episode possession replay

`list-study-episodes` discovers retained closed episodes of every study policy with
a registered evidence policy, using the same aware cutoff as individual replay:

```sh
uv run --locked harns --database /path/to/harns.sqlite list-study-episodes \
  --as-of 2026-11-20T18:00:00+03:00 --limit 10
```

The catalog sorts candidate closures across those policies in one ordering, newest
first, breaking timestamp ties by run identity. It verifies each candidate before
returning its run ID, closing time, closure receipt, measured assessment and pinned
disposition. Unavailable candidates
are counted separately without returning their identifiers. Use `next_offset`
with the same filters, cutoff and limit for the next candidate page.

To find studies on a particular instrument, pass its ticker (for example,
`--symbol EREGL` or `--symbol EREGL.IS`). The search matches any price
snapshot in the verified study configuration, including peers and benchmarks.
The optional `--closed-since` and required `--as-of` timestamps form an inclusive
closure interval. Both require a UTC offset. `--policy` accepts the retained
lifecycle name such as `fx_stock_analysis`. A symbol search scans up to 50
candidates per call. An empty page can have a continuation when more candidates
remain. Changing filter inputs starts a new search at offset zero.

`replay-study-episode` is a read-only local CLI view of one authenticated, closed
study with a registered evidence policy. Supply an aware cutoff explicitly:

```sh
uv run --locked harns --database /path/to/harns.sqlite replay-study-episode \
  --run-id LIFECYCLE_UUID --as-of 2026-11-20T18:00:00+03:00
```

The versioned `closed-episode-possession/1` visibility policy requires closure at
or before the cutoff. Closure anchors the retained configuration, source/result,
evidence, verified model attempt and exact closing human review. It checks the
append-only lifecycle and closure receipt, reuses the deterministic study and
evidence inspectors registered for the run's policy, and revalidates the stored
model response using its pinned request profile. It neither loads a model nor creates an attempt, review or migration.
SQLite read-only access can create transient WAL/shared-memory sidecars; research
records and immutable artifacts are not written.

A cutoff before closure returns `unsafe_to_answer` without study, review, model or
event content. The command deliberately withholds partial pre-closure episodes:
interpretation result reservations do not record a result completion timestamp.
It reads the closing attempt and review by identity, never the latest attempt or
review, so subsequent interpretations and dispositions cannot enter this view.

Missing, altered or unsupported retained artifacts/policies yield an explicit
`unsafe_to_answer`, without substituting current sources or a new model answer.
The installed deterministic verifier must support the pinned policy and schema;
this command does not retain or execute historical code environments. The pinned
model profile can be replayed without the current model installation.

#### Recall measurements, decisions and methods

The optional `--memory` argument to `replay-study-episode` selects a view of
the same verified closure. Each view identifies the run, cutoff, closure
receipt, measurement date or instant, measured assessment, evidence binding and
pinned instrument/snapshot identities.

| View | Retained content |
|---|---|
| `temporal` | Observations with their original measurement periods, units, support or contradiction, source references, assumptions and caveats |
| `episodic` | Submitted request, financial run/report reference, verified interpretation, result digest and exact human disposition at closure |
| `procedural` | Versioned workflow and rules, actual transition sequence including skipped stages, actors by role, study parameters, evidence selection rationale, interpretation instructions, settings and model identity |

For example, list eligible EREGL studies at a given cutoff and then recall the
method of a returned run:

```sh
uv run --locked harns --database /path/to/harns.sqlite list-study-episodes \
  --symbol EREGL --policy fx_stock_analysis --as-of 2026-11-21T00:00:00+03:00
uv run --locked harns --database /path/to/harns.sqlite replay-study-episode \
  --run-id LIFECYCLE_UUID --as-of 2026-11-21T00:00:00+03:00 --memory procedural
```

Closure establishes local possession. Descriptive results retain
`point_in_time_eligible=false`. Measurement time and closure time have distinct
meanings. Partial pre-closure knowledge, subsequent outcomes, and execution of
historical code environments are outside this recorded-possession contract.
