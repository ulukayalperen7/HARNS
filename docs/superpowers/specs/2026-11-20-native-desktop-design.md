# Native local desktop vertical slice

Preserve the HARNS-UI React design and host its built assets in a Python pywebview
window. Use device-local SQLite and artifacts through the existing financial application
services. The user can capture BIST prices, select a stored snapshot, start a controlled
weekday analysis, inspect history and read the verified result without a terminal.

Expose only workspace projection, bounded capture, typed weekday start and exact
inspection. Clients cannot select backend paths, execute SQL/shell, assign roles or
modify gates. Stable attempt IDs permit retries. Browser preview has no fake backend;
existing design-only market panels remain visibly illustrative. Actual analyses remain
separate from example visuals and preserve source limitations and review-pending states.

The local model and external coding-agent clients are not connected. Package runtime,
SQL/calendar resources and built UI together; data lives in a user workspace. Test the
actual native app over retained real data and verify a packaged app can initialize a
fresh workspace. A local macOS build does not certify Windows, signing or notarization.
