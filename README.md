# HARNS

> **Harnessed Analysis, Research & Navigation System**

HARNS is a modular, evidence-driven financial research and decision-support system.

It is being developed first for the **CSE-481 Engineering Economics** course with a BIST 100 research scope, while the core is intentionally designed to grow into a long-term personal multi-asset research platform.

HARNS is not intended to be a one-semester disposable notebook or a black-box "BUY/SELL" generator.

Its long-term goal is to combine deterministic financial analytics, historical validation, evidence-backed AI reasoning, memory, replay, and human review across markets such as:

- BIST equities,
- U.S. equities,
- crypto,
- FX,
- gold and commodities,
- ETFs and funds.

---

## Core Principle

> **Deterministic tools calculate.**  
> **Agents interpret.**  
> **The harness controls.**  
> **Historical tests challenge hypotheses.**  
> **Evidence supports claims.**  
> **The human makes the final decision.**

---

## Course Scope

The first milestone implements the CSE-481 BIST 100 project requirements:

- reproducible financial-data pipelines,
- technical analysis,
- sector-relative analysis,
- fundamental analysis,
- macro context,
- news and speech context,
- historical testing and backtesting,
- evidence bundles,
- data-quality and risk gates,
- a stateful AI harness,
- MCP-exposed tools,
- memory and replay,
- human review.

Required research scenarios:

1. Sector Relative-Value / Catch-Up
2. Weekday and Multi-Day Pattern
3. Technical Reversal Events
4. Quarterly Fundamental Change and Price Reaction

The course version is an educational research system.

It does **not** connect to a broker, place real orders, or manage real money.

---

## Long-Term Direction

HARNS is designed so that future markets can be added through explicit providers, canonical data contracts, market profiles, and capabilities instead of rewriting the core.

Example:

```text
BIST Equity
  -> price
  -> fundamentals
  -> KAP
  -> sector research

US Equity
  -> price
  -> fundamentals
  -> regulatory filings
  -> sector research

Crypto
  -> price
  -> exchange data
  -> 24/7 market rules
  -> crypto-specific research
```

---

## High-Level Architecture

```text
                       USER
                        |
               UI / CHAT / CLI
                        |
                        v
                   APPLICATION
                        |
                        v
                    HARNESS
          state + permissions + gates
                        |
          +-------------+-------------+
          |             |             |
          v             v             v
      SCENARIOS       AGENTS        TOOLS
          |             |             |
          +-------------+-------------+
                        |
                        v
                    BACKTEST
                        |
                        v
                 EVIDENCE BUNDLE
                        |
                        v
               QUALITY / RISK GATE
                        |
                        v
                 AI EXPLANATION
                        |
                        v
                  HUMAN REVIEW
                        |
                        v
                JOURNAL / REPLAY
```

Data path:

```text
External Sources
      |
      v
   Providers
      |
      v
 Normalization
      |
      v
Canonical Data
      |
 +----+----+
 |    |    |
Raw Parquet SQLite
```

---

## Documentation

Project design is documented under [`docs/`](docs/).

Start with:

- [`VISION_SCOPE.md`](docs/VISION_SCOPE.md)
- [`ARCHITECTURE.md`](docs/ARCHITECTURE.md)
- [`DOMAIN_MODEL.md`](docs/DOMAIN_MODEL.md)
- [`DATA_AND_PROVENANCE.md`](docs/DATA_AND_PROVENANCE.md)
- [`RESEARCH_AND_BACKTESTING.md`](docs/RESEARCH_AND_BACKTESTING.md)
- [`AI_AND_HARNESS.md`](docs/AI_AND_HARNESS.md)
- [`DEVELOPMENT.md`](docs/DEVELOPMENT.md)
- [`ROADMAP.md`](docs/ROADMAP.md)
- [`OPEN_QUESTIONS.md`](docs/OPEN_QUESTIONS.md)

Architecture decisions are tracked under:

```text
docs/adr/
```

---

## Current Status

HARNS is currently in the **planning / architecture phase**.

Application implementation should begin only after the initial architecture, domain model, data policy, and research workflow are reviewed by the project contributors.

---

## Initial Technology Direction

Current planned direction:

- Python
- modular monolith
- provider adapters
- canonical typed domain models
- SQLite for metadata
- Parquet for analytical/time-series data
- raw immutable source artifacts
- deterministic analytics
- scenario-based research
- historical testing/backtesting
- controlled AI harness
- MCP as an external adapter

Exact implementation dependencies are intentionally not finalized yet.

---

## Development Rule

Do not allow implementation convenience to silently redefine the architecture.

When a major decision is unresolved:

```text
docs/OPEN_QUESTIONS.md
```

When a major decision is accepted:

```text
docs/adr/
```

---

## Disclaimer

HARNS is initially an educational and research project.

Historical performance does not guarantee future performance, and analytical outputs should not be treated as guaranteed financial advice.
