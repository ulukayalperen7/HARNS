# Implementation status

This page summarizes supported capabilities. See the [product checklist](product-checklist.md)
for open product work and [course acceptance](course/overview.md) for demonstration and source requirements.

| Area | Current capability | Owning documentation |
| --- | --- | --- |
| Market data | Dated instruments and cohorts, retained OHLCV captures, BIST sessions, source validation and explicit quarantine. SQLite stores immutable research references and local artifacts. | [Market data](../domains/market-data/overview.md) |
| Research | Controlled catch-up, weekday, technical reversal, disclosure reaction and FX-stock studies. Supports cutoff checks, incomplete-window accounting and retained report replay. | [Research](../domains/research/overview.md) |
| Fundamentals and context | KAP evidence, issuer-reported and guarded derived metrics, macro bundles, local news and transcript import. Publication history and accounting basis govern where each input is eligible. | [Issuer metrics](../domains/market-data/issuer-metrics.md) · [Macro context](../domains/market-data/macro-context.md) · [Context ingestion](../domains/market-data/context-ingestion.md) |
| Backtests | Frozen TUPRS A–E comparison, parameterized A–D with admitted inputs, benchmarks and portfolio replay. Strategy E on new windows requires eligible contextual claims. | [Strategy comparison](../domains/research/evaluation/course-strategy-comparison.md) · [Portfolio risk](../domains/research/backtesting/portfolio-risk.md) |
| Harness | Typed MCP tools, durable operations, scoped model routing, verified structured claims and authenticated macOS review. Closed episodes can be reopened without inference. | [MCP tools](../domains/harness/mcp-tools.md) · [Study operations](../domains/harness/study-operations.md) · [Harness policy](../domains/harness/ai-policy.md) |
| Desktop | Markets, charts, watchlist, saved filters, descriptive holding valuation, chat and saved conversations, sources, studies and History. The macOS arm64 build has mounted-startup evidence. | [Desktop](../domains/desktop/overview.md) · [Release gates](course/desktop-acceptance.md#release-gates) |
| Models | Local study workers and configurable remote bf16 or NF4 inference for the pinned Qwen base and PEFT adapter. Synthetic evaluation and offline macOS probe results are retained. | [Runtime](../domains/harness/runtime.md#study-model-selection) · [Model evaluation](../domains/harness/model-training-and-evaluation.md#measured-pilot) |

Strict studies withhold measurements when source eligibility cannot be established.
The [data readiness record](course/data-readiness.md) tracks the affected cases and
the [course delivery report](course/delivery-report.md) records the descriptive results.
