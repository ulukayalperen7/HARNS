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

Normal execution stops at HUMAN_REVIEW_PENDING with BLOCKED_BY_DATA_QUALITY or
INCONCLUSIVE. AI/claim-generation stages are explicit skips. No model, committed evidence,
authenticated human review or source approval is supplied. The financial publisher's
internal `CLOSED` stage describes its calculation record, not harness human closure.

Completed inspection reproduces the financial source and every registered stage proof
without publishing artifacts, financial records or lifecycle events. Incomplete and
operationally terminated views certify lifecycle integrity only and have no completed
analytical conclusion.

## Executed proof

Two new THYAO studies use retained sample-question inputs with12.5bps per-side cost:
strict remains blocked, descriptive remains INCONCLUSIVE / INVESTIGATE. They retain22
lifecycle events. Reopened-store retries preserve history and financial records; snapshot
counts remain unchanged. The standalone HTML is checked for escaping and inspected in
a browser. This verifies the local execution path, not full-course readiness.

Other scenarios, new data acquisition, desktop interaction, the local-model loop and
external coding-agent connections remain separate deliverables.

## Registered descriptive evidence

`select-weekday-evidence --run-id HARNESS_RUN_UUID --artifacts PRIVATE_ARTIFACT_DIRECTORY`
commits policy `weekday_descriptive_measurement:1` to the existing local workspace.
`inspect-weekday-evidence` with the same arguments independently reloads and
reproduces the saved study before checking the committed artifact. Both require a
completed, unblocked descriptive weekday lifecycle. No symbol-specific rules apply.
The shared study evidence commands and desktop bridge use the same policy and add
[local interpretation, review and closure](../../harness/ai-policy.md#registered-weekday-measurement-evidence).

The policy retains every summary measurement in both IS/OOS periods, including
positive/nonpositive endpoints, full-pattern matches/failures, cost sensitivity,
unconditional baselines and incomplete counts. Each row binds to the financial
report digest, snapshot IDs, retained calendar and exact JSON locator. Nonzero
positive endpoints and full-pattern matches are supporting observations; nonzero
nonpositive endpoints and full-pattern failures are contradicting observations.
Other fields and zero counts remain context. Endpoint positivity alone does not
establish successive positive Thursday and Friday closes.

Export the returned `bundle.proposal` JSON to a local file and run
`verify-weekday-claims --run-id HARNESS_RUN_UUID --proposal LOCAL_JSON_FILE
--artifacts PRIVATE_ARTIFACT_DIRECTORY`. Verification requires the exact registered
measurements, roles, opposing categories, source bindings, cutoff, warnings,
exclusions and source-quality context. Exit codes are 0 for verified/available,
1 for a rejected proposal or absent binding, and 2 for invalid/blocked inputs or
storage errors. Use the global `--database` argument to select an isolated workspace.

The Python API is `WeekdayStudyEvidence`; it uses the policy-keyed evidence store
without modifying financial reports or lifecycle state. Selection and exact-claim
verification do not certify source timing, statistical stability, adequacy, human
approval or an AI explanation. Local model interpretation and review/closure for
this additional policy remain separate work.
