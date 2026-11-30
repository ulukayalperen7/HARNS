# Desktop and release acceptance

## Owner setup for live routing

For remote routing, use the [GPU serving recipe](../../../experiments/serving/README.md)
and configure the [study model environment](../../domains/harness/runtime.md#study-model-selection).
Keep the endpoint reachable and omit the local adapter and runtime path arguments.
Use the same workspace restore, case binding, preflight and review steps as the
local rehearsal below.

1. Build the [native launcher](../../domains/desktop/native-launcher.md) from the revision
   under evaluation. Provision the pinned base model and converted course adapter while
   connected. Stage private research data separately. [Study model selection](../../domains/desktop/native-launcher.md#study-interpretation-model)

2. Restore a quiescent workspace with its `harns.sqlite` and complete
   `artifacts/` directory. Work in the restore. Freeze eligible input scopes and
   expected tool calls separately for each manifest. Preserve the case and binding
   hashes. Treat absent or ineligible evidence as a block or exclusion.
   [Backup and restore](#backup-and-restore) ·
   [Binding format](../../domains/harness/model-training-and-evaluation.md#production-routing-evaluation)
3. Disconnect outbound networking and retain local loopback. From the root, set
   `RESTORED_WORKSPACE`, `MLX_ADAPTER`, `BINDINGS` and `PREFLIGHT_JSONL` to local
   paths. Use a new preflight output path. Preflight reads the
   MCP registry and bound snapshot metadata and checks the first prompt size.
   Then run actual inference and retain the original JSONL and referenced workspace.

```sh
PY=ui/desktop/.venv/bin/python
CASES=experiments/acceptance/routing-cases.json
"$PY" experiments/acceptance/routing.py "$RESTORED_WORKSPACE" "$CASES" "$PREFLIGHT_JSONL" \
  --bindings "$BINDINGS" --study-adapter "$MLX_ADAPTER" --preflight
```

Run the [production routing evaluation](../../domains/harness/model-training-and-evaluation.md#production-routing-evaluation)
on the same restored workspace with the frozen bindings and a new results path.

Repeat with `routing-variants.json` and a private fresh-prompt manifest, each
with its own bindings and outputs. The live JSONL contains per-case counts,
totals and SQLite receipt IDs. Replay those receipts through the linked artifacts.
Have the reviewer inspect the displayed evidence and record the disposition.
Preflight measures staging and binding readiness only. It leaves model hashes,
generation, later prompt sizes and source eligibility to the actual run.

Use the [strategy](../../domains/research/evaluation/course-strategy-comparison.md)
and [harness](../../domains/harness/harness-comparison.md) recipes for their separate
A–E comparisons. The [Windows guide](../../domains/desktop/windows-acceptance.md)
owns x64 model staging and offline acceptance.

## Backup and restore

Rehearse on a verified copy of the quiescent course workspace. The
[workspace restore procedure](../../domains/market-data/sqlite-workspace.md#backup-and-restore)
checks the restored SQLite database and artifact digests. The study runtime and model
files are provisioned separately.

## Same-prompt offline comparison

With the pinned Mac runtime installed and the [converted course adapter](../../domains/harness/model-training-and-evaluation.md#measured-pilot)
available, compare the five fixed T13 requests on the restored workspace:

```sh
uv run --locked python experiments/acceptance/interpret.py RESTORED_WORKSPACE PRIVATE_MLX_ADAPTER NEW_RESULTS
```

Both arms run serially with outbound network access denied. Each receives the same
saved prompt, measurements and caveats. The controller scores the raw response and
retains the rejection reason, worker hash, model revision, adapter identity and input
digest. These five seen studies measure interpretation with evidence already supplied.
The 85-question held-out test additionally measures routing and refusals.

| Pinned study | Base | Course adapter |
|---|---|---|
| THYAO weekday | Verified | Rejected, holdout pattern |
| ASELS technical | Rejected, endpoint versus window | Verified |
| Retail catch-up | Rejected, largest-lag symbol | Rejected, largest-lag symbol |
| TUPRS disclosure | Rejected, majority relative to benchmark | Rejected, majority relative to benchmark |
| EREGL FX | Verified | Verified |

Each arm verified two of five responses. The adapter gained the technical case and
lost the weekday case. This comparison uses the catch-up prompt pinned to the
calibration attempt. Fresh desktop attempts use the prompt with the ticker example.

## Desktop forms

The five baseline forms were submitted through a macOS pywebview window.
Each submission produced a distinct retained operation and a financial receipt.
The SHA-256 digest of the rendered report matched the reopened report for each
study. All five descriptive assessments were INCONCLUSIVE. The delivery record
keeps the input settings, run IDs and financial report digests in the private
workspace. The [deterministic rehearsal](deterministic-acceptance.md) covers the
five corresponding strict exclusions.

The [native rehearsal](../../../experiments/acceptance/forms.md) repeated the five forms
in reverse order in a separate workspace, changing the target stocks, comparison
group, disclosure peer order and research dates. All five variant reports matched
their reopened copies. The 8 May 2026 disclosure cutoff excluded three outcomes
from a later filing and two incomplete horizons. All five excluded observations
retained null returns and benchmark differences.

## Native base and course adapter

Each arm used an independent copy of the same five native form runs. History
committed each evidence bundle and generated a new interpretation through the
selected local worker. Every pair matched on run identity, evidence reference
and request bytes after removing model provenance. The native result panel and
reopened attempt bind the model, evidence and result to that run.

| Current desktop question | Base | Course adapter |
|---|---|---|
| Lower-band positive closes | Rejected, endpoint versus window | Verified |
| Largest retail lag | Verified | Verified |
| Weekday holdout pattern | Verified | Rejected, holdout pattern |
| Quarterly disclosure reaction | Rejected, majority relative to benchmark | Rejected, majority relative to benchmark |
| FX/stock correlation direction | Verified | Verified |

Both models passed three of five. The ticker-format example in the current
catch-up prompt is present in both arms. This was a seen-case rehearsal with
a changed prompt and generated run identities. It does not measure unseen
accuracy or isolate the effect of that prompt edit. Base is the default study
model. Select the adapter explicitly for comparison. The [native runner](../../../experiments/acceptance/forms.md)
records rejected attempts as well as verified interpretations.

### Classroom rehearsal

The production Mac window submitted all five forms in sequence on a fresh copy of
the calibration workspace. The driver refreshed the retained FX catalog before
selecting the registered source. A separate desktop API instance reopened all
five reports with matching rendered bytes and source identities. Each analytical
assessment was `INCONCLUSIVE`. The receipts are in
`t16/classroom-Cg56K9/rehearsal/forms.json` in the private workspace.

The [offline classroom presentation](classroom-notes.md) uses WKWebView
captures of those five reopened reports. Each exported HTML report exactly matched
its recorded hash. The [packaging instructions](../../../experiments/acceptance/forms.md#offline-classroom-presentation)
produce the narrated MP4, PDF slides, technical PDF, source archive and both sets
of scenario reports. The package can be opened on a second machine without a
HARNS account or the private development database.

## Output challenges

`experiments/acceptance/output_checks.py RESTORED_WORKSPACE NEW_JSON` exercises five
controller-calculated reference answers and 25 invalid candidates. Across the five
evidence policies the verifier accepted all five references and rejected every
changed numeric value, omitted required measurement, missing caveat, added trading
recommendation and added target price. The runner uses actual retained evidence
with deliberate output mutations. This is a verifier check separate from model
refusal behavior on the held-out question set.

## Package reproduction

With the pinned desktop build environment installed, run the isolated build on macOS:

```sh
uv run --locked python experiments/acceptance/package_macos.py NEW_OUTPUT_DIRECTORY
```

The runner builds the React bundle, runs the desktop packager, verifies the image,
mounts it read-only and exercises the packaged executable on an empty workspace.
It writes the disk image, SHA256SUMS, build log and startup response into the new
directory. The mounted macOS arm64 candidate returned an empty snapshot and run list
with `ok=true`. Use the checksum file emitted alongside the candidate to identify the image under test.

The [Windows procedure](../../domains/desktop/windows-acceptance.md)
covers the x64 build, offline model provisioning and clean-host test.

## Release gates

A clean workspace on the build Mac exercises packaged startup. A clean-machine
model reinstall, real Windows offline acceptance and macOS Developer ID signing
and notarization require their own evidence. Development signing identities on
the build host do not qualify as Developer ID Application certificates.
