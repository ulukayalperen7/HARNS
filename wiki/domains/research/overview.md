# Deterministic research

## Purpose and scope

Find the calculation contract, reproducible command and statistical boundary for a
retained study or backtest. The [frozen study profiles](evaluation/study-profiles.md)
record the input rules used to validate several research paths.

## Modules

| Page | When to read |
| --- | --- |
| [Methodology](methodology.md), [commands](commands.md) and [report packages](report-packages.md) | Choose a scenario, originate or replay a pinned run, or export its report |
| [Weekday analysis](events/weekday-analysis.md) and [outcome rates](events/outcome-rates.md) | Understand calendar patterns, event denominators and complete outcomes |
| [Technical analysis](events/technical-analysis.md), [event catalogue](events/technical-events.md) and [indicators](events/technical-indicators.md) | Check signal definitions, windows, excluded observations and indicator settings |
| [Backtest engine](backtesting/engine.md) and [portfolio risk](backtesting/portfolio-risk.md) | Review fills, cost treatment, fixed sleeves and shared-cash order admission |
| [Historical evaluation](evaluation/bist-study-results.md) and [cohort and index](evaluation/cohort-and-index.md) | Inspect reproducible results, their source limitations and benchmark definitions |
| [Strategy comparison](evaluation/strategy-comparison.md) | Inspect the frozen A–E experiment and parameterized backtest admission |
| [Quarterly release study](evaluation/quarterly-releases.md) and [sector filings](evaluation/sector-filings.md) | Inspect source-backed event and peer comparisons |
| [Statistics](evaluation/statistics.md), [market regimes](evaluation/market-regimes.md), [strategy metrics](evaluation/strategy-metrics.md) and [stability](evaluation/strategy-stability.md) | Interpret sample splits, uncertainty, regime grouping and reproduced ledger diagnostics |

## Rules and verification

Reproduce calculations from exact snapshots and parameters. Separate detection time
from forward outcomes and leave missing observations visible. Validate against
[independent deterministic checks](evaluation/retained-study-checks.md).

## Source anchors

[Analytics](../../../src/harns/analytics/) · [application](../../../src/harns/application/)
· [test suite](../../../tests/)
