# HARNS development

Develop on macOS or Windows. The core commands below apply to both. The native examples use a Mac shell. See the [Windows guide](../../domains/desktop/windows-acceptance.md) for PowerShell setup and outstanding offline acceptance. The checkout contains the Python core,
React UI and native launcher. Use [the workspace map](../../architecture/file-structure.md)
to locate the entry points.

## Local development commands

Use CPython 3.13.18 from `.python-version` and uv 0.13.8 from `pyproject.toml`.
Run these commands from the repository root:

```shell
python -m pip install uv==0.13.8
uv sync --locked
uv run --locked harns smoke
uv run --locked harns reference-demo
```

`uv sync --locked` prepares `.venv` using `uv.lock`. The initial tool/dependency
setup may require network access. The smoke check validates settings and logging
startup. The reference demo uses synthetic instrument/universe records and makes
no provider calls or durable writes.

Install and launch the native client using [the desktop instructions](../../domains/desktop/native-launcher.md).
Use the core from the same checkout as the front end and launcher. For an isolated
SQLite workspace:

```shell
workspace="$(mktemp -d /tmp/harns-check.XXXXXX)"
uv run --locked harns --database "$workspace/harns.sqlite" storage-init
```

Configure explicitly through the environment or `uv run --env-file ...`. HARNS
does not load `.env` itself. Invalid configuration produces a safe error and a
nonzero exit. Keep credentials and local configuration out of Git.

## Verification on macOS

Run the checks relevant to the edited layer. Run the integrated set before
handing off changes that cross the bridge or affect a release:

```shell
uv run --locked python -m pytest -q
uv run --locked ruff check src tests ui/desktop
uv run --locked ruff format --check src tests ui/desktop
uv run --locked mypy
npm --prefix ui ci
npm --prefix ui run lint
npm --prefix ui test
npm --prefix ui run build
uv export --locked --only-dev --no-hashes | uv pip install --python ui/desktop/.venv -c - pytest
ui/desktop/.venv/bin/python -m unittest discover -s ui/desktop -p 'test_*.py'
workspace="$(mktemp -d /tmp/harns-desktop-check.XXXXXX)"
ui/desktop/.venv/bin/python ui/desktop/app.py --check --workspace "$workspace"
```

Use isolated SQLite databases and artifacts. For schema changes, include a populated
upgrade case and leave published migration bytes intact. For financial changes,
verify cutoff boundaries, missingness, units and price bases, and independently
recompute expected outcomes where feasible. For tool changes, verify invalid-call
rejection, receipt identity, retry behavior and allowed authority. Exercise the real
user journey when changing the UI or bridge. Provider, model inference and packaging
checks run explicitly with their own prerequisites and recorded results.

`uv build` builds a source distribution and wheel under ignored `dist/`. Verify an
installed wheel outside the checkout if changing packaging. Follow the native guide
for DMG creation and a mounted app check in a distinct workspace. The native launcher
does not bundle model weights or user data.

See [deterministic acceptance](../../project/course/deterministic-acceptance.md) for the course rehearsal.

## Daily market-data demonstration

The explicit provider command needs a network connection. End dates are exclusive.

```shell
uv run --locked harns prices THYAO.IS --start 2026-11-02 --end 2026-11-07
```

Use the [data contract](../../domains/market-data/provenance.md) and [research commands](../../domains/research/commands.md)
for capture, quality checks, publication and replay. Acquisition alone establishes
an observation. Historical eligibility requires its own evidence.

## Git and collaboration

- Use a feature branch from verified current `main`, make cohesive commits and open an authorized PR. The repository owner reviews and controls merges. Verify locally and distinguish host-specific acceptance from core checks.
- Keep immutable source/report artifacts beside the SQLite workspace. Share permitted
  results through an explicit export or a consistent database-and-artifact backup.
- Keep `local_reference/`, generated artifacts, personal data, credentials and model
  weights outside Git. Treat instructor originals as read-only.
- State the verification scope, real limitations and remaining work at handoff.
  Preserve pinned sources, dates, model revisions and acceptance evidence.
- When intentionally changing dependencies, review the manifest and matching lockfile
  together. Choose a dependency only after compatibility, licensing and correctness
  checks for the intended use.

## Documentation ownership

Use the [technical index](../../README.md) to find the owner of a contract. Update the owner
when behavior changes and reference it from the wiki where it helps navigation.
The [product checklist](../../project/product-checklist.md) owns task status. The [ADR index](../../decisions/INDEX.md)
owns accepted architectural decisions. The [wiki authoring guide](../../WIKI-CREATOR.md)
covers handoff and context updates.
