# Desktop release verification

Build and check the same revision on the target platform.
[macOS build and mounted startup](native-launcher.md#macos-distribution) ·
[Windows build and offline acceptance](windows-acceptance.md)

## Backup and restore

Keep the SQLite database and its referenced content-addressed artifacts as one
backup unit. Stop workspace writers and use the [restore procedure](../market-data/sqlite-workspace.md).
Use a separate workspace for verification and retain the original.

## Verified routing trace and evidence export

Inspect retained reports and interpretations before export. Use the
[trace export script](../../../experiments/acceptance/export_trace.py) with an
existing workspace and a new output path. Treat the exported question, prompt,
tool result and evidence references as private. The [MCP replay contract](../harness/mcp-tools.md)
describes the evidence and authority checks that remain in force.

## Release gates

| Check | Evidence to retain |
| --- | --- |
| Backend and frontend | Regression results, lint, type checks, UI build and source and installed-wheel entry points |
| Native startup | Actual workspace status from the source and packaged launcher, plus an interactive check on each supported platform |
| Offline research | Deterministic study and historical evidence replay against an isolated workspace, with internet access disabled |
| Review | Existing device-owner authentication and review authority on supported hosts |
| Distribution | Archive integrity and extracted Windows startup, or macOS DMG verification and mounted startup |
| Release identity | Commit, dependency locks, platform version and distribution checksum |

The desktop CI jobs build and exercise the native Windows and macOS packages
through their headless launcher and MCP entry points. Interactive WebView2,
WKWebView and device-owner review require interactive acceptance on a target
machine. Windows uses the native Windows Hello prompt on Windows 11. macOS
uses LocalAuthentication. macOS signing, notarization and independent clean-host
verification remain release tasks.
