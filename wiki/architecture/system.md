# HARNS architecture

HARNS is a Python modular monolith with a React client and a native desktop host.
The CLI and desktop operate on a device-local SQLite database and its immutable
artifact directory. The repository map locates the modules and their tests.
[Repository map](file-structure.md) · [Local-first decision](../decisions/ADR-0008-local-first-monorepo.md)

## Module boundaries

| Layer | Responsibility |
| --- | --- |
| Domain | Stable instrument and universe identities, effective dates, price semantics and strategy inputs. |
| Data | Capture provider responses, normalize and validate source-specific records, and load the relevant trading calendar. |
| Analytics | Calculate indicators, events, returns and simulated fills from explicit inputs. Separate decision-time information from forward outcomes. |
| Application | Compose studies from pinned inputs, publish results, authorize tools, check evidence and journal operations, interpretation and review. |
| Storage | Implement repository and artifact contracts. SQLite holds metadata and references to content-addressed captures, Parquet data and reports. |
| Interfaces and desktop | Bind CLI, native bridge and MCP requests to application operations. React renders the resulting measurements, receipts and review state. |

## Dependency direction

The domain and analytics run independently of provider SDKs, storage and model inference.
Provider-specific market conventions enter through data adapters. The application binds
the selected instruments, data snapshots, cutoff and parameters before calculation.
Financial operations and replay work without a model. The interpretation service
accepts a public model identity and generation callback at the application boundary.
The harness verifies the returned structure and retains provenance independently of
provider transport. [Model availability](../domains/harness/runtime.md#study-model-selection)
[Dependency decision](../decisions/ADR-0001-python-modular-monolith-with-inward-dependencies.md) · [Research methodology](../domains/research/methodology.md)

`SnapshotRepository`, `ArtifactStore` and `LifecycleRepository` define persistence
contracts at their point of use. The frozen strategy comparison also depends
directly on SQLite and local artifact storage. Its TUPRS selection belongs to the
evaluation profile. General research operations take explicit selections.
[Snapshot contracts](../../src/harns/application/snapshots.py) · [Lifecycle contract](../../src/harns/application/lifecycle.py) · [Frozen comparison](../../src/harns/application/course_strategy_comparison.py)

## Publication and review

Publish and verify immutable artifact bytes before committing their references.
An interrupted publication can leave an unreferenced artifact. Restore the database
and its referenced files together. [SQLite workspace](../domains/market-data/sqlite-workspace.md)

The harness authorizes the request and verifies the evidence for a model interpretation.
Only an authenticated review can close an eligible study. Replay identifies the saved
result, interpretation and disposition. A review records a person's decision about
research and grants no trading authority.
[Harness policy](../domains/harness/ai-policy.md) · [Replay decision](../decisions/ADR-0006-immutable-research-history-and-explicit-replay.md)
