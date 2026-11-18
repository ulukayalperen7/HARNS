# Explicit missing-OHLC quarantine

## Evidence and intent

Bounded long/short Yahoo queries and the raw chart endpoint contain the same null OHLC
sessions. No independently permitted replacement source/basis is established. Keep the
strict acquisition path and original rejected snapshots. Add an explicit transformation
for useful descriptive research over valid windows, without filling prices or hiding gaps.

## Design

Only a snapshot rejected specifically for missing OHLC is eligible for quarantine.
Read and hash-verify its raw capture, reconstruct its exact request/source semantics,
and require archived expected quote currency and venue. Normalize each row with the
existing parser. Exclude only rows whose required OHLC fields are missing. Preserve
their source row index, date and reason. Malformed labels, duplicate/unordered labels,
other parse failures or invalid remaining data reject the transformation. At least one
valid bar and at least one quarantined row are required.

Validate the remaining bars against the exact request, expected currency, units and
explicit scheduled calendar. Publish a new snapshot with the unchanged raw artifact,
canonical valid prices, parent snapshot ID, policy/version and exclusions/counts.
The source snapshot is immutable and retains its rejection. Retrying the same attempt
is idempotent. No network acquisition, heuristic repair, interpolation or provider merge
is part of this transformation.

The CLI requires explicit `quarantine <snapshot-id>`. Ordinary capture remains strict.
Catch-up exposes the derivation and quarantine warning, retains missing scheduled dates,
and excludes affected windows. Strict historical analysis stays blocked by unresolved
publication/adjustment semantics. Descriptive output remains INVESTIGATE/INCONCLUSIVE.

## Scope and acceptance

Small hand-specified fixtures prove quarantine counts/lineage, missing versus malformed
prices, duplicate labels, negative remaining prices, currency mismatch, all-null sources,
accepted-source refusal, artifact integrity and no invented bars. A live MGROS derivative
must preserve the April 9 gap. Three-stock descriptive research must report that gap
and replay identically, while strict research remains blocked. Existing suite, PostgreSQL,
lint/types and package checks pass. Source feasibility evidence is documented with primary
links; no downloaded market data is committed and no source permission is assumed.
