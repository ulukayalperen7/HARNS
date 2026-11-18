# Scheduled Sessions Implementation Plan

**Goal:** Use pinned, source-backed scheduled sessions in acquisition and catch-up research.
**Spec:** `docs/superpowers/specs/2026-11-18-session-calendar-design.md`
**Execution:** Inline, test-first; independent branch review before publishing.

## Constraints and review focus

- No unverified full/half-day close timestamps or publication times.
- Annual holiday plans do not certify exceptional closures or actual trading.
- Data missing for every peer must not shorten the horizon.
- Preserve strict blocks, rejected responses and immutable completed reports.
- No downloaded source PDF, generated dataset or credential in Git.

## Task 1: Explicit calendar and reviewed BIST reference

Files: `src/harns/domain/calendar.py`, `src/harns/data/bist_calendar.py`,
`src/harns/data/bist_holidays.json`, `tests/test_calendar.py`.

- [x] Write failing literal tests for 2024/2025/2026 dates, half-days, boundaries and
  missing coverage. Implement immutable `MarketCalendar`, sources and bounded sessions.
- [x] Pin manually reviewed annual notice facts/URLs/hashes and validate packaged data.

## Task 2: Acquisition and immutable provenance

Files: `src/harns/application/acquisition.py`, `src/harns/application/snapshots.py`,
`src/harns/application/price_demo.py`, acquisition/snapshot tests.

- [x] Test first, then add optional explicit calendar checks and recorded venue/calendar
  metadata. Capture missing/unexpected scheduled-date diagnostics without filling data.
- [x] Test publication retains the calendar/venue; live rejected MGROS capture also pins it.

## Task 3: Calendar-controlled research and CLI

Files: `src/harns/application/research.py`, `src/harns/interfaces/{cli,research}.py`,
research/PostgreSQL/CLI tests and owning documentation.

- [x] Test first: all-peer gap, unexpected labels, unavailable calendar coverage,
  venue mismatch, cutoff filtering and hash-verified calendar artifact.
- [x] Require the calendar in research, persist coverage evidence and replace provider
  label counting. Compose BIST at the CLI; add offline schedule inspection.
- [x] Run full verification, local captured-data audits and replay demonstrations.
- [x] Independent review; commit, push and open a stacked PR against the research branch.

## Completion evidence

180 tests passed with isolated PostgreSQL integration, including literal date facts,
all-peer missing sessions, venue/unexpected-date blocks and pinned calendar provenance.
Ruff lint/format, strict uncached mypy and source/wheel builds passed. The installed
wheel's calendar command runs offline outside the repository. Independent review found
no actionable issues and verified the three PDF hashes/date transcriptions.

Local source audit: 673 scheduled sessions, all 31 source label sets match, 22 responses
contain null OHLC. Live strict retail research blocks; the explicit two-stock descriptive
run produces 32 events and identical retry/replay. These results do not certify strict
historical eligibility. Review: https://github.com/ulukayalperen7/HARNS/pull/3, stacked
on PR #2. Remote CI status is checked separately.
