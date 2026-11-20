# Course selection and index comparison

## Declared course cohort

`domain.course_cohort.course_cohort(start, as_of, frozen_at)` freezes the exact30 course
ticker/sector pairs transcribed in [data provenance](../../domains/market-data/provenance.md#8-universe).
This is a declared study selection, not verified historical BIST100 membership, a BIST30
index, alias history or an official classification service. Historical/PIT flags remain
false. The explicit aware freeze instant is normalized to UTC and can follow the study
period; it establishes no historical publication/availability time.

There are six two-stock groups and18 singletons. EREGL's within-cohort peer is KRDMD.
MAVI's Retail/Apparel label remains distinct from BIMAS/MGROS Retail Trade. TUPRS has no
within-cohort peer; PETKM/SASA are not silently reassigned as its sector. Unknown or
noncanonical tickers fail rather than guessing. A question-supplied extension requires a
separately declared peer selection, not a change to this frozen source map.

```shell
uv run --locked harns course-cohort --start 2024-01-01 --as-of 2026-09-10 \
  --frozen-at 2026-11-19T12:00:00+03:00 --symbol EREGL \
  --artifacts /private/references/research-artifacts
```

This offline command needs no database/network/model. It publishes canonical configuration
bytes and returns the artifact ref, source semantics and optional exact peer lookup.
`publish_course_cohort` checks exact reference/readback integrity. `load_course_cohort`
bounds the document to64 KiB, reads strict JSON and reproduces the exact supported map
read-only. Domain digest matches the shared artifact JSON convention; source Unicode is
preserved semantically. Forged labels, flags, timestamps, fields or schema fail replay.
No instrument UUIDs or verified historical membership are inferred from these tickers.

## Retained strategy/index comparison

`analytics.index_benchmark.analyze_index_benchmark` measures final scheduled close over
first scheduled open minus1. This is a gross descriptive index-price return, not an ETF,
integer-share purchase, executable trading return or certified dividend-inclusive return.
One index identity with compatible currency/basis/timezone/units and an independent
scheduled grid is required. Future input contents are ignored before value validation.
Arithmetic uses fixed28-digit half-even Decimal settings and controlled range failures.

Endpoint and path availability are distinct. Both endpoints can support a return when an
intermediate observation is missing; exact missing dates remain visible and the complete
path/drawdown is unavailable. Missing endpoints leave the return unavailable too. With
a complete path, close/first-open wealth and drawdown include initial wealth1. Gaps are
neither filled nor removed from the schedule.

```shell
uv run --locked harns index-comparison --source-run SMA_RUN_UUID \
  --index-snapshot INDEX_SNAPSHOT_UUID --descriptive \
  --artifacts /private/references/research-artifacts
```

For the course comparison choose an explicit XU100 snapshot. The application labels the
actual selected index symbol. It first reproduces the supported SMA baseline from its
pinned source/config/calendar through read-only artifact/repository adapters. It rejects
forged source reports, mismatched modes/calendars, unsupported workflows and corrupt inputs;
only the final derived comparison saves metadata. Baseline report bytes/trades remain
unchanged. Each full/research/OOS period uses its exact baseline start and cutoff.

Index role, currency/basis/timezone/venue and source-quality gates apply independently.
Strict unverified sources publish no index values. Admitted descriptive endpoints produce
INVESTIGATE even with explicitly incomplete index paths; missing endpoints or blocked
baseline/index give ANALYSIS_UNSAFE. Strategy-net minus gross-index differences retain the
different cost bases. Source eligibility/tradability/corporate actions remain unverified.

The report pins source run/report, stock/index fingerprints/prices and calendar; full index
paths, missing dates and diagnostics stay in artifacts. CLI stdout contains bounded
per-period metrics/counts and refs. Use the SQLite workspace that contains the inputs. No provider/model
call occurs. A private retained XU100 proof preserves two Christmas-date gaps in full/
research windows and a complete OOS path, without altering source strategy outputs.

Local artifact reads reject actual file-size mismatches before loading the body, read at
most the declared size plus a sentinel, and verify size/hash. This enforces caller byte
bounds even when an on-disk object is corrupt or substituted.

Sector Strategy B filters, complete B–E variants, historical cohort/identity verification
and full course risk/harness/model evaluation remain separate required work.
