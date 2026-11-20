# Research Workspace Implementation Plan

**Goal:** Deliver a desktop application whose visible actions match the implemented HARNS harness.
**Architecture:** React presentation and native pywebview bridge over existing Python application handlers and SQLite records.
**Spec:** `docs/superpowers/specs/2026-11-20-research-workspace-design.md`.

## Ownership and contracts

- Core worker: `interfaces/desktop_api.py`, `storage/sqlite_workspace.py`, desktop report renderer and API tests. Add bounded study listing, retained review and unified inspection with real lifecycle events.
- Shell worker: HARNS-UI `src/App.tsx`, `src/index.css`. Replace prototype navigation and visuals; render one mounted panel with `page` and `onNavigate`.
- Research worker: HARNS-UI `src/components/local-research.tsx`, `src/lib/desktop.ts`. Implement real source/study/history/workspace pages, forms, retries and inspector.
- Root: integration, documentation, independent review, native verification and package delivery.

## Acceptance

- [ ] Real catalogs and five registered retained-review kinds are reachable without invented calculations or approval.
- [ ] Strict schemas, actual lifecycle inspection, retry/conflict and read-only inspection tests pass.
- [ ] No fabricated market values, audit events or disconnected controls remain in the app flow.
- [ ] Navigation preserves operations, successful writes survive refresh failure, and stale results are unambiguous.
- [ ] Readable responsive layout, inline form validation, keyboard focus and sandboxed reports are verified.
- [ ] Core checks, UI build/lint, independent review and rebuilt native app/package verification pass.

## Review focus

Unknown write outcomes, changed request identity, corrupt retained records, mixed scenario
contracts, strict/descriptive cutoff semantics, pending operations during navigation,
empty catalogs, long IDs, small windows and incomplete human review must stay explicit.
