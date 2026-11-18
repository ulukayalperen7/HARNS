# Deterministic price research

**Status:** Local snapshot publication and a price-only catch-up event study are implemented.
Strict historical eligibility, shared artifact hosting, reference-data persistence and
the complete four-scenario system remain incomplete.

This document owns commands and operational limits for this slice. Architecture,
financial/time semantics and research assessment values remain owned by ARCHITECTURE,
DATA_AND_PROVENANCE, RESEARCH_AND_BACKTESTING and DOMAIN_MODEL.

## Prerequisites

Run `uv sync --locked` with the required uv version. PostgreSQL 17 is used in CI;
local integration checks also run against PostgreSQL 17. Use a dedicated development
database and an artifact directory outside Git. Supply `HARNS_DATABASE_URL` through
the shell environment; HARNS does not automatically load `.env` files. Use TLS and
appropriately restricted credentials for any remote server. No managed server or shared
bucket is provisioned by these commands.

`LocalArtifacts` is a local/test adapter. Both metadata **and** referenced artifact bytes
must be available to replay. A shared PostgreSQL URL with files on one laptop is not a
shared artifact deployment. No absolute artifact path is published in metadata.

## Commands

```shell
# Set HARNS_DATABASE_URL to your dedicated PostgreSQL connection before these commands.
uv run --locked harns storage-init

uv run --locked harns capture BIMAS.IS --start 2024-01-01 --end 2026-09-11 --artifacts artifacts/research
uv run --locked harns capture MGROS.IS --start 2024-01-01 --end 2026-09-11 --artifacts artifacts/research
uv run --locked harns capture MAVI.IS --start 2024-01-01 --end 2026-09-11 --artifacts artifacts/research

# Substitute the returned immutable snapshot IDs. Rejected captures also get IDs.
uv run --locked harns catch-up --snapshot <BIMAS_ID> --snapshot <MGROS_ID> --snapshot <MAVI_ID> --start 2024-01-01 --as-of 2026-09-10 --artifacts artifacts/research

uv run --locked harns replay <RUN_ID> --artifacts artifacts/research
```

End dates are exclusive. `--as-of` is inclusive. The snapshot choices constitute an
**explicit research peer group**, not an automatic revision of the course sector map.
Current CLI selections are disposable unverified instrument bindings; authoritative
historical identity needs separate reference integration. Do not combine multiple
snapshots of the same listing as if they were independent peers.

`capture` returns 0 for accepted prices, 1 for an archived rejection, and 2 for an
operational failure. A source failure without capture bytes cannot publish a snapshot.
It does not create a fake empty dataset. Failed and selected response captures are
preserved where available, with provider parameters and dated diagnostics.

`catch-up` returns 1 for a stored ANALYSIS_UNSAFE report, 0 for a descriptive report,
and 2 for an operational/input failure. A blocked research result has a run ID and can
be replayed; it is distinct from a crashed operation. Database error strings are not
printed because they may contain connection secrets.

## Strict and descriptive modes

Strict mode is the default. Current acquisition has no verified session close,
publication availability or historical adjustment policy, so **all current Yahoo
snapshots are ineligible for strict historical research**, even if acquisition succeeds.
The stored report records the block and does not execute analytics.

`--descriptive` explicitly allows latest-vintage, price-only measurement. It cannot
bypass a rejected capture or incompatible price semantics. It uses the union of
provider date labels as an **unverified** session grid and reports that limitation.
A missing intermediate bar invalidates the affected signal/outcome window; no
forward-filling, row dropping or shortening of horizons is performed. A date omitted
by every provider response cannot be detected without an independent calendar.

A deliberately selected usable subset may be measured descriptively, but its results
are not the complete retail scenario. Never silently remove MGROS or another failed
instrument to make the requested group pass. Price-only output is INCONCLUSIVE /
INVESTIGATE, with no candidate recommendation, causal claim or investment advice.

## Calculations and reproducibility

The configuration records lookback (default 20 labels), forward horizons (5/10/20),
lag threshold (0.05 return fraction) and minimum peer return (strictly above zero).
These are declared pilot parameters, not statistically established universal rules.
The threshold is a **fraction**: 0.05 means five percentage points.

For each target, calculate its lookback price return and the median return of the
other selected peers, then rank their difference. Historical events require a gap
at least as negative as the threshold and positive configured peer strength.
For each horizon, report target forward return minus the peers' median forward return.
Positive values count as outperformance; nonpositive values count as false positives
for that definition. Full closure of the initial gap is measured separately by comparing
target and peer cumulative returns from the original lookback anchor.

Keep all selected events and per-horizon incomplete reasons. Means, medians and hit
rates use only completed valid outcomes. Suppress later same-target signals through
the first event's longest configured horizon; preserve suppression and exclusion counts.
Arithmetic uses a fixed 28-digit Decimal context. No unseen forward outcome changes
event selection. No instrument-specific formula or LLM is involved.

This is a descriptive **event study**, not an executable trading backtest. A peer
median is not an investable portfolio. Benchmark portfolios, fills, sizing, transaction
costs, uncertainty estimates, OOS partitions, fundamental/macro corroboration and
strong-label criteria remain required before the full course scenario is complete.

Each run pins snapshot IDs, parameters, calculation/workflow versions, quality reasons
and an immutable JSON report. Current provider metadata can contain prices/news after
the analysis cutoff: retain it in archival metadata, but exclude it from research-report
evidence. Snapshot provenance and diagnostics remain linked without copying those facts.

`--attempt-id <UUID>` makes a research retry return the matching completed run; changed
inputs/configuration with that ID fail. A new attempt gets a new run identity. Calling
`capture` deliberately acquires a new snapshot, even if its content can be deduplicated.

`replay` displays the stored report, without fetching prices or invoking the calculation.
It verifies the report's hash/size and fails if the report is missing/corrupt. Stored-view
replay can succeed when price inputs are unavailable; recomputation requires their exact
artifacts. Neither operation silently replaces a snapshot from Yahoo.

## Storage protocol and tests

Application protocols own snapshot/run metadata and artifact references. The PostgreSQL
adapter applies two packaged, checksummed SQL migrations in a schema-scoped advisory-lock
transaction. Concurrent matching publication attempts return one snapshot identity;
conflicting attempts fail. Database triggers prevent updates/deletes of published rows.
Run records and their foreign-key input references commit together.

Artifacts use SHA-256 keys, temporary uploads, exclusive atomic links and read verification.
POSIX publication syncs file and directory entries. Publication never overwrites an
existing artifact; a mismatched existing file is an error. A failure before metadata
commit can leave an unreferenced artifact. Automatic garbage collection is not implemented;
do not delete objects referenced by published snapshots or runs.

```shell
uv run --locked pytest -q
# Set HARNS_TEST_DATABASE_URL to an isolated PostgreSQL database for integration tests.
uv run --locked pytest -q tests/test_postgres.py
```

Integration fixtures create and remove uniquely named schemas, not databases or shared
application schemas. The Ubuntu PostgreSQL CI job executes them; ordinary environments
without HARNS_TEST_DATABASE_URL explicitly skip those tests. Unit/contract tests include
corrupt/missing artifacts, interrupted uploads, rejected capture preservation, hand-checked
returns, incomplete windows, overlap, precision isolation, future-bar invariance, quality
blocks, secret-safe CLI failures and replay. These checks do not certify source data.

## Source readiness

The 18 November 2026 local demonstration captures BIMAS and MAVI with 673 bars each
for the supplied period. MGROS is archived as rejected for missing OHLC on 9 April 2024.
Strict mode blocks the three-stock group; descriptive mode also blocks that group because
it contains a rejected capture. An explicitly chosen two-stock subset exercises measurement
and replay with its limitations. This is not a substitute for the instructor's full group.

The missing day is an official half-day session, not a full holiday. Source repair,
official calendars/half-days, corporate-action factors and historical identity/publication
verification remain the next data work. The slice does not claim Phase 4 or course completion.
