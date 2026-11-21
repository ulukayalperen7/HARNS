# Review against the CSE-481 project brief

The reference is *Integrated BIST 100 Agentic Financial Analytics Harness*, sections 1–39 of the 16-page Engineering Economics project brief. Section 36 on page 14 lists the final deliverables. This review compares that list with the delivered reports, their manifests, the implementation and the recorded rehearsals. A project scope decision documents what the team delivered. Instructor acceptance of a substitution requires separate evidence.

| §36 deliverable | Finding | Evidence or outstanding requirement |
| --- | --- | --- |
| Python source and environment | Present | The [setup guide](../../cross-cutting/development/local-development.md) and [experiments](../../../experiments/) identify the runtimes, input workspaces and commands. |
| Fixed universe and sector map | Present | The [cohort](cohort-and-index.md) contains all 30 instruments. Revalidation of historical membership at each run remains a separate requirement in §5. |
| Structured and unstructured feature dictionary | Partial | The [packaged dictionary](../../../src/harns/data/report_dictionary.json) covers 24 report entries. The full feature set, including speech and contextual inputs, needs coverage. |
| Technical event report | Partial | The ASELS report includes event families and forward horizons. The published event analysis lacks the rising/falling XU100 and high/low volatility comparisons requested in §13. High trading volume measures a different quantity. |
| Sector catch-up report | Partial | The retail case measures lag and subsequent outcomes. §11 also asks about structural versus temporary lag, comparisons across sectors and periods, and false positives. |
| Weekday report | Partial | THYAO has 5 full patterns in 18 selected research weeks and 0 in 3 held-out weeks. Costs and unconditional returns are available. Regime coverage and stability on further unseen periods remain limited. |
| Quarterly fundamentals and price reaction | Partial | The TUPRS report measures 33 windows for 11 filings. It lacks the full comparison of subsequent reactions by quarterly financial change. Historical publication timing, consistent financial definitions and approval of the KAP substitution for Fintables remain open. |
| Macro and contextual integration report | Partial | [Data readiness](data-readiness.md) documents FX, policy, inflation and two Fed items. Original availability and vintage evidence, an instructor-approved commentary source and an audio-to-transcript demonstration remain open. Captions demonstrate ingestion. The report package lacks a dedicated integration report. |
| MCP definitions and stateful harness | Implemented with scope gaps | The [client validation](../../domains/harness/mcp-client-validation.md) exercises real clients. The review found no exposed direct backtest or speech-feature operation matching the corresponding §22 examples, or a single recorded workflow demonstrating the entire §23 sequence. |
| Decision log and replay | Demonstrated | Retained evidence, an authenticated human disposition, closure and replay are recorded in the [harness comparison](../../domains/harness/harness-comparison.md). |
| Backtests and benchmarks | Partial | The [delivery report](delivery-report.md) contains measured buy-and-hold, A and B results. C and D lack qualifying inputs and E has no historically admissible return. A common empirical comparison across all variants remains open. |
| Agent-harness experiment comparison | Partial | Five arms are recorded for one EREGL case. In §30 arm A receives the data as text. The executed arm received question parameters. E replayed a prior reviewed closure; the runner selected operations in advance. |
| Final technical report and classroom demonstration | Partial | A [technical delivery report](delivery-report.md) and [native rehearsal](desktop-acceptance.md) exist. Classroom presentation and formal submission have no recorded confirmation. |

The strict and descriptive packages each contain four mandatory scenario views. The manifest records scenario presence, course completeness and historical eligibility independently. The strict reports withhold measurements when sources fail admission. The descriptive results can be presented with their exclusions. Neither a positive return nor a statistically significant pattern is a condition for a valid empirical report.

## Work to close first

1. Repeat the harness comparison with the §30 text-data control and document what each arm received.
2. Complete the technical regime comparisons and the sector and weekday coverage checks. Preserve sample sizes and exclusions, including cases with insufficient observations.
3. Obtain comparable quarterly inputs and publication-time evidence, or seek explicit instructor acceptance of the available scope. Document the remaining C–E limitations and the approved commentary evidence in a consolidated integration report.
4. Expand the feature dictionary, then present the reproducible demo and record the submission.

Section 19 treats market prediction with machine learning as optional. The group's model adaptation is documented separately in the [training evaluation](../../domains/harness/model-training-and-evaluation.md). Windows execution and macOS notarization are product release checks outside the §36 list.
