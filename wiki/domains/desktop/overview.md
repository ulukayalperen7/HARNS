# Native desktop

## Purpose and scope

Own the desktop research workspace, its React client, Python bridge and application
packaging. Financial authority stays in [research](../research/overview.md) and
the [harness](../harness/overview.md).

## Modules

| Page | When to read |
| --- | --- |
| [Desktop features and bridge](bridge.md) | Find a user flow or its validated Python API |
| [Frontend development](frontend.md) | Run and check the React client |
| [Native launcher and packaging](native-launcher.md) | Install the same-revision core, use an isolated workspace or build a DMG |
| [Release verification](release-verification.md) | Review prior macOS and model checks, trace export, and outstanding release gates |
| [Windows acceptance](windows-acceptance.md) | Build and stage Windows x64 offline inference and see what remains to verify |
| [Design system](../../cross-cutting/ui/design-system.md) | Apply shared navigation, layout, status and interaction rules |

## Rules and verification

Display the authoritative source, cutoff and result status. Bind saved reports and
operation receipts to their backend identities. Verify native startup and exercise
the affected user flow with isolated workspace data before handoff.

## Source anchors

[React entry](../../../ui/src/App.tsx) · [typed desktop bridge](../../../ui/src/lib/desktop.ts)
· [desktop API](../../../src/harns/interfaces/desktop_api.py) · [launcher](../../../ui/desktop/app.py)
