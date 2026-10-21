# ADR 0003 — Local Storage and Immutable Dataset Publication

**Status:** Accepted

**Decision date:** 2026-10-21

## Context

The initial local/single-user system needs searchable metadata, analytical datasets and traceable source captures. Research must not consume incomplete writes or silently revised inputs. The course allows lightweight persistence; this particular storage combination is a HARNS decision, not an instructor requirement.

## Decision

Use SQLite for metadata, Parquet for analytical/time-series artifacts, and immutable raw artifacts or accurately labeled source captures. A normalized artifact must not be represented as original source data.

Follow acquisition -> raw artifact/source capture -> normalization -> canonical data -> quality validation -> immutable analytical artifact -> metadata/hash computation -> DatasetSnapshot manifest publication. Only successfully published, validated snapshots are eligible for research.

A snapshot ID is immutable and its manifest identifies provenance, versions, hashes, coverage and schema metadata. Refetching creates a new snapshot; existing runs retain their original references. Retries of the same publication must not create duplicate committed publication. Failed/incomplete writes remain unavailable to research, with local recovery/reconciliation following the data policy.

Use local publication controls; no distributed transactions are implied. PostgreSQL, MongoDB, DuckDB and cloud storage are not current requirements.

## Alternatives Considered

- Store all data in SQLite: fewer persistence formats, but does not preserve the chosen separation of metadata and analytical artifacts.
- Ad hoc CSV/JSON files and mutable latest-data paths: easy initial writes, but weak publication and historical identity guarantees.
- A server database or cloud storage from the outset: additional operational commitments without a current requirement.

## Rationale

The selected roles fit the documented local scope while immutable publication gives research an unambiguous input boundary. No performance benchmark or provider-retention feasibility is claimed.

## Consequences

- SQLite metadata and analytical/source files require coordinated publication and recovery handling.
- Version retention consumes storage; source permissions may limit retained content and replay guarantees.
- Integrity failures are reported rather than repaired by silently replacing old inputs.
- Storage can evolve later while preserving dataset identity and historical references.

## Links / References

- [Storage, source capture and snapshot publication policy](../DATA_AND_PROVENANCE.md)
- [Persistence ownership](../ARCHITECTURE.md)
- [Initial milestone and deferred capabilities](../ROADMAP.md)
- [Research history and replay guarantees](0006-immutable-research-history-and-explicit-replay.md)
