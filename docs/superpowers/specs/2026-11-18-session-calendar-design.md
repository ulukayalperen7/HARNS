# Scheduled equity sessions

## Goal

Count research horizons on independently declared market sessions rather than provider
row availability. Identify half-days, missing scheduled sessions and unexpected labels.
Continue the user's deterministic-first implementation; do not repair prices or grant
historical eligibility solely from a calendar.

## Design

A pure, immutable market-calendar value owns venue, timezone, bounded coverage, full
closures, half-days and source references. A BIST adapter loads manually reviewed facts
from the official 2024–2026 equity holiday tables. Weekdays not closed in those annual
tables are **scheduled** sessions. Exceptional closures, historical session-end times
and publication precision remain explicitly unverified; no bar timestamp is invented.
The three source PDFs are retained locally; only transcribed calendar facts and source
URLs/hashes are packaged as small reference configuration.

Acquisition can validate against an explicitly provided calendar and records the market
venue and exact calendar document with its outcome. Publication pins this metadata.
The catch-up workflow requires a calendar, verifies venue/timezone and bounded coverage,
and uses its complete date sequence, including dates missing from every peer response.
Unexpected dates block measurement. Missing dates stay absent and invalidate affected
windows. Reports store the exact calendar as an immutable artifact and retain coverage
diagnostics. Current source adjustment/publication uncertainty still blocks strict mode.

CLI composition selects the bounded BIST calendar for BIST captures and catch-up studies;
a database-free calendar command displays scheduled sessions and half-days offline.
Stored reports remain immutable and replay needs no recomputation or calendar download.

## Alternatives and boundaries

Provider-label unions cannot reveal a session absent from all peers. General public
holiday libraries lack the exchange-specific half-day and provenance contract. A current
session-hours page cannot prove the hours applied on every historical date. Use the
official annual holiday notices for scheduled dates only and keep those other checks open.

## Acceptance

Literal holiday/half-day fixtures for each supported year; exclusive end dates; refusal
outside source coverage; cross-year horizons; all-peer missing-date regression; unexpected
weekend/holiday blocks; immutable calendar capture/replay; no future-price dependence;
existing tests, real PostgreSQL checks, lint/types/build and offline CLI checks pass.
