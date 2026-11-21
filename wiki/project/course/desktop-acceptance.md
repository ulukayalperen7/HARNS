# Desktop and release acceptance

## Backup and restore

Use a quiescent research workspace with the retained SQLite database and the
complete immutable artifact directory. Choose a fresh output directory outside the source.

```sh
uv run --locked python experiments/acceptance/restore.py PRIVATE_WORKSPACE NEW_DIRECTORY
```

The runner takes a SQLite backup, copies the artifacts, restores both to a second
directory, checks database integrity and foreign keys and verifies the SHA-256
of every restored artifact against its content-addressed name. On macOS the course
calibration workspace restored 60 snapshots, 498 research runs and 2,493 artifacts.
All five retained model attempts reopened. An [empty-profile installation](../../domains/harness/local-chat.md#empty-profile-macos-installation-check)
downloaded and verified the pinned Python runtime, wheels and model assets on the
existing Mac in 383.41 seconds. The second invocation required no downloads.
The restored research database and the model installation were tested separately.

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

### Classroom rehearsal on 21 November 2026

The production Mac window submitted all five forms in sequence on a fresh copy of
the calibration workspace. The driver refreshed the retained FX catalog before
selecting the registered source. A separate desktop API instance reopened all
five reports with matching rendered bytes and source identities. Each analytical
assessment was `INCONCLUSIVE`. The receipts are in
`t16/classroom-Cg56K9/rehearsal/forms.json` in the private workspace.

The [offline classroom presentation](classroom-notes.md) uses new WKWebView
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
with `ok=true`. Its SHA-256 is
`46ca7d40e9580001e3d394f6f27acd6542a01dc3c6d0107918e9a8815e4bd2c4`.
The [Windows procedure](../../domains/desktop/windows-acceptance.md)
covers the x64 build, offline model provisioning and clean-host test.

## Release gates

A clean workspace on the build Mac exercises packaged startup. A clean-machine
model reinstall, real Windows offline acceptance and macOS Developer ID signing
and notarization require their own evidence. Development signing identities on
the build host do not qualify as Developer ID Application certificates.
