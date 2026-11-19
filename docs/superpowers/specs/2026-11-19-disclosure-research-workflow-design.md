# Stored disclosure reaction workflow

Continue deterministic Scenario 4 using existing ArtifactStore/CompletedRun/replay and
quality-gated price loader. Full verified source timing remains unavailable. The retained
2026 HTML reports 18:24:32 while its official PDF cover reports 18:24:31; neither supplies
a verified timezone. Do not equate display/send/publication times or upgrade eligibility.

## Approach

Strict mode stores a blocked report with no measurements. Explicit descriptive mode may
measure the displayed local timestamp under a caller-declared publication timezone and
market full/half-day close assumptions. These are source-time assumptions, not verified
publication/known times. No copied source dataset, PDF parser dependency, network fetch,
SQL migration or generic workflow framework is added.

Extend DisclosureEvent with optional assumed_available_at. The calculator's default
strict behavior is preserved; descriptive=True permits that separate timestamp for
otherwise ineligible events. Preserve original publication/known/eligibility fields,
record availability_used_at and availability_basis, and reject an assumption preceding
any supplied published/known time. Fixed 28-digit arithmetic remains pinned. The
calculation contract becomes version 2; strict consumers retain blocked behavior.

## Composition

Add application/disclosure_research.py. ReactionAssumptions contains publication_timezone,
full_close and half_close; market clock times are naive, full-day wall times. Market
timezone comes from the pinned calendar. Descriptive mode requires all assumptions;
strict mode rejects assumptions. No default close or publication timezone is invented.

Load schema-1 KAP source-evidence refs, read-verify capture refs, reparse the exact capture
and compare source-evidence structure. Require at least one distinct filing and one
issuer route; supplied stock selection is an explicit unverified issuer binding. Do not
load reported-fact ratios or arbitrary caller-authored eligibility flags. Bound selected
source dates to calendar coverage. Price snapshots must match exactly the configured
stock, index and fixed distinct peers with unique instrument identities.

Reuse load_price_research per selected snapshot. Require compatible currency/basis/
timezone, stock/peer quote-per-share and benchmark index-points. Store source quality,
diagnostics and calendar coverage. Rejected snapshots stay blocked; gaps stay gaps.
Derive the last completed assumed session before loading/validating prices, so an
unfinished cutoff-day bar cannot affect results. Build explicit SessionClose instants
from the scheduled calendar plus declared clocks; this does not certify actual closes.
Strict mode is always blocked while current snapshot/source-time eligibility is false.
Without close clocks, strict price validation stops at the prior scheduled date.
Check cutoff bounds before timezone/date arithmetic and every filing date independently.
Reject repeated/nonexistent local wall times using UTC round trips and both DST folds.

Publish an immutable versioned report with pinned inputs, exact evidence/capture refs,
disclosure metadata, assumptions, stage list, assessment/state and measurements/warnings.
Descriptive analytical state is INVESTIGATE, never a candidate/recommendation. Incomplete
horizons retain no numeric outcome. Existing attempt conflict/idempotence and stored-view
replay apply; retry requires original inputs, replay only the stored report.

## CLI and verification

Add disclosure-reaction with explicit stock/benchmark/peer snapshot IDs, local saved
import manifests, aware as-of, horizons, artifacts and attempt ID. Descriptive mode also
requires --publication-timezone, --full-close and --half-close. Validate bounded manifest
input and fail safely without source paths/content/credentials. Existing replay reads
the stored report without provider/model access. Isolate command composition from other
research commands and preserve their existing reports.

Tests use authored HTML/prices: strict/default preservation, assumption provenance and
selection, all role/semantic gates, corruption, gaps, cutoff intraday/future invariance,
retry/conflict/replay, PostgreSQL reconnect and CLI safe input failures. Run a retained-file
real-data descriptive probe only with explicitly recorded assumptions; it cannot certify
historical data, original vintages, issuer/peer classification or accounting comparability.
