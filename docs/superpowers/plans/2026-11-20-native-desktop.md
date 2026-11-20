# Native desktop implementation plan

> **For agentic workers:** Use superpowers:executing-plans with explicit independent ownership.

**Goal:** Open HARNS as a local app and execute real controlled research from the UI.
**Architecture:** React presentation, pywebview native host, bounded Python bridge and
existing SQLite-backed application services. No UI financial calculations.
**Spec:** `docs/superpowers/specs/2026-11-20-native-desktop-design.md`.

## Constraints/review focus

Preserve the supplied UI; distinguish example panels from real results. Keep bridge
methods/input schemas bounded and do not expose SQL, shell, paths or gate authority.
Verify retries, rejected inputs, empty/error states, report sandboxing, bundled resources
and no-Python/no-PostgreSQL native startup. Keep generated data/builds outside Git.

### Task 1: Bounded local API

Owned files: `interfaces/desktop_api.py`, `storage/sqlite_workspace.py`, desktop API tests.
- [x] Test actual SQLite capture/start/inspect/catalog behavior and invalid payloads.
- [x] Implement four trusted entry points with sanitized JSON envelopes and stable attempts.

### Task 2: React integration

Owned worker files: HARNS-UI `src/components/local-research.tsx`, `src/lib/desktop.ts`.
Root owns App/CSS composition and labels for illustrative sections.
- [x] Implement forms, async/error states, real history and sandboxed verified report.
- [x] Build/lint and exercise actual bridge plus browser-preview empty behavior.

### Task 3: Native launch/package

Owned worker files: HARNS-UI `desktop/` launcher/build/docs and minimal tests.
- [x] Bundle local assets/core data and use an isolated desktop Python environment.
- [x] Build/open the native app, run an actual analysis and inspect the resulting history.
- [x] Verify fresh-workspace packaged startup; report platform/signing limits accurately.
- [x] Complete full core checks, independent review and installed/package proof.
- [ ] Complete exact-head CI and merge.
