# Stored research report package

`report-package` preserves readable views of completed deterministic studies alongside
their exact original JSON artifacts. It is **stored-view replay**, not deterministic
financial recomputation, verified source approval or an AI explanation. Artifact hashes
prove byte consistency. They do not prove that financial inputs or claims are true.

The bounded index declares a frozen course-cohort artifact, zero to4 unique scenario
roles and up to4 performance runs:

```json
{
  "schema_version": "1",
  "cohort_ref": {"key": "SHA256", "digest": "SHA256", "size": 1234},
  "scenario_runs": [{"scenario": 1, "run_id": "RUN_UUID"}],
  "performance_runs": []
}
```

These are placeholders for the exact existing artifact reference/run identity, not
values accepted by the parser. Role1 accepts catch-upv3/v4/v5/v6, role2 weekdayv1/v2, role3 the
22-family technical cataloguev1/v2, and role4 disclosure reactionsv1/v2/v3/v4. Performance
views accept the separate reproduced-strategy-metricsv1 report. Unsupported roles,
versions, duplicate runs or mismatched snapshot/run references fail explicitly.

```shell
uv run --locked harns report-package --index /private/research/report-index.json \
  --artifacts /private/research/package-artifacts \
  --output-dir /private/research/course-report
```

Uses the local SQLite workspace. Exit0 means the package was produced, including incomplete
packages with explicit diagnostics; it never means a scenario/course/financial claim
was approved. Exit2 reports sanitized invalid input/storage failures.

## Contents and limits

- README.md links each supplied view and original JSON, requested/source dates,
  source-window alignment and declared chronological split dates.
- manifest.json pins the input index, cohort, original run/report refs, Markdown refs,
  snapshot identities, source modes/assessments and missing slots.
- index.json preserves the exact supplied package bindings, not a reconstructed index.
- cohort.json preserves the exact30-member declared selection and unverified historical
  identity/membership/classification flags. data_dictionary.json explains units/nulls.
- scenario_1..4.md present fixed selected columns for rankings/forward outcomes,
  weekday conditional/unconditional summaries, technical families/cohorts/sample splits
  and disclosure per-horizon price reactions. Original JSON retains every source field.
- Technical views expose unknown-condition counts, the source's small-sample flag and
  nominal endpoint intervals. These intervals do not certify independent trials.
- Optional performance_N views retain their own annualization/reference conventions;
  no cross-convention aggregation, portfolio or best-strategy ranking is invented.

Input index<=64KiB; each original report<=16MiB before read; each view/manifest<=2MiB;
aggregate export<=80MiB, checked before completed-run publication. No raw input datasets,
news captures, captions or weights are distributed by this command.

Target-symbol coverage differs from all-input coverage. Comparison peers and benchmarks
do not become scenario targets. Matching a declared alias (including exact .IS removal)
does not certify historical identity. Missing targets and unmatched aliases stay listed.
Bounds describe source-request windows, not proof of complete data within those windows.
Date/aware-instant cutoffs must lie within the declared BIST study dates; naive disclosure
cutoffs are rejected. Earlier/later sources are not silently relabeled.

Package rendering2 preserves each declared split from partitioned catch-up/weekday/technical parameters or
the performance out-of-sample start. Sources without a declared split remain unspecified;
unpartitioned catch-up and disclosure reports do not acquire one. The manifest's split_alignment lists
participants and distinguishes no declaration, one declaration, matching dates and differing
dates. It is separate from start/cutoff window_alignment. Matching dates establish neither
equal coverage nor an untouched holdout. Inspected chronological OOS outcomes cannot supply
fresh held-out validation; repeated export establishes reproducibility only.
Catch-up6 views preserve both period blocks and their nominal intervals, without pooling
counts or recomputing source measurements. Other accepted catch-up source contracts retain
their own tables and reference definitions.
Disclosure4 views additionally preserve the source's horizon-summary table: completed and
excluded counts/reasons, strictly positive counts and mean/median return differences.
These descriptive summaries do not identify comparable fundamental improvements or
establish independent observations or causality. Disclosure1/2/3 views retain their tables.

Even four supplied views retain course_complete=False and false point-in-time eligibility.
Missing/blocked outcomes remain unavailable, not zero. Price reactions alone do not
establish complete/comparable quarterly EBITDA and leverage changes or causality.

## Export/retry

Identical attempts reuse immutable run metadata. Export rebuilds the view assembly
read-only against pinned source reports and verifies the manifest before writing. It
uses the retained package rendering1 or2; new publications select2. A new rendering uses
a fresh attempt rather than replacing a completed package. Input index schema1 and the
packaged data dictionary remain fixed. Rendering1 exports preserve their exact bytes. It
does not recompute the original financial study. Fixed filenames cannot be replaced
with caller-controlled paths. All objects and existing-file conflicts are checked
before writing; conflicting files and symlinks fail. An identical export preserves
existing files. Source datasets, changed calculation environments and later model
interpretations require their own provenance/recomputation procedures.

## T16 course exports

The course delivery has separate `strict/` and `descriptive/` directories under
`t16/course-delivery/final-reports/` in the private workspace. Each contains four scenario views, four
A–D performance views, the pinned source JSON for each view, cohort, dictionary,
index, README and manifest (21 files). The four scenario roles are retail catch-up,
weekday pattern, technical events and disclosure reaction. The fifth FX-stock question
belongs to the five-question acceptance exercise.

Reproduce the packages from a calibration workspace and their exported selections:

```sh
python experiments/acceptance/reports.py CALIBRATION_WORKSPACE REPORTS_DIRECTORY OUTPUT_DIRECTORY
```

The runner copies the SQLite database with its backup API and copies the artifacts to
a temporary workspace. It reruns each financial scenario and performance source through
its own verifier before building the package. Export then verifies the stored view
assembly. Reusing the exports as both selection and output directories checks the
existing files for byte equality.

Each package pins its dictionary for export. Reusing an attempt within the same rendering version and with the same input reproduces the pinned bytes. A fresh attempt captures the installed dictionary. A different index under an existing attempt produces a publication conflict.

| Private package set | Strict manifest SHA-256 | Descriptive manifest SHA-256 |
|---|---|---|
| `t16/course-delivery/final-reports` (164 dictionary entries) | `5bd6ac41331bdd147307e18136db63ac61383aa9a1dd094a5f4714b12b70eb1e` | `48d5dfa395c8bd84f1f099bd46db09a2c6abe8c635270b759e4a7bc556fc5fb3` |
| `t16/reports` (24 dictionary entries) | `ef8925d8516b11b6914d39d810e878e41db093361f49a81ba16ecb314510be2e` | `02b786a4b2a674ea1bc4855e739ce325af8f39e17b180607677b6bcb441639ec` |

Each of the four exports reproduced its manifest and all 21 files byte for byte using an isolated database and artifact copy. The [macro and contextual evidence report](../../project/course/macro-context-report.md) is the accompanying fifth research report.
All four strict scenario files withheld measurements. Each descriptive scenario file
contained its reproduced measurements. C and D retain the recorded data-quality blocks.
