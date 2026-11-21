# Review against the CSE-481 project brief

The reference is *Integrated BIST 100 Agentic Financial Analytics Harness*, sections 1–39 of the 16-page Engineering Economics project brief. Section 36 on page 14 lists the final deliverables. This review compares that list with the delivered reports, their manifests, the implementation and the recorded rehearsals. A project scope decision documents what the team delivered. Instructor acceptance of a substitution requires separate evidence.

**Verdict.** The course packet includes the technical report, five native report
captures, narrated demonstration, source archive and reproducible experiments.
The bounded TUPRS study exercises all five strategies through the same execution
engine. Codex independently verified the five returns and risk decisions and accepted the
explanation for descriptive classroom use. The presenter delegated technical review
and did not issue a personal disposition. Classroom attendance and
submission to the course are separate from producing the offline packet.

| §36 deliverable | Finding | Evidence or outstanding requirement |
| --- | --- | --- |
| Python source and environment | Present | The [setup guide](../../cross-cutting/development/local-development.md) and [experiments](../../../experiments/) identify the runtimes, input workspaces and commands. |
| Fixed universe and sector map | Present | The [cohort](cohort-and-index.md) contains all 30 instruments. Revalidation of historical membership at each run remains a separate requirement in §5. |
| Structured and unstructured feature dictionary | Delivered for course workflows | The [packaged dictionary](../../../src/harns/data/report_dictionary.json) describes 164 fields and field families, with units and meanings for financial, timing, speech and evidence data. |
| Technical event report | Demonstrated descriptively | The [regime analysis](../../domains/research/evaluation/statistics.md) evaluates prior XU100 trend and volatility on ASELS and THYAO. ASELS had three completed holdout events in each volatility group. |
| Sector catch-up report | Demonstrated descriptively | [Six sector pairs](../../domains/research/evaluation/sector-filings.md) cover research and holdout periods with hits, continued lag and censored outcomes. Continued lag is measurable. Its structural cause is unidentified. |
| Weekday report | Demonstrated descriptively | [Two-stock replication](../../domains/research/evaluation/statistics.md) includes prior trend, volatility and held-out periods alongside costs and unconditional returns. Neither stock had a selected high-volatility week. |
| Quarterly fundamentals and price reaction | Demonstrated for TUPRS | [Eleven publisher-timed KAP releases, Fintables data and dated forecasts](../../domains/research/evaluation/quarterly-releases.md) link quarterly fundamentals and observed surprises to 33 market and peer reaction windows. Annual and standalone quarter measures retain their different bases. |
| Macro and contextual integration report | Delivered with source limitations | The [integration report](macro-context-report.md) reproduces FX and macro admission, compares a new audio transcription to publisher captions and checks the spoken half-point change against the Fed rate table. Original availability, full macro vintage coverage and instructor approval of the commentary source remain open. |
| MCP definitions and stateful harness | Executed through human review | The [course workflow](../../domains/harness/mcp-tools.md#course-mcp-and-state-machine-coverage) binds the strategy preview, five backtests, drawdown gate and explanation in order. A fresh MCP connection replayed the results. Authenticated closure is implemented and exercised with a test reviewer. The real portfolio episode carries a separate delegated AI technical review in the course packet. |
| Decision log and replay | Demonstrated | Retained evidence, an authenticated human disposition, closure and replay are recorded in the [harness comparison](../../domains/harness/harness-comparison.md). |
| Backtests and benchmarks | Demonstrated | The [same-window comparison](delivery-report.md#same-window-ae-backtest) measures A–E, target buy-and-hold and a costed XU100 proxy across the same TUPRS dates. The EREGL study independently demonstrates what happens when admissible inputs are missing. |
| Agent-harness experiment comparison | Single-case demonstration | The [fixed-base trial](../../domains/harness/harness-comparison.md) gives A the raw levels as text, B an MCP measurement, C ordered state, D checked evidence and E an authenticated closure. The runner chooses the calls. E measures replay of a real human decision. |
| Final technical report and classroom demonstration | Offline deliverables prepared and exercised | The [technical report](delivery-report.md), PDF slides and narrated native-window presentation accompany five independently reopened reports, the source archive, scenario packages and checksums. Attendance and formal hand-in require presenter confirmation. [Reproduction](../../../experiments/acceptance/forms.md#offline-classroom-presentation) |

The strict and descriptive packages each contain four mandatory scenario views. The manifest records scenario presence, course completeness and historical eligibility independently. The strict reports withhold measurements when sources fail admission. The descriptive results can be presented with their exclusions. Neither a positive return nor a statistically significant pattern is a condition for a valid empirical report.

## External confirmation and interpretation limits

- The TUPRS episode has a completed delegated AI technical review. Its native human-disposition field is empty by presenter choice. The authenticated decision in the earlier EREGL episode belongs to that episode.
- The assignment calls for instructor-approved commentary. The Fed material is a documented project choice. The packet contains no instructor endorsement or classroom attendance record.
- Public document dates, filing clocks and selected archival evidence support the bounded studies. Comprehensive original-vintage certification and constituent membership at every historical date remain unverified. The return comparisons are descriptive and use selected windows.
- The classroom presentation and technical packet are available for hand-in. No course portal or recipient is specified in the brief.

Section 19 treats market prediction with machine learning as optional. The group's model adaptation is documented separately in the [training evaluation](../../domains/harness/model-training-and-evaluation.md). Windows execution and macOS notarization are product release checks outside the §36 list.
