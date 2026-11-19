# Controlled retained-scenario reviews

`review-scenario` runs a registered HARNS review recipe over an immutable financial
calculation. It checks the source, reconstructs every stored parameter and reproduces
the calculation using original snapshots/attempt and read-only publication guards.
This is a retained-study review, without downloading data or originating a new calculation.

```sh
harns review-scenario --scenario weekday --source-run SOURCE_RUN_UUID \
  --as-of 2026-09-10 --descriptive --attempt-id REQUEST_UUID \
  --artifacts PRIVATE_ARTIFACT_DIRECTORY

harns inspect-scenario --run-id HARNESS_RUN_UUID --artifacts PRIVATE_ARTIFACT_DIRECTORY
```

The request pins scenario kind, source run, exact cutoff and mode. An identical attempt
reuses its run and winning stage commands; changed inputs conflict. Creation timestamps
and stage attempt IDs are managed internally. Callers cannot supply handlers, gates,
role strings, arbitrary plans or lifecycle jumps.

## Supported contracts

| Scenario | Source workflow/calculation versions | Cutoff |
|---|---|---|
| `catch-up` |5/3 or6/4 with explicit split | Exact session date |
| `weekday` |2/2 | Exact session date |
| `technical-events` |2/2; indicator/trend1 | Exact session date |
| `disclosure-reaction` |1/2,2/2,3/2 or4/3 | Exact aware instant |
| `fx-stock` |1/1 | Exact aware instant |

The requested cutoff must match the retained source, without widening dates or converting
an intraday instant into a date-only claim. Equivalent aware instants compare in UTC.
For disclosure/FX supply `--as-of` with the exact source timestamp and UTC offset.
Omitting `--descriptive` requests strict mode. Each publisher's distinct descriptive mode
is validated. Unsupported contracts fail explicitly; no defaults substitute for missing
or unknown parameters.

Nested technical parameters, catch-up reference/split settings, weekday costs and FX
clocks remain pinned. Disclosure attachments independently reconstruct original issuer
transcriptions and metric packets before rebuilding bindings. Comparison and summary
flags compose without dropping attachments or inventing accounting comparability.
Disclosure inputs are their pinned statement list; no implicit start date is inferred.

## Fixed tools and lifecycle

The trusted application registers these tools with pinned parameters:

1. `reproduce_scenario_source`: verify report, snapshots, original captures/price artifacts
   and exact deterministic reproduction.
2. `check_scenario_quality`: keep original blocking reasons and source mode.
3. `admit_scenario_analysis`: reference already reproduced measurements.
4. `admit_historical_results`: reference the retained event-study evaluation.
5. `assemble_scenario_candidates`: collect bounded source/receipt references.
6. `review_scenario_risk`: retain a conservative descriptive assessment.

FX association omits tool4 and explicitly skips the separate historical-evaluation stage;
it does not imply an executable strategy backtest. Other recipes reference event studies,
without pretending that a new analysis or backtest was executed. Financial reproduction
is a verification operation and may recompute the original deterministic result internally.

A source-quality block stops after tool2. No dependent analysis/candidate admission runs;
the lifecycle records diagnostic artifacts and four explicit blocked skips. Available
descriptive measurements remain INCONCLUSIVE / INVESTIGATE, with original source warnings
and quality diagnostics available in the source report. Historical eligibility stays false.
No strong candidate label or complete sample-question adjudication is inferred.

The lifecycle records source/receipt bindings and stops at HUMAN_REVIEW_PENDING. AI and
claim-generation stages skip because no model is invoked. Registered-template approval
attribution authorizes this bounded review operation, without approving sources or
authenticating a human. Candidate references are not committed evidence.

## Failure, resume and inspection

Malformed kind/mode/cutoff/configuration rejects before session creation. A tool reproduction
or integrity failure records sanitized FAILED diagnostics, without fabricating a financial
assessment. Metadata/storage interruption preserves the last committed prefix for resume;
the program cannot claim a failure was persisted when storage itself is unavailable.
Cancellation stops new dependent steps and retains committed history. A losing concurrent
tool failure cannot downgrade a completed recipe or a previously committed successful
step. An interrupted active prefix can be retried without being falsely finalized; review
returns exit2 until it reaches a completed or cancelled outcome.

Successful inspection verifies both the lifecycle chain and its semantic correspondence
to a freshly reproduced registered tool transcript. A generic lifecycle journal with
different assessment, skip, proof or actor bindings cannot masquerade as a successful
recipe. Inspection uses retained artifacts and does not write lifecycle or financial
records; it can repeat deterministic source verification. Its artifact directory must exist.
Recipe failure views bind the failed receipt and preceding stage proofs to the same
source/configuration. External operational termination can have no recipe transcript.
Failure/cancellation views certify diagnostic/history integrity only, without certifying
source measurements or publishing an analytical conclusion.

Sources and individual capture/price artifacts are bounded16MiB; tool outputs256KiB,
configuration64KiB and transcripts4MiB. Full measurements remain separately addressable
rather than copied into receipts. CLI review exits0 for available descriptive results,
1 for blocked/cancelled and2 for failure/invalid inputs; inspection exits0 for a valid view.

## Executed verification

Fourteen retained real-source cases cover the five sample-question kinds and four
catch-up chronology variants. Seven strict reviews remain quality-blocked; seven
descriptive reviews remain INCONCLUSIVE / INVESTIGATE. All stop at human review with
154 lifecycle events in total. Reopened-store retries preserve the same headers/events;
source report bytes and financial snapshot/run counts remain unchanged. These results
verify control and reproduction, without establishing historical source eligibility.

## Scope

This binds [durable lifecycle control](WORKFLOW_CONTROL.md#durable-lifecycle-foundation)
to retained financial studies in the [HARNS harness plan](HARNS_HARNESS.md).
New financial-request execution, semantic evidence commitment, authenticated review/closure,
the own-model loop and external MCP clients remain separate milestones. Client hooks or
role assertions cannot weaken the controls when those adapters are introduced.
