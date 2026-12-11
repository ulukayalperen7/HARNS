# ADR 0004 — Separate Scenarios, Strategies and Historical Evaluation

**Status:** Accepted

**Decision date:** 2026-10-21

## Context

A financial research question can yield useful descriptive evidence without specifying trades. Conflating an observed pattern with an executable strategy hides simulation assumptions and can overstate profitability. HARNS supports descriptive research scenarios and rule-based strategy variants with distinct evaluation contracts.

## Decision

Keep these concepts distinct, using the authoritative domain terminology:

- **Scenario:** a structured research question.
- **Strategy:** an explicit reusable trading/decision rule set.
- **Event Study:** historical measurement after defined events.
- **Backtest:** historical evaluation/simulation of explicit strategy rules under stated assumptions.

Not every scenario produces a trade. A scenario may inform multiple strategy variants. Event-study statistics must not be presented as executable strategy profitability. Full trading backtests additionally require explicit costs, fills, sizing, exits, risk and other applicable simulation assumptions.

Both evaluation methods follow the documented temporal, benchmark, sample, OOS and uncertainty rules. Reusable rule-based strategies require their own historical evaluation.

## Alternatives Considered

- One generic strategy concept for all research: obscures whether an output is descriptive or simulated trading performance.
- Mandatory trading simulation for every scenario: forces rules before the research question requires them.
- Event statistics alone omit rule-based execution and evaluation.

## Rationale

The distinction supports incremental research and preserves the meaning of a backtest.

## Consequences

- Event studies and strategy backtests need distinct inputs and clearly labeled outputs.
- Descriptive returns cannot establish achievable trading profitability.
- Strategy rules and assumptions must be versioned before their evaluation.
- Scenario-specific parameters and thresholds remain unresolved where documented.

## Links / References

- [Canonical terminology and research entities](../architecture/domain-model.md)
- [Research protocol and strategy/evaluation responsibilities](../domains/research/methodology.md)
- [Product roadmap](../project/roadmap.md)
- [Product scope](../project/scope.md)
