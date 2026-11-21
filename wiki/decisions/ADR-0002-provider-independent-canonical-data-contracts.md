# ADR 0002 — Provider-Independent Canonical Data Contracts

**Status:** Accepted

**Decision date:** 2026-10-21

## Context

Provider symbols, formats and market conventions vary. Making them core identities would couple research to one source or to BIST. Historical research also needs explicit information-availability semantics. HARNS chooses canonical contracts to support these boundaries; this does not claim that any provider's coverage has been verified.

## Decision

Use stable internal HARNS identities. An Instrument identifies a venue-specific listing or pair; provider symbols are aliases/mappings, not identities. Preserve room for issuer, venue, currency/asset relationships and symbol changes without a universal instrument hierarchy.

Normalize acquired external data into canonical contracts before analytical use. Provenance, versions and time semantics are mandatory. Market calendars, sessions, classifications and BIST-specific behavior belong in market policies/adapters, outside generic analytical formulas. Distinguish an instrument/market's conceptual capability from usable coverage supplied by the configured provider.

Historical signal inputs must obey the documented visibility policy, including `known_at <= T`. Public-information replay is the course default; HARNS possession replay additionally concerns what HARNS had ingested. Later outcome data must remain isolated from signal generation. Unknown publication timing and revisions follow the authoritative data policy rather than invented timestamps.

## Alternatives Considered

- Provider-native schemas and ticker identities throughout the application: simpler initially, but source-dependent and ambiguous across venues or symbol changes.
- BIST-specific core contracts: convenient for the first market, but embed assumptions unrelated to generic research.
- Ingestion time alone for historical visibility: describes possession, not necessarily public availability.

## Rationale

Stable identities and explicit canonical semantics let research consume comparable inputs without inheriting vendor behavior. The course's historical-validity requirements motivate visibility controls; the identity and adapter design is HARNS's architectural choice.

## Consequences

- Mapping, normalization and validation are explicit responsibilities.
- Missing historical availability or coverage can block affected research.
- Multi-asset capability does not mean every scenario applies to every instrument.
- Full schemas remain in their owning documents; this record does not select providers or resolve coverage questions.

## Links / References

- [Domain terminology and Instrument identity](../architecture/domain-model.md)
- [Canonical data contracts, provenance and visibility policy](../domains/market-data/provenance.md)
- [Module and market-policy boundaries](../architecture/system.md)
- [Unresolved provider and coverage questions](../project/open-questions.md)
