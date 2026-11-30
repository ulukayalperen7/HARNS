# Run a controlled weekday analysis

This local product slice takes an existing immutable daily-price snapshot, starts a
new analysis under HARNS lifecycle controls, and exports a standalone Turkish report.
It requires an initialized SQLite workspace and the retained artifact directory; it never fetches
new prices or calls a model.

```sh
harns analyze-weekday --snapshot SNAPSHOT_UUID \
  --start 2024-01-01 --split 2026-01-01 --as-of 2026-09-10 \
  --per-side-cost-bps 12.5 --descriptive --attempt-id REQUEST_UUID \
  --artifacts PRIVATE_ARTIFACT_DIRECTORY --output weekday-report.html

harns inspect-weekday --run-id HARNESS_RUN_UUID \
  --artifacts PRIVATE_ARTIFACT_DIRECTORY --output verified-report.html
```

Use a real snapshot/request UUID. Save the request UUID before starting and reuse it
with identical arguments after an interruption. Changed parameters require a new
request UUID. Standard output is a JSON view containing the harness `run`, the published
financial `source_run`, the reproduced `result` and verification scope. The HTML is a
presentation of those verified values, with separate IS/OOS, cost sensitivity and
incomplete-window diagnostics. Open the file in a browser; no server is required.

The artifact directory and output parent directory must exist. Export creates a new
file and refuses to overwrite an existing path. An export failure does not undo a
completed analysis: use `inspect-weekday` with a new output path. Export paths do not
change financial request identity.

Exit codes:0 for a completed available descriptive analysis;1 for a completed quality
block or cancellation;2 for invalid input, operational error or an incomplete lifecycle.
Available does not mean historically eligible or statistically established.

## What the controls do

The recipe pins the entire snapshot manifest, calendar identity, request and policy.
Source captures/price artifacts are integrity checked and bounded16MiB; configuration
is bounded64KiB. Typed dates and Decimal costs retain the existing calculation rules.
The fixed weekday pattern is Monday–Wednesday declining closes, with Thursday/Friday
outcomes; this command does not accept arbitrary pattern code.

The lifecycle exists before financial publication. Validation, registered-template
approval, retained-data admission and quality are recorded before dependent analysis.
Strict unverified source eligibility remains blocked. Descriptive mode preserves its
limitations; it cannot produce a strong investment conclusion. Blocked requests publish
a diagnostic result without executing dependent analytics.

Research and lifecycle attempts are independently derived from the operation identity.
Lost acknowledgment after financial commit can repeat pure calculation while reusing
one matching retained result. Already acknowledged analysis uses its retained reference.
Storage errors preserve a resumable prefix; the program does not claim a persisted
failure when metadata storage is unavailable. Cancellation stops subsequent scheduling;
an already in-flight financial commit can remain retained without completing the
cancelled workflow. This is not exactly-once execution of arbitrary external effects.

Study origination stops at `HUMAN_REVIEW_PENDING` and records omitted model stages.
A source-quality block carries `BLOCKED_BY_DATA_QUALITY`. An available descriptive
study carries `INCONCLUSIVE` and can proceed to the separate evidence and review
operations. `result.stages` records the financial calculation history and includes
`CLOSED` even for a blocked study. To verify authenticated human closure, check that
`run.state` is `CLOSED` and inspect the closing review receipt pinned by the lifecycle
event. [Human review](../../harness/ai-policy.md#19-human-review)

Completed inspection reproduces the financial source and every registered stage proof
without publishing artifacts, financial records or lifecycle events. Incomplete and
operationally terminated views certify lifecycle integrity only and have no completed
analytical conclusion.

[Deterministic rehearsal](../../../project/course/deterministic-acceptance.md#five-question-rehearsal)
records the observed weekday outcomes for the frozen course inputs.

## Registered descriptive evidence

`select-weekday-evidence --run-id HARNESS_RUN_UUID --artifacts PRIVATE_ARTIFACT_DIRECTORY`
commits policy `weekday_descriptive_measurement:1` to the existing local workspace.
`inspect-weekday-evidence` with the same arguments independently reloads and
reproduces the saved study before checking the committed artifact. Both require a
completed, unblocked descriptive weekday lifecycle. No symbol-specific rules apply.
The shared study evidence commands and desktop bridge use the same policy and add
[local interpretation, review and closure](../../harness/ai-policy.md#registered-weekday-measurement-evidence).

The [weekday evidence policy](../../harness/ai-policy.md#registered-weekday-measurement-evidence)
owns measurement selection, opposing evidence and verification requirements.

Export the returned `bundle.proposal` JSON to a local file and run
`verify-weekday-claims --run-id HARNESS_RUN_UUID --proposal LOCAL_JSON_FILE
--artifacts PRIVATE_ARTIFACT_DIRECTORY`. Verification requires the exact registered
measurements, roles, opposing categories, source bindings, cutoff, warnings,
exclusions and source-quality context. Exit codes are 0 for verified/available,
1 for a rejected proposal or absent binding, and 2 for invalid/blocked inputs or
storage errors. Use the global `--database` argument to select an isolated workspace.

Evidence selection preserves the source assessment. Eligible studies can proceed
to [verified interpretation and authenticated review](../../harness/ai-policy.md#19-human-review).
