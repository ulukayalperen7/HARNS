# Review against the CSE-481 project brief

The reference is *Integrated BIST 100 Agentic Financial Analytics Harness*, sections 1–39 of the 16-page Engineering Economics project brief. Section 36 on page 14 lists the final deliverables. This review compares that list with the delivered reports, their manifests, the implementation and the recorded rehearsals. A project scope decision documents what the team delivered. Instructor acceptance of a substitution requires separate evidence.

**Verdict.** The project is ready for a descriptive research demonstration. Four
deliverables still have material acceptance gaps: quarterly fundamentals, the full
stateful MCP workflow, comparable strategy backtests, and the classroom delivery.
The remaining reports also carry explicit limits on historical source verification.
The brief supplies no grading weights for translating these findings into a grade.

| §36 deliverable | Finding | Evidence or outstanding requirement |
| --- | --- | --- |
| Python source and environment | Present | The [setup guide](../../cross-cutting/development/local-development.md) and [experiments](../../../experiments/) identify the runtimes, input workspaces and commands. |
| Fixed universe and sector map | Present | The [cohort](cohort-and-index.md) contains all 30 instruments. Revalidation of historical membership at each run remains a separate requirement in §5. |
| Structured and unstructured feature dictionary | Delivered for course workflows | The [packaged dictionary](../../../src/harns/data/report_dictionary.json) describes 164 fields and field families, with units and meanings for financial, timing, speech and evidence data. |
| Technical event report | Demonstrated descriptively | The [regime analysis](../../domains/research/evaluation/statistics.md) evaluates prior XU100 trend and volatility on ASELS and THYAO. ASELS had three completed holdout events in each volatility group. |
| Sector catch-up report | Demonstrated descriptively | [Six sector pairs](../../domains/research/evaluation/sector-filings.md) cover research and holdout periods with hits, continued lag and censored outcomes. Continued lag is measurable. Its structural cause is unidentified. |
| Weekday report | Demonstrated descriptively | [Two-stock replication](../../domains/research/evaluation/statistics.md) includes prior trend, volatility and held-out periods alongside costs and unconditional returns. Neither stock had a selected high-volatility week. |
| Quarterly fundamentals and price reaction | Partial | Eleven TUPRS filings give 33 reaction windows. [Eight quarterly margin changes](../../domains/research/evaluation/sector-filings.md) support grouping by margin and prior price direction. Original publication vintage, independent expectations and acceptance of KAP as a Fintables substitute remain open. |
| Macro and contextual integration report | Delivered with source limitations | The [integration report](macro-context-report.md) reproduces FX and macro admission, compares a new audio transcription to publisher captions and checks the spoken half-point change against the Fed rate table. Original availability, full macro vintage coverage and instructor approval of the commentary source remain open. |
| MCP definitions and stateful harness | Implemented with scope gaps | The [tool and state audit](../../domains/harness/mcp-tools.md) covers 14 public MCP tools. Two real CLI backtests reproduced their risk decisions. Direct speech and backtest MCP operations and one complete §23 workflow through risk, explanation and human review remain open. |
| Decision log and replay | Demonstrated | Retained evidence, an authenticated human disposition, closure and replay are recorded in the [harness comparison](../../domains/harness/harness-comparison.md). |
| Backtests and benchmarks | Partial | The [delivery report](delivery-report.md) contains measured buy-and-hold, A and B results. C and D lack qualifying inputs and E has no historically admissible return. A common empirical comparison across all variants remains open. |
| Agent-harness experiment comparison | Single-case demonstration | The [fixed-base trial](../../domains/harness/harness-comparison.md) gives A the raw levels as text, B an MCP measurement, C ordered state, D checked evidence and E an authenticated closure. The runner chooses the calls. E measures replay of a real human decision. |
| Final technical report and classroom demonstration | Partial | A [technical delivery report](delivery-report.md) and [native rehearsal](desktop-acceptance.md) exist. Classroom presentation and formal submission have no recorded confirmation. |

The strict and descriptive packages each contain four mandatory scenario views. The manifest records scenario presence, course completeness and historical eligibility independently. The strict reports withhold measurements when sources fail admission. The descriptive results can be presented with their exclusions. Neither a positive return nor a statistically significant pattern is a condition for a valid empirical report.

## Remaining acceptance evidence

- Historical BIST membership, publication instants and first-release financial and macro data are needed to certify historical availability. Independent expectations would support a surprise study.
- A common realized A–E performance comparison requires comparable issuer inputs and context admitted at the simulated decision times. The stored results show which stages withheld a ledger.
- Instructor approval of source substitutions and the commentary selection, live classroom delivery and formal submission require external confirmation.

Section 19 treats market prediction with machine learning as optional. The group's model adaptation is documented separately in the [training evaluation](../../domains/harness/model-training-and-evaluation.md). Windows execution and macOS notarization are product release checks outside the §36 list.
