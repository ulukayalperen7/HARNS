# Course Cohort and Index Benchmark Implementation Plan

> **For agentic workers:** Independent domain and analytics workers, native integration
> and one fresh whole-branch review. Workers never modify shared application/CLI files.

**Goal:** Exact course peer selection and transparent endpoint/path index comparison.
**Architecture:** Frozen course configuration, pure index analytics, pinned application adapter.
**Tech Stack:** Existing Python/Decimal/ArtifactStore/PriceBar.
**Spec:** docs/superpowers/specs/2026-11-19-course-benchmark-design.md

## Global constraints

No inferred historical membership/classification/aliases, silent sector merging, index
share purchasing, missing-path interpolation, future values or source values in Git.

## Review focus

MAVI/BIMAS groups remain distinct; EREGL peer is only KRDMD. Singleton has no peer.
Index endpoint availability differs from complete path availability. Drawdown includes
initial wealth. Source roles/currency/basis and exact cutoffs stay explicit.

### Task 1: Immutable course selection

**Files:** domain/course_cohort.py, tests/test_course_cohort.py.
**Interfaces:** course_cohort(start,as_of,frozen_at) returns frozen CourseCohort;
peer_codes(symbol), sector_label(symbol), to_dict and digest.
- [x] Authored exact-map/singleton/rejection/freeze tests RED then minimal code GREEN.

### Task 2: Pure index comparison

**Files:** analytics/index_benchmark.py, tests/test_index_benchmark.py.
**Interfaces:** IndexBenchmarkConfig(start,as_of); analyze_index_benchmark(bars,sessions,config)
returns frozen IndexBenchmarkReport with endpoint return/reason, path/drawdown/reason and missing dates.
- [x] Authored endpoint/missing/path/unit/future/arithmetic tests RED then GREEN.

### Task 3: Stored source composition

**Files:** application/course_cohort.py, tests/test_course_cohort_import.py;
application/index_research.py, tests/test_index_research.py; root interfaces/course.py,
interfaces/index.py, interfaces/cli.py, interfaces/research.py and CLI tests/docs.
Storage-bound read validation also touches storage/artifacts.py and tests/test_artifacts.py.
**Interfaces:** publish_course_cohort(cohort,artifacts)->ArtifactRef;
load_course_cohort(ref,artifacts)->CourseCohort;
run_index_comparison(attempt_id,source_run_id,index_snapshot_id,artifacts,repository,
calendar=...,descriptive=False)->CompletedRun.
- [x] Author retained map/replay/source mode/role/period tests RED then GREEN.
- [x] Compose bounded CLI publication/lookup and index summaries after observed RED.
- [x] Actual retained XU100 proof preserves missing dates; strategy outputs unchanged.
- [ ] Full PG/lint/types, clean package, fresh review, CI and authorized merge.

Sector Strategy B entry filtering follows a separate declared rule plan; these primitives
do not certify complete B–E strategies or historical universe selection.
