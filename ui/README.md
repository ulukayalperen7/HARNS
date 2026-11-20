# HARNS research workspace

Local financial research desktop client: React and TypeScript presentation, Python HARNS application authority, SQLite workspace and a native pywebview window.

## Workflows

- Markets: search the BIST study cohort, view retained daily prices and volume, compare compatible snapshots, and start research from the selected source and date range.

- Chat: streamed local model conversation with Stop, selected research context and explicitly configured weekday or technical analysis. Model text is separate from verified research.
- Sources: capture actual BIST price history, inspect quality diagnostics and explicitly derive missing-OHLC exclusions while retaining the original.
- New study: originate a controlled weekday or technical study or review a retained calculation through one of five registered scenario recipes. A review verifies an existing calculation; it does not originate one.
- Research history: inspect actual runs, lifecycle transitions, quality/risk limits and sandboxed reports with exact measurement pages for weekday and technical studies.
- Settings: inspect local storage and copy the MCP server configuration. Chat connects to a local MLX/Ollama model; human review remains pending.

There are no simulated market dashboards or fabricated research records. Python owns financial calculations, quality and workflow policy. The UI exposes bounded financial actions and local model controls, with no SQL, shell or arbitrary filesystem access.

## Run and package

See [native desktop instructions](desktop/README.md) for Python setup, workspace paths, startup checks and packaging. From the repository root:

```sh
npm --prefix ui ci
npm --prefix ui run build
ui/desktop/.venv/bin/python ui/desktop/app.py
```

`npm --prefix ui run dev` previews the interface without the native bridge. Acquisition and research require the desktop app. Use `npm --prefix ui test` and `npm --prefix ui run lint` for frontend checks.

User workspaces, provider captures, model weights and generated bundles remain outside version control.
