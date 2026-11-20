# ADR 0003 — Shared Storage and Immutable Dataset Publication

**Status:** Superseded by [ADR 0008](ADR-0008-local-first-monorepo.md)

**Decision date:** 2026-11-13

**Revision note:** This ADR was rewritten during pre-implementation planning. It replaces the original 2026-10-21 local SQLite storage decision in place, to match the newly selected collaboration direction. No database migration or deployed service is implied. The existing filename is retained temporarily so links from other documents continue to resolve.

## Context

HARNS is developed by two contributors who need to access the same dataset snapshots, research runs, evidence references and review history. Local SQLite files on separate machines would require manual synchronization and risk divergent records.

Financial research also requires reproducible inputs. A research run must never consume incomplete uploads, silently revised source data or a moving `latest` dataset. The storage choice is a HARNS architectural decision, not a mandated course technology.

## Decision

Use three complementary storage responsibilities:

- **Shared PostgreSQL** for instruments and reference metadata, dataset manifests, research runs, evidence references, lifecycle events, reviews, audit records and model/version metadata.
- **Private artifact storage** for permitted raw source captures, immutable analytical datasets, reports and other large artifacts. Objects are referenced through stable keys and integrity metadata, not local computer paths.
- **Parquet** as the primary file format for analytical/time-series datasets such as OHLCV, indicators, event tables and backtest results. Parquet is a format, not the relational metadata database.

**Supabase PostgreSQL with private storage is the preferred managed candidate**, subject to confirmation of free-tier limits, access controls, retention, backup and restore feasibility. Supabase is not part of the domain model or a mandatory vendor dependency. A compatible PostgreSQL instance and private artifact-store implementation must remain possible.

Use repository and artifact-store interfaces at the application boundary. Both contributors can run HARNS locally against approved shared development resources. For isolated tests, use a separate PostgreSQL database and private/local artifact-store fixture. SQLite may be used for throwaway experiments, but it is not the authoritative shared research store.

Remote model inference is a separate service boundary. PostgreSQL may store model identifiers and run metadata, but does not host the LLM or replace model-artifact storage.

## Immutable Snapshot Publication

Retain the canonical data sequence:

```text
Acquisition
  -> Permitted Raw Artifact / Labeled Source Capture
  -> Normalization
  -> Canonical Data
  -> Quality Validation
  -> Finalized Immutable Artifact(s)
  -> Integrity Metadata
  -> Published DatasetSnapshot Manifest
  -> Research
```

A `DatasetSnapshot` has one immutable `snapshot_id`, references exact finalized artifacts, and records its provenance, versions, schema, coverage, quality results and content hashes. A `ResearchRun` pins those snapshot IDs, never an unversioned `latest` path.

Publication follows these rules:

1. Identify the acquisition/publication attempt and its inputs so retries can be recognized.
2. Write permitted source captures and derived Parquet artifacts to unique, non-overwriting private object keys.
3. Complete uploads and check artifact existence/integrity before publishing their references.
4. Atomically commit the validated, published manifest and its relational metadata in PostgreSQL, enforcing uniqueness for the same publication attempt.
5. Make only successfully published snapshots available to research. Reject missing, unauthorized, incomplete or hash-mismatched artifacts.

PostgreSQL and object storage do **not** share a distributed transaction. An upload followed by a failed database commit can leave an unreferenced object; an incomplete upload must never produce a published manifest. Recovery/cleanup must distinguish abandoned objects from artifacts referenced by published snapshots. Parallel contributors and safe retries must not overwrite published objects or create duplicate committed publications.

A deliberate refetch or correction creates a **new snapshot** with appropriate lineage, even when underlying values overlap. Existing research runs retain their original references. Backup, retention and restore procedures must protect both PostgreSQL records and their referenced private artifacts together.

The detailed manifest, time-visibility, source-retention and validation contracts remain authoritative in [DATA_AND_PROVENANCE](../domains/market-data/provenance.md).

## Alternatives Considered

- **Local SQLite plus local files:** simpler for one developer, but awkward as the authoritative shared store for two contributors.
- **All data in PostgreSQL:** one persistence system, but large time-series/source artifacts are less naturally managed than versioned columnar files and objects.
- **Loosely shared CSV/JSON or mutable `latest` paths:** easy to start, but weak identity, integrity and replay guarantees.
- **A managed-vendor-specific core:** convenient initially, but creates avoidable lock-in. Keep vendor details behind adapters.

## Rationale

A shared relational store provides one consistent research-history view for the two contributors. Private immutable artifacts preserve analytical-file efficiency and source traceability. Separating metadata, file format and artifact location avoids coupling the financial core to one database host or cloud provider.

The immutable publication boundary is more important than the particular hosting vendor: research must see complete, identifiable inputs or fail explicitly.

## Consequences

- Hosted storage introduces availability, credential, access-control, capacity and backup responsibilities. Free or continuously available hosting is **not assumed**.
- Schema migrations must be version-controlled and tested against an isolated database. Contributor access must use least privilege; browser clients, external MCP callers and LLMs must not receive unrestricted database or storage credentials.
- Object publication and PostgreSQL publication require explicit retry, integrity and orphan-cleanup behavior; no distributed transaction coordinator is assumed.
- Historical versions consume storage, and source licenses/retention permissions may limit what can be preserved or replayed.
- The system should work with a compatible alternative PostgreSQL/private-storage setup if the preferred managed service is unsuitable.
- This ADR selects an architecture direction only. Provider setup, quotas, credentials, backup verification and concurrency tests remain implementation work, not completed facts.

## Links / References

- [Storage, source capture and dataset publication policy](../domains/market-data/provenance.md)
- [Architecture and infrastructure boundaries](../architecture/system.md)
- [Development and shared-environment rules](../cross-cutting/development/local-development.md)
- [Roadmap and implementation sequence](../project/roadmap.md)
- [Open feasibility questions](../project/open-questions.md)
- [Immutable research history and replay guarantees](ADR-0006-immutable-research-history-and-explicit-replay.md)
