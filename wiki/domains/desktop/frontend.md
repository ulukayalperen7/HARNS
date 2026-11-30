# Frontend development

## Purpose and scope

Build and verify the React/TypeScript client under `ui/`. See the
[desktop capabilities and API](bridge.md) for the currently supported workflows.

The [desktop bridge guide](bridge.md#working-application-surface) describes navigation,
study forms and the actions that require a native host.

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

2026-11-30
