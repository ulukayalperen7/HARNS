# Disclosure price reaction core

## Intent and approach

Implement a pure deterministic Scenario 4 price-reaction calculator. The user authorizes
continued deterministic development before local MLX-LM training and autonomous verified
PR integration. Extend the existing analytics package rather than introducing an event
framework or binding incomplete imported observations directly to research. A full KAP
workflow depends on verified publication, revisions, issuer mappings and price semantics.

Create `analytics/disclosure.py` and authored `tests/test_disclosure.py`; update owning
research/architecture/roadmap/development docs. No new CLI, dependency, database schema,
provider, ratio/EBITDA formula or source eligibility upgrade.

## Inputs and time policy

`SessionClose(session_date, closed_at)` requires a date and aware close instant.
The caller supplies a complete, independently sourced session grid including a baseline;
the scheduled BIST calendar does not certify close times. Session dates and close instants
must both increase. Dates describe the source session, not UTC calendar dates.

`DisclosureEvent(disclosure_id, source_ref, published_at, known_at,
point_in_time_eligible=False)` identifies one source/version. Unknown timestamps or false
eligibility block measurement; known time cannot precede publication. Do not substitute
period end, import time or a guessed timezone. Normalize aware instants to UTC for
comparison, including DST folds. Reject duplicate disclosure IDs; corrections need their
own identities. Public-information replay does not require historical ingestion.

`DisclosureReactionConfig(symbol, benchmark, peers, as_of, horizons=(1,5,20))` pins the
stock, separate benchmark and at least two unique distinct peer symbols. Peer membership
must be supplied with appropriate historical evidence; no horizon-specific replacement.

Anchor each eligible event at the last supplied close at or before known_at. Endpoint 1
is the first supplied close strictly after known_at; endpoint H is H sessions after the
anchor. This maps intraday announcements to the preceding close, after-close disclosures
to that day's close and holidays to the preceding open session. Equality uses that close
as baseline and the next as endpoint 1. No baseline means explicit exclusion. Intraday
windows include pre-release same-day movement; this is descriptive, not an executable
fill policy or causal identification. The input grid must not omit early/exceptional closes.

Only closes completed at or before the aware evaluation as_of may enter a measurement.
Unknown/ineligible/future events and incomplete horizons retain reasons without numeric
results. A missing price anywhere from anchor through endpoint excludes that horizon
for all comparisons. Every fixed peer must be present; missing data cannot silently
shrink the sector. Nonpositive/nonfinite selected prices on visible grid dates are invalid.
Prices and sessions beyond the cutoff do not affect results.

## Measurements and output

`analyze_disclosure_reactions(prices, sessions, disclosures, config)` returns immutable
event records preserving source and time/anchor identity, with one outcome per horizon.
For complete windows return stock/benchmark simple close-to-close returns, median peer
simple return and the two differences (stock minus benchmark and stock minus peer median).
Use a fixed local Decimal precision of 28 with HALF_EVEN rounding, exponent bounds
-999999/999999, capitals 1, clamp 0, clean flags and traps for InvalidOperation,
DivisionByZero and Overflow. No field inherits mutable process defaults. Source references
use the existing clean-text validator. Call these
horizon return differences, not summed daily CAR, fitted market-model residuals or a
causal earnings effect. MacKinlay (1997), Event Studies in Economics and Finance,
distinguishes event windows and normal-return models; this bounded profile does not fit
an estimation model or perform significance testing.

Outputs disclose overlapping events, intraday contamination, peer-median/noninvestable
comparison, no significance/causal/fill claim and external source/session/price gates.
No aggregate improved-versus-deteriorating-quarter grouping exists until comparable
financial changes are available. Imported KAP observations retain false eligibility.
