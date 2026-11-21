# Frontend development

## Purpose and scope

Build and verify the React/TypeScript client under `ui/`. See the
[desktop capabilities and API](bridge.md) for the currently supported workflows.

## Workspace navigation

The left rail contains navigation and saved chat sessions on every page. Close
navigation beside the wordmark or collapse Sessions inside its own header.
Both can be reopened independently. Command-period or Control-period toggles
navigation. Closing either section preserves the conversation and draft. Starter
questions fill the composer for review. Portfolio opens on holdings and exposes
entry fields through Add holding. Sources opens on saved prices, History on
research runs, and Settings on the local model. Markets shows dated closes from up to four saved instruments, market and
watchlist filters, and a screener. A question on a price chart opens Chat with the
selected snapshot attached and the question in the composer. The study picker selects one of the supported calculations or a
retained review.

## Run and verify

From the repository root:

```sh
npm --prefix ui ci
npm --prefix ui run lint
npm --prefix ui test
npm --prefix ui run build
```

`npm --prefix ui run dev` previews the interface without the native bridge.
Use the [native launcher](native-launcher.md) for acquisition, research and
local-model flows. Use the same revision of the frontend and Python core.

## Source anchors

[React entry](../../../ui/src/App.tsx) · [typed bridge](../../../ui/src/lib/desktop.ts)
· [frontend tests](../../../ui/tests/) · [design system](../../cross-cutting/ui/design-system.md)

## Last updated

2026-11-20
