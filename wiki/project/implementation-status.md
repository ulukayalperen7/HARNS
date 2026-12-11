# Implementation status

## Implemented and covered by existing checks

| Area | Capability | Contract |
| --- | --- | --- |
| Data acquisition | Dated instruments and selections, retained daily prices, BIST calendars, provider validation and quarantine. Captured bytes, provenance and revisions are linked to workspace records. | [Market data](../domains/market-data/overview.md) |
| Research | Technical indicators, event and weekday studies, sector comparison, disclosure reactions, FX/stock association and deterministic cross-instrument studies. Registered lead–lag and correlation-regime tools use explicit price snapshots. | [Research](../domains/research/overview.md) · [MCP tools](../domains/harness/mcp-tools.md) |
| Strategies | Historical simulation with costs and risk reporting, fixed A–E evaluation, parameterized A–D and portfolio replay over selected historical inputs. | [Backtesting](../domains/research/backtesting/engine.md) · [Portfolio risk](../domains/research/backtesting/portfolio-risk.md) |
| Harness | Controller-owned research plans, scoped MCP authorization, durable operations, evidence verification, and recorded review and replay for supported workflows. | [Runtime](../domains/harness/runtime.md) · [Harness policy](../domains/harness/ai-policy.md) |
| Desktop | Local SQLite workspace, charts, watchlists, filters, source views, study forms, history, chat and saved conversations. A macOS arm64 package has mounted-startup evidence. | [Desktop](../domains/desktop/overview.md) · [Release verification](../domains/desktop/release-verification.md) |

## Bounded or partially verified

- **Source coverage.** Selected KAP disclosures and financial metrics, FX, macro
  data and imported context can support research when their publication, revision
  and comparability requirements are met. The present instrument directory uses a
  frozen BIST selection. Strict studies withhold measurements when eligibility
  cannot be established. [Data validation evidence](../domains/market-data/validation-evidence.md)
- **Strategy evidence.** Variant E on new windows requires eligible contextual
  claims. The frozen comparison exercises one selected period. [Strategy evaluation](../domains/research/evaluation/strategy-comparison.md)
- **Model support.** Pinned Qwen profiles run through Apple Silicon MLX, a Windows
  CPU study worker, and configured remote inference. Retained results cover specific
  builds, inputs and tasks. They leave fresh-question accuracy and broader runtime
  compatibility open. [Model evaluation](../domains/harness/model-training-and-evaluation.md)
- **Distribution.** Clean-host Windows GUI and offline model acceptance and
  macOS Developer ID signing and notarization still need separate evidence.
  [Release gates](../domains/desktop/release-verification.md#release-gates)

## Planned

Additional asset classes, data providers, and compatible model integrations
are tracked in the [roadmap](roadmap.md).
