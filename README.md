<p align="center">
  <img src="ui/public/harns-icon.svg" width="80" height="80" alt="HARNS logo">
</p>

<h1 align="center">HARNS</h1>
<p align="center">Harnessed Analysis, Research &amp; Navigation System</p>

HARNS is a local-first, model-agnostic financial research and analytics
platform built around verifiable evidence. It helps researchers test historical claims against dated market data,
inspect what the sources support, and reproduce the same calculation from
retained inputs. Models can propose studies and interpret results. HARNS owns
execution and verification.

## What you can do today

- **Acquire and inspect data.** Capture daily prices, inspect charts and
  saved screens, and retain source metadata and content hashes. Current source
  coverage focuses on Borsa İstanbul equities and benchmarks, with selected
  exchange-rate and macroeconomic series and issuer disclosures.
- **Run quantitative studies.** Calculate technical indicators, event outcomes,
  weekday patterns, peer-relative performance, disclosure reactions, and
  stock–FX associations. Registered MCP studies include cross-instrument
  lead–lag events and correlation regimes over eligible retained snapshots.
- **Research strategies.** Run deterministic historical simulations with
  explicit assumptions for execution, costs, position sizing, benchmarks,
  and risk. Historical eligibility depends on the data, calendar, and cutoff
  used by each study.
- **Inspect and replay.** Use SQLite workspaces to retain study inputs, results,
  evidence, and review records. Replay supported reports without fetching data or
  invoking a model. Desktop workflows expose the underlying source references.

## How research runs

The Python core validates inputs and calculates results. In supported
model-assisted flows, HARNS validates a proposed research plan, authorizes
registered MCP tools for the selected inputs, and commits the returned
measurements as evidence. A verifier checks structured claims against that
evidence. The workflow can withhold results when source, evidence, or risk gates
fail and supports human review in designated flows.

The harness and financial engine have model-independent contracts. The
currently configured interpretation profiles use pinned Qwen implementations,
including local Apple Silicon MLX, a Windows CPU study worker, and configured
remote inference. Trained adapters are optional and profile-specific.
[Models and runtime](wiki/domains/harness/runtime.md) · [MCP contract](wiki/domains/harness/mcp-tools.md)

## Get started

From a checkout, with Python available on your PATH, run:

```sh
python -m pip install uv==0.13.8
uv sync --locked
uv run --locked harns smoke
uv run --locked harns reference-demo
```

The checkout pins CPython 3.13.18 in [`.python-version`](.python-version).
The smoke check validates startup. The reference command uses synthetic records
and runs without model weights or live data. Initial setup may download Python
and dependencies.

For the desktop workspace, follow the [Apple Silicon build and launch guide](wiki/domains/desktop/native-launcher.md)
or the [Windows x64 source setup](wiki/domains/desktop/windows-acceptance.md).
Developer ID signing and notarization are open macOS release checks. Clean-machine Windows packaging and offline model acceptance
remain open. Optional model weights and study runtimes are provisioned separately.

Open **Markets** to capture prices, then **New study** to choose a supported
study, retained inputs, and a cutoff. Open **History** to inspect its results
and source records. For command-line workflows, see the
[research commands](wiki/domains/research/commands.md).

## Coverage and roadmap

Strict research withholds measurements when historical availability, revisions,
or other eligibility requirements cannot be established. Some sources support
descriptive research only. Model-assisted routing and interpretation are bounded
by registered studies and verified runtime profiles. HARNS is a research tool
for historical analysis and does not place live trades.

Broader equities and index coverage, cryptocurrencies, precious metals, additional
foreign-exchange coverage, and support for compatible GPT, Claude, Gemini, and
other local or remote runtimes are planned. The
[implementation status](wiki/project/implementation-status.md) records current
capabilities and verification limits.

## Documentation and contributions

Start at the [documentation index](wiki/README.md). The
[development guide](wiki/cross-cutting/development/local-development.md)
covers local checks and pull requests. For architecture, see the
[system map](wiki/architecture/system.md) and [accepted decisions](wiki/decisions/INDEX.md).

The repository does not currently declare a project-wide license. Check the
terms for each third-party dataset, model, or dependency before redistribution.
