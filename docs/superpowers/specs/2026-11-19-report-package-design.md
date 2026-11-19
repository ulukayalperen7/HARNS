# Inspectable deterministic research report package

Build a bounded stored-view package, not a new financial calculation/harness workflow.
Read pinned completed-run reports from the repository and verify run identity, report
hash/size, supported workflow/version and exact snapshot IDs. Exporting a preserved report
is distinct from recomputing it or certifying its financial/source truth (ADR0006).

Input index<=64KiB: schema_version="1", cohort_ref, scenario_runs [{scenario:1..4,run_id}],
performance_runs [run_id] (at most4). Unique roles and run IDs; zero to4 scenarios allowed
with explicit missing-role diagnostics, not fabricated results. Cohort read-only loader
reproduces the exact fixed30-member selection. Supported roles: catch-upv3, weekdayv1,
technical_cataloguev1, disclosure reactionv1/v2/v3. Performance metricsv1 only. Bound each
source report16MiB before read. No provider/model call, source writes or recomputation.

Preserve full original report refs plus static English Markdown views of their parameters,
assessment, limitations and selected measurement tables. Tables: catch-up ranking/outcome
summaries, weekday conditional/unconditional summaries, technical family/cohort/period/
horizon summaries, disclosure per-horizon reaction outcomes. No guessed numbers/units or
causal/advice labels. Escape Markdown table content. Source rows remain recoverable from
the original immutable JSON; views are explicitly selected columns, not replacements.
Each view<=2MiB, package manifest<=2MiB, aggregate exported artifacts<=80MiB.

Report declared target-symbol coverage separately from all snapshot-input symbol coverage.
Case1 treats the explicit compared stocks as targets; cases2/3 use symbol; case4 uses
parameters.symbol (benchmark/peers are inputs only). Exact .IS suffix normalization is
a descriptive match, not historical identity verification. List unmatched and missing
cohort members. A stock counted as a peer does not become an analyzed target.

Manifest pins cohort/index/run/report/view refs, snapshot IDs/symbols, each source cutoff,
source assessment/mode, missing scenarios and target/input coverage. Keep false historical
eligibility and course_complete=False even when four views exist. Source report warnings
and blocked/null results remain visible. No complete-course/source-comparability claim.
Risk reports retain their conventions; no ranking/aggregation across incompatible units
or annualizers. A readable index links the fixed four slots and optional metric reports.

Publication returns a CompletedRun with union of source snapshot IDs and manifest artifact.
Retry/view replay reuse existing immutable repository semantics. CLI report-package accepts
index/artifacts/attempt-id and optional output directory. Directory export verifies ALL
files before writing, uses fixed filenames, rejects conflicting existing files, and reuses
identical exports without overwriting them. No raw datasets/news/captions included.
Files: application/report_package.py, interfaces/report_package.py, interfaces/research.py,
interfaces/cli.py, tests/test_report_package.py, tests/test_postgres.py and relevant docs,
including a source-grounded docs/DATA_DICTIONARY.md. Harness and LLM remain deferred.
