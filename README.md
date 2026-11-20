# HARNS

> **Harnessed Analysis, Research & Navigation System**

HARNS is a modular, evidence-driven financial research and decision-support system. Its first milestone targets the **CSE-481 Engineering Economics** course and the instructor-defined BIST 100 study universe. The same research core is intended to grow into a long-term personal, multi-asset research platform.

HARNS is **not** a black-box BUY/SELL generator or an automated trading bot. It combines deterministic financial analysis, historical evaluation, traceable evidence, controlled AI interpretation, human review, and reproducible research history.

**Current status:** Phases 1–3 provide the application foundation, in-memory instrument/universe history and daily acquisition. Local deterministic research adds PostgreSQL snapshot/run metadata, immutable source/Parquet artifacts, price-only catch-up, weekday and lower-band technical event studies with stored-report replay. Strict historical research remains blocked by unverified source/time/adjustment semantics; explicit descriptive mode reports those limitations. Shared artifact hosting, complete scenarios, strategy backtests and AI remain implementation work. See [commands and limits](docs/DETERMINISTIC_RESEARCH.md).

An [offline KAP evidence importer](docs/DISCLOSURE_EVIDENCE.md) archives local rendered
financial-disclosure HTML, raw table cells, bounded source-reported monetary
observations and derived operating/net profit margins. Default period comparisons block
unverified accounting compatibility; explicit descriptive differences retain that limitation.
Canonical fundamentals, comparable ratios and complete Scenario 4 coverage
remain implementation work. A pure
[disclosure price-reaction calculator](docs/RESEARCH_AND_BACKTESTING.md#implemented-disclosure-price-reaction-core)
is tested with explicit publication/availability, session-close and price inputs and
composed into a [stored disclosure-reaction pilot](docs/DETERMINISTIC_RESEARCH.md#disclosure-reaction-workflow).
Strict mode blocks unverified inputs; explicit descriptive clocks permit conditional
measurements without certifying the imported evidence for historical use.

A separate [issuer-measurement API and local import command](docs/ISSUER_METRICS.md) derive source-defined EBITDA
margins from explicit transcriptions and preserves reported leverage separately from
guarded twelve-month recomputations. [Optional disclosure attachments](docs/DETERMINISTIC_RESEARCH.md#optional-issuer-evidence)
link retained measurements through explicit unverified source-time/issuer assumptions.
The importer does not automatically extract or certify PDFs.

Guarded same-source [period changes](docs/ISSUER_METRICS.md#guarded-prior-year-period-changes),
local [official FX import/context](docs/MACRO_CONTEXT.md) and [statistical primitives](docs/STATISTICAL_EVALUATION.md)
extend the deterministic core. [News and speech source claims](docs/CONTEXT_INGESTION.md)
have bounded local ingestion with explicit unverified approval. See the [current execution queue](docs/IMPLEMENTATION_STATUS.md).

[Local SQLite workspaces](docs/SQLITE_STORAGE.md) run the same deterministic research and
controlled weekday/report commands without a separate database service. Select a local
file with `harns --database /path/to/harns.sqlite ...`; initialize it with `storage-init`.
The [native desktop application](docs/DESKTOP_APP.md) uses the existing HARNS-UI project
and a bounded Python bridge for price capture, explicit missing-OHLC derivatives,
controlled weekday and technical studies, five registered retained-scenario reviews and verified
lifecycle/report inspection. Local conversation uses a bounded loopback model adapter; [MCP tools](docs/MCP_CLIENTS.md) share the same financial controls. Model adaptation/evaluation and signed/notarized distribution remain open.

## Run the Foundation

From the repository root, with Python available to bootstrap the pinned development tool:

```shell
python -m pip install uv==0.13.8
uv sync --locked
uv run --locked harns smoke
uv run --locked harns reference-demo
uv run --locked pytest -q
uv run --locked ruff check src tests
uv run --locked ruff format --check src tests
uv run --locked mypy
```

`uv sync` installs the declared Python 3.13.18 if needed and creates `.venv` from `uv.lock`. The smoke command checks local startup without credentials or external services. See [local development](docs/DEVELOPMENT.md#local-development-commands) for configuration, packaging and dependency updates.

`reference-demo` exercises identity reuse, a system-universe membership change, historical lookup, frozen selection stability and edit protection using explicitly synthetic records. It fetches no market data and saves no durable state. See [identity operations](docs/DATA_AND_PROVENANCE.md#implemented-identity-operations) and [universe operations](docs/DATA_AND_PROVENANCE.md#implemented-universe-operations) for the reusable Python API and its limits.

---

## Core Principle

> **Deterministic tools calculate.**  
> **Agents interpret.**  
> **The harness controls.**  
> **Historical tests challenge hypotheses.**  
> **Evidence supports claims.**  
> **The human makes the final decision.**

The LLM must not invent market figures, calculate authoritative financial metrics in place of deterministic tools, or bypass data-quality, evidence, and risk checks.

---

## Course Scope

The full course MVP covers the instructor's **fixed 30-stock BIST study cohort**, with a versioned sector map and explicit historical-coverage limitations. A first, smaller vertical slice is only an implementation milestone; it is not completion of the course requirements.

The course work includes:

- reproducible data acquisition, normalization, immutable snapshots, and source provenance;
- technical, sector-relative, fundamental, and macroeconomic research;
- selected, timestamped news, disclosures, and instructor-approved speech/transcript context;
- event studies, reusable rule-based strategies, benchmarks, costs, and out-of-sample testing;
- strategy variants A–E and, separately, harness experiments A–E;
- data-quality and risk gates, committed supporting/contradicting evidence, and claim verification;
- a HARNS-owned stateful AI harness, approved Model Context Protocol (MCP) tools, memory, human review, and replay;
- a **group-developed financial LLM**, with a documented adaptation/training process and evaluation against an unchanged base model.

### Four Required Research Scenarios

1. **Sector Relative-Value / Catch-Up** — whether lagging stocks subsequently catch up with comparable sector peers.
2. **Weekday and Multi-Day Pattern** — whether calendar/return sequences remain stable outside the sample used to discover them.
3. **Technical Reversal Events** — how defined technical events behave over subsequent horizons.
4. **Quarterly Fundamental Change and Price Reaction** — how reported financial changes relate to returns **after** the information becomes public.

Based on the user-reported **October 27, 2026** announcement, a group-developed, fine-tuned LLM is part of the course scope. The original announcement and exact testing/development restrictions remain unverified; see [course-source alignment](docs/VISION_SCOPE.md#course-reference-alignment). HARNS plans to fine-tune and evaluate an open-weight model rather than present an unmodified third-party model as its own work.

This is an **educational research system**. The course MVP does not connect to a broker, place real orders, manage real money, or provide guaranteed financial advice.

---

## Long-Term Direction

The same domain and research contracts should support compatible new markets without embedding BIST-specific assumptions in generic formulas:

| Market | Illustrative data and research context |
|---|---|
| BIST equities | Prices, corporate disclosures through KAP, fundamentals, sector comparisons |
| U.S. equities | Prices, U.S. filings, fundamentals, sector research |
| Crypto | Exchange data, 24/7 calendars, crypto-specific research |
| FX, gold, commodities, ETFs and funds | Market-specific providers, instruments, capabilities, and policies |

Additional longer-term capabilities may include personal watchlists, richer research interfaces, curated finance-channel monitoring, permitted video transcripts, source-aware retrieval, and comparisons between historical commentary and subsequent outcomes.

These are **future possibilities**, not completed course features. Financial facts such as current prices and disclosures must come from retrieved, timestamped sources, not assumed model memory.

---

## High-Level Architecture

```text
User / External AI Client
          |
  CLI / Web UI / API / MCP
          |
  Application + HARNS-Owned Harness
          |
  +-------+------------------------+
  |                                |
  v                                v
Approved Data & Research       Versioned LLM Provider
  |                                |
  v                                |
Deterministic Analytics             |
Scenarios / Historical Tests        |
  |                                |
  v                                |
Evidence + Quality / Risk Gates ----+
          |
          v
AI Explanation (when applicable)
          |
Deterministic Claim Verification
          |
Human Review + Immutable Research History
```

This is a responsibility overview, **not** an alternative lifecycle definition. [ARCHITECTURE](docs/ARCHITECTURE.md) owns module boundaries; [AI_AND_HARNESS](docs/AI_AND_HARNESS.md) owns states, model invocation, evidence verification, and replay.

### Data Path

```text
External Source
  -> Provider Acquisition / Source Capture
  -> Normalization into Canonical Data
  -> Quality Validation
  -> Finalized Immutable Raw / Parquet Artifacts
  -> Integrity-Checked DatasetSnapshot Manifest
  -> Scenario / Event Study / Backtest / Evidence
```

A research run references specific published snapshots rather than a mutable `latest` dataset. Historical decisions use only information demonstrably available at the decision time. See [DATA_AND_PROVENANCE](docs/DATA_AND_PROVENANCE.md).

---

## Technology Direction

These are **architecture choices and candidates**, not claims that the services or models are already operational.

| Area | Planned direction |
|---|---|
| Application | Python modular monolith with inward dependencies and provider-independent domain contracts |
| Shared metadata | **PostgreSQL** for manifests, research runs, evidence references, reviews, and audit history |
| Artifact persistence | **Private object storage** for permitted source captures and immutable data/model-related artifacts; **Parquet** for analytical/time-series datasets |
| Managed storage candidate | **Supabase** PostgreSQL + private storage, subject to access, free-tier, capacity, and backup checks; adapters must remain replaceable |
| Financial computation | Deterministic Python analytics and scenario/event-study logic; **vectorbt** is a bounded strategy-simulation candidate, conditional on licensing, compatibility and validation |
| Financial context | KAP and other permitted sources, Yahoo/yfinance price-history candidate, official macro sources, selected news/speech; actual coverage and usage rights must be verified |
| AI | Replaceable `LLMProvider` interface, versioned structured outputs, harness-controlled access, and evidence verification |
| Course LLM | **Qwen3-4B-Instruct candidate** for documented LoRA/QLoRA fine-tuning; **BIST-Financial-Qwen-7B** remains an alternative pending suitability checks |
| Shared model access | Authenticated remote inference preferred if feasible for both contributors; deployment and GPU availability are not assumed |
| External AI integration | MCP as an approved application adapter, not the internal communication mechanism |

**Model adaptation is different from live-data access:** fine-tuning teaches bounded financial-language and evidence-assessment behavior; retrieval and deterministic tools provide current, source-traceable facts. Model-only base-versus-tuned evaluation is separate from tool/harness experiments. Predictive ML signals are optional future work, not a substitute for the course's generative LLM requirement.

---

## Documentation

The Markdown files under [`docs/`](docs/) are the source of truth for their respective topics; this README is only the project entry point.

- [Vision and course scope](docs/VISION_SCOPE.md)
- [System architecture](docs/ARCHITECTURE.md)
- [Canonical domain model](docs/DOMAIN_MODEL.md)
- [Data and provenance](docs/DATA_AND_PROVENANCE.md)
- [Research and backtesting](docs/RESEARCH_AND_BACKTESTING.md)
- [Deterministic research commands and current limits](docs/DETERMINISTIC_RESEARCH.md)
- [AI and harness](docs/AI_AND_HARNESS.md)
- [HARNS-owned harness and external-client design](docs/HARNS_HARNESS.md)
- [Model training and evaluation](docs/MODEL_TRAINING_AND_EVALUATION.md)
- [Development and collaboration](docs/DEVELOPMENT.md)
- [Native desktop application and verification](docs/DESKTOP_APP.md)
- [Implementation roadmap](docs/ROADMAP.md)
- [Open questions](docs/OPEN_QUESTIONS.md)
- [Architecture Decision Records (ADRs)](docs/adr/README.md)

Instructor PDFs, slides, and reference scripts are kept locally under `local_reference/`, intended to be Git-ignored and treated as read-only course references. Do not redistribute them through the repository. Confirm the ignore state with Git before committing.

---

## Current Development Status

HARNS has implemented **Phases 1–3** and a bounded local snapshot/catch-up/replay path. The broader M1 research slice remains incomplete: official sessions, verified historical data semantics, shared storage and full scenario evidence are still required. The user-supplied course deadline is **November 30, 2026 at 23:59**. See [research operations](docs/DETERMINISTIC_RESEARCH.md) and [roadmap](docs/ROADMAP.md).

The planned order is documented in [ROADMAP](docs/ROADMAP.md): start with a reproducible deterministic research slice, progress through the four course scenarios and their historical evaluation, and integrate the harness/MCP/demo. **LLM data preparation, baseline evaluation, and fine-tuning should run in parallel** rather than wait until all deterministic modules are complete.

Do not assume that market-data coverage, managed storage, GPU access, fine-tuning quality, inference hosting, or a working course demonstration have been verified. Record real implementation results when they exist.

---

## Development Rule

Do not let implementation shortcuts silently redefine the architecture. Keep canonical definitions in their owning documents, track unresolved decisions in [OPEN_QUESTIONS](docs/OPEN_QUESTIONS.md), and record major accepted architectural decisions in [ADRs](docs/adr/README.md). Avoid adding dependencies or infrastructure before a concrete requirement justifies them.

---

## Disclaimer

HARNS is initially an educational financial research system. Backtested performance does not guarantee future returns, and HARNS outputs are not guaranteed or personalized investment advice.

Phase 3 adds daily acquisition via `uv run --locked harns prices THYAO.IS --start
2026-11-02 --end 2026-11-07` (end exclusive). Yahoo/yfinance is the sole real adapter;
compatible fallback is tested with synthetic providers. Captures and diagnostics are
prepared for Phase 4 persistence. Historical session/publication and corporate-action
verification remain open; successful acquisition does not imply research-ready data.
See [acquisition details](docs/DATA_AND_PROVENANCE.md#phase-3-acquisition-implementation-2026-11-17).
