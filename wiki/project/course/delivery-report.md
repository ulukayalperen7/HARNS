# HARNS course delivery report

HARNS answers bounded BIST research questions from retained prices, disclosures
and macro observations. Its Python calculators produce the financial values.
SQLite retains study identities, workflow transitions and review records. The
local model interprets selected evidence. A deterministic verifier checks the
answer before publication. The declared research cohort has 30 stocks. Each
report identifies the smaller set of instruments and dates it actually used.
[Question definitions](question-contracts.md) · [Data dictionary](../../domains/market-data/data-dictionary.md)

The [independent review against the assignment brief](brief-review.md) maps all 13 final deliverables to the available evidence and remaining gaps.

## Four scenario reports

The private `t16/course-delivery/final-reports/descriptive/README.md` and `t16/course-delivery/final-reports/strict/README.md`
index the readable reports and exact source JSON. Each directory contains 21 files,
including the four A–D strategy performance views. Source reproduction preceded
export. Repeating the export from a separate SQLite backup and artifact copy gave
identical files. [Package contents and manifest hashes](../../domains/research/report-packages.md#t16-course-exports)

| Report | Descriptive observation through 10 September 2026 |
|---|---|
| Retail catch-up | MAVI had the largest measured 20-session lag against the selected BIMAS/MGROS/MAVI median. Its mean subsequent five-session relative return changed sign when individual calendar quarters were omitted. |
| THYAO weekday pattern | The full pattern occurred in 5 of 18 completed selected research weeks and 0 of 3 chronological holdout weeks. |
| ASELS lower-band touches | Of 34 complete five-session windows, 30 had a positive close during the window and 24 had a positive fifth-session endpoint. |
| TUPRS disclosure reactions | Eleven statements yielded 33 complete windows at horizons of one, five and 20 sessions. The mean index-relative return at one and five sessions changed sign across quarter omissions. |

All four strict reports withheld financial measurements. A fifth question used
660 paired EREGL/USD returns and had a descriptive Pearson correlation of −0.1471.
These selected and sometimes overlapping observations limit inference.
[Five-question rehearsal](deterministic-acceptance.md) · [Quarter sensitivity](../../domains/research/evaluation/statistics.md#course-scenario-sensitivity)

### Robustness of the four scenarios

The six eligible sector pairs produced 44 chronological holdout lag signals with a
20-session lookback. At the 20-session endpoint, 18 targets beat their peers, 21
continued to lag and five lacked a complete outcome. For TUPRS, eight of eleven
filings supported a same-quarter year-over-year net-margin comparison. The only
filing combining a rising margin with a falling prior stock price underperformed
XU100 by 5.00 percentage points over five sessions. One release cannot establish a
general relationship. [Event definitions and complete tables](../../domains/research/evaluation/sector-filings.md)

For ASELS lower-band events, two of three fifth-session closes rose in each of
the two holdout volatility groups. THYAO recorded no complete weekday pattern
in three holdout weeks. Neither weekday study had a selected high-volatility
week. [Regime comparisons and sample sizes](../../domains/research/evaluation/statistics.md)

### Quarterly statements, publication times and expectations

The [quarterly release study](../../domains/research/evaluation/quarterly-releases.md)
anchors eleven TUPRS notifications on KAP's published clock. Eight releases support
standalone-quarter year-over-year comparisons and three support quarter-on-quarter
comparisons on a common price basis. Dated Fintables analyses and contemporary
forecasts supply distinct records. In 2024 Q2 actual net income exceeded consensus
by 33.80%. In 2026 Q1 it fell short by 2.58%. Neither observation supports a general
claim that earnings surprises predict returns. A byte-identical public archive of
the November 2024 issuer presentation provides an additional, contemporaneously
dated check of the Q3 EBITDA margin (7.70% versus 16.95% a year earlier).

## Strategy comparison

The EREGL comparison spans 1 January 2024 through 10 September 2026. Each full
ledger starts with TRY 100,000. Available strategy and benchmark returns include
executed costs. The inspected 2026 partition is chronological. Exploration and
repeated inspection preclude a claim of an untouched trading holdout.

| Strategy | Inputs or gate | Full-window descriptive return |
|---|---|---:|
| Buy and hold | Same target and execution conventions | +88.48% |
| A | SMA crossover | +24.09% |
| B | A with sector-relative admission | −13.63% |
| C | B with issuer margin and leverage changes | Unavailable. Three B entries lacked the required issuer evidence. |
| D | C with dated FX, rates and inflation conditions | Unavailable. The required C ledger was withheld. |
| E | Context provenance and admission | Unavailable. The project selected two Fed items for descriptive source inspection. |

Over the full EREGL window, XU100 returned +90.84% gross. Strategy A returned
+24.09% net of its execution costs, a difference of −66.75 percentage points.
The index comparison uses its published level. A direct investment in the index
with the strategy's fees was not simulated. [Benchmark method and windows](cohort-and-index.md)

The 18 September 2024 FOMC statement supports descriptive context. Its
press-conference captions lack verified first availability. For the EREGL study these inputs exclude historical E trades and strict claims
about original vintages.
The [macro and contextual report](macro-context-report.md) verifies an excerpt of
the official audio against the Fed rate table and records why it cannot support a
historical trade.
9 April 2024 remains a scheduled half-day with 21 missing observations.
Each affected window preserves its exclusion. This EREGL comparison excludes E from its ranking. [Source decision](data-readiness.md#project-decision-for-the-course-delivery) · [Strategy evidence](../../domains/research/evaluation/market-regimes.md#equity-activity-and-price-direction)

### Same-window A–E backtest

A separate retrospective TUPRS study spans 7 October through 1 November 2024.
All five variants start with the same TRY 100,000 and use the same 19 exchange
sessions, fill rules, commissions and slippage. The disclosure, exchange bulletins,
central bank publications and speech inputs carry dates and source digests.

| Variant | Full-window net return | Fills |
|---|---:|---:|
| A, technical | −4.83% | 7 |
| B, add sector comparison | −3.39% | 5 |
| C, add issuer fundamentals | −3.39% | 5 |
| D, add macro conditions | −3.39% | 5 |
| E, add dated Fed statement and speech | −3.39% | 5 |

In this window C, D and E admitted exactly the B trades. They contribute no
observable return difference. The passive target returned −6.64%, the equal-capital peer portfolio −7.79%
and the gross XU100 index −2.96%. An XU100 unit
proxy under the same cost model returned −2.85%. The window and rule design are
retrospective. The results do not demonstrate predictive performance.
[Source dates, individual ledgers, sensitivity and reproduction](../../domains/research/evaluation/course-strategy-comparison.md)

### Integrated strategy workflow

The course MCP server accepts a dated preview before running any backtest. The
executed study bound its input evidence to a 5% maximum drawdown limit. A reached
6.06% peak-to-trough loss and breached it. B through E each reached 4.64% and
stayed within it. The server generated the explanation from the verified ledger
and reproduced it after reconnect. The stage journal binds each ordered action to its evidence.

Codex completed the delegated technical review of study
`90edd04b-e2b8-409e-9994-43a146b984cf` and accepted its numerical explanation
for descriptive classroom use. Starting from the saved decisions and original
exchange bulletins, the review independently recomputed 27 fills, including
commission and slippage, and 95 daily valuations. All five reported returns,
drawdowns and risk decisions matched. Each of the 19 bulletins included TUPRS,
PETKM and SASA in BIST 100. Identical B–E trades provide no evidence of an
incremental benefit from C–E. The packet includes the executable check and a
machine-readable decision bound to the explanation digest. The presenter delegated
this review and did not issue a device-authenticated personal disposition.

[Public tools, review contract and replay](../../domains/harness/mcp-tools.md#course-mcp-and-state-machine-coverage)

## Harness comparison

One EREGL/USD episode used the same base model and seven required numeric fields.
The runner chose the tool operations in advance.

| Arm | Input | Exact numeric fields |
|---|---|---:|
| A | Question parameters and raw stock and FX levels | 0/7 |
| B | Controlled MCP result | 1/7 |
| C | MCP result and lifecycle state | 1/7 |
| D | Selected evidence and claim verification | 7/7 |
| E | Archived interpretation and authenticated closing review | 7/7 |

B and C identified the correlation direction. D also matched all caveats. E
replayed the same answer as D, with the human disposition `REQUEST_MORE_ANALYSIS`.
The verifier rejected an altered pair count in D and E.
[Harness protocol and results](../../domains/harness/harness-comparison.md#measured-outcomes)

## Model adaptation

The course QLoRA adapter and its Qwen3.5-4B base answered the same synthetic
held-out CUDA cases. The 85 cases include correlated variants from ten studies.

| Held-out measure | Base | Course adapter |
|---|---:|---:|
| Exact end-to-end answers | 16/85 | 56/85 |
| Required evidence calls accepted | 25/50 | 50/50 |
| Future-data refusals with the correct reason | 2/10 | 0/10 |

The two refusal regressions were FX cutoff cases. The evaluator withheld evidence
on unauthorized reads. [Training evaluation](../../domains/harness/model-training-and-evaluation.md#measured-pilot)

On five retained MLX interpretation requests, base and adapter each passed 2/5.
Both passed FX. The base also passed weekday and the adapter also passed technical.
In the native app, each passed 3/5 on five new runs. Both passed catch-up in
addition to the cases above. Both failed disclosure in both exercises. These
comparisons measure interpretation with evidence supplied.
[Same-prompt replay](desktop-acceptance.md#same-prompt-offline-comparison) ·
[Native paired results](desktop-acceptance.md#native-base-and-course-adapter) ·
[Tool routing on unfamiliar questions](../../domains/harness/model-training-and-evaluation.md#production-routing-evaluation)

## Classroom demonstration

1. Open **History** in the restored calibration workspace and inspect the THYAO
   weekday report. Show the five complete research patterns, then the zero in
   three holdout weeks. Explain how a week qualifies before discussing frequency.
2. Open the ASELS technical report. Contrast 30 price rises at any point during
   the five-session window with 24 rises at its endpoint across the same 34 windows.
3. Show the retail and filing reports beside the event tables above. Inspect a
   censored sector outcome and explain why three TUPRS filings lack a comparable
   standalone quarter.
4. Open the strict report package alongside its descriptive counterpart. Show the
   source-eligibility decision, then the missing issuer inputs in the strategy
   table. A blocked ledger has no measured return.
5. Open the private harness summary and closing receipt. Show the changed-count
   rejection and the recorded human request for more analysis. The course model
   results above cover a separate five-question and held-out evaluation.

The [native rehearsal instructions](../../../experiments/acceptance/forms.md)
launch all five forms against an isolated restored database and check every visible
report against its reopened copy. Classroom delivery and formal submission require
a record from the presenters.

## Reproduce and inspect

1. Install the locked environment and select a private workspace with the pinned
   SQLite database, referenced artifacts and exported selection indices. [Local setup](../../cross-cutting/development/local-development.md)
2. Run `python experiments/acceptance/reports.py CALIBRATION_WORKSPACE REPORTS_DIRECTORY OUTPUT_DIRECTORY`.
   Read both package manifests, including each source run, digest, cutoff,
   assessment and excluded observations.
3. Reproduce quarter and regime checks using `experiments/strategy-evaluation/evaluate.py` with
   the private `t12/evaluation/selection.json` run IDs and cutoffs. Reproduce the
   fixed-base trial using `experiments/acceptance/harness.py` and its closed FX episode.
4. Use the [frozen model evaluation](../../domains/harness/model-training-and-evaluation.md#reproduce-the-t13-pilot),
   [real external-client sessions](../../domains/harness/mcp-client-validation.md)
   and [desktop acceptance record](desktop-acceptance.md) for inference, client
   recovery, packaging, restoration and platform-specific execution evidence.

The project used AI-assisted software development and technical writing.
Upstream data come from the providers named in each source manifest. Qwen supplied
the base weights, and the project produced the adapter. The native model provided
candidate interpretations. The human disposition in this report comes from its
recorded review. Private source materials and model weights remain outside Git.
Additional platform or release claims require the corresponding executed
acceptance record.
