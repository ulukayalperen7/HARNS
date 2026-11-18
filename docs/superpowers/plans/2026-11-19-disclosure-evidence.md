# KAP Evidence Import Plan

**Goal:** Offline, immutable source-linked financial table evidence without fabricated metrics.
**Spec:** `docs/superpowers/specs/2026-11-19-disclosure-evidence-design.md`.
**Execution:** Native test-first under user's continue authorization.

Create `data/kap.py`, `application/disclosures.py`, `interfaces/disclosures.py`,
`tests/test_kap.py`; modify CLI/tests and data/development/roadmap/operations docs.
No root dependency, SQL, price/calculator or LLM change.

Review focus: nested tables/bilingual labels, empty vs zero, header/ID ambiguity,
unverified timezone/revisions, untrusted scripts and links, artifact integrity/private data.

- [x] Inspect two official filing shapes; document source/API/period limits. Rendered DOM
  is required where raw HTTP contains hidden transport content; importer executes no JS.
- [x] Parser/import tests first; implement bounded parser with explicit unknown time/revision status.
- [x] Immutable import and safe offline CLI; negative/ambiguous input and UTC regressions.
- [x] Two-file rendered-DOM CLI proof; full 302-test PostgreSQL suite, lint/format/types and docs.
- [x] Independent review: two P2 findings fixed through RED/GREEN hidden-ancestor/header tests.
- [x] Clean source/wheel build and exact packaged-module/artifact-exclusion check.
  Installed wheel imports the 2026 rendered file offline with 5 tables/738 rows.
- [x] Publish [PR #9](https://github.com/ulukayalperen7/HARNS/pull/9).

Integration gate: successful checks on the exact PR head before the authorized merge.
