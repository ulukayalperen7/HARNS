# Reported Financial Facts Plan

**Goal:** Add exact, source-linked monetary observations to the existing local importer.
**Spec:** `docs/superpowers/specs/2026-11-19-reported-financial-facts-design.md`.
**Execution:** Native test-first; verified PR integration authorized.

Create `data/financial_facts.py`, `tests/test_financial_facts.py`; modify
`application/disclosures.py`, existing import/CLI tests and owning data/operations/docs.
No new command, SQL, provider, dependency or financial analytics change.

Review focus: header/value binding, monetary-only profile, locale and unit exactness,
comparative vintage leakage, unknown accounting basis and immutable source linkage.

- [x] Test normalizer against hand-specified source contexts/values; verify RED then implement.
- [x] Integrate a separate linked facts artifact into import-kap with versioned manifest.
- [x] Negative/ambiguous source, numeric precision and lineage regressions.
- [x] Two retained-file CLI proof; full PostgreSQL suite/lint/types/docs.
- [x] Fresh independent review and RED/GREEN dimensional-context fix.
- [x] Clean build and isolated offline installed import.
- [ ] Publish/check/integrate authorized PR.
