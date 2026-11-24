# TUPRS release-window strategy comparison

The five variants use the same TUPRS prices, dates, initial capital, order sizing and costs. This is a retrospective case selected for the overlap of public filings, macro releases, and a dated policy speech. It covers 19 exchange sessions from October 7 through November 1, 2024, between the CBRT's October 4 September-price report and the next monthly release. It is separate from the EREGL strategy run. The strategy definitions and equity series belong to this case.

## What was public before the first order?

- The August 5 KAP consolidated filing supplies a standalone-quarter net margin of 2.6591%, down 2.5245 percentage points year over year. The issuer's Q2 presentation reports a net cash position. A market notice announced the presentation in August. The retained slide file bears an October 1 footer, so admission uses the later date. The next quarterly filing was on November 5. [KAP 1321133](https://www.kap.org.tr/tr/Bildirim/1321133) · [Release notice](https://www.kap.org.tr/tr/Bildirim/1321192) · [Issuer presentation, p. 16](https://www.tupras.com.tr/assets/uploads/yatirimci-iliskileri/sunum/tupras-2C24-telekonferans-sunumu.pdf)
- The CBRT September 19 decision kept the repo rate at 50%. Its October 17 decision confirmed that rate and is used from the following session. The October 4 CBRT price report gives TurkStat's September headline CPI changes of 2.97% monthly and 49.38% year over year. The backtest uses the annual reading throughout the bounded release window. [September policy decision](https://www.tcmb.gov.tr/wps/wcm/connect/03bfc9f6-5b55-4d90-8550-be9c0664a48f/DUY2024-51.pdf?MOD=AJPERES) · [October decision](https://www.tcmb.gov.tr/wps/wcm/connect/055b667d-9ced-4586-8b00-25d09dd3aba6/DUY2024-56.pdf?MOD=AJPERES) · [September prices, p. 1](https://www.tcmb.gov.tr/wps/wcm/connect/bf695773-8a98-42c6-8e6a-93204dfc93cc/mpriceseptember24.pdf?MOD=AJPERES)
- The US September 18 FOMC announcement cut its target by 50 basis points to 4.75–5%. Chair Powell's September 30 prepared remarks confirm the magnitude and qualify the future policy path. The documents have explicit release times. Their agreement is a consistency check within one institution. The project selected these official documents for the bounded experiment. The dated remarks have their own release evidence and are independent of the previously rehearsed September 18 video captions. [FOMC statement](https://www.federalreserve.gov/monetarypolicy/files/monetary20240918a1.pdf) · [September 30 speech](https://www.federalreserve.gov/newsevents/speech/files/powell20240930a.pdf)
- BIST exchange bulletins provide executed daily OHLC for TUPRS, PETKM and SASA. The peers match the selected course disclosure comparison. Their median is a comparator for adjacent industrial exposures, which differ from TUPRS's operations. Prices use original exchange units with no back adjustment. The September 27 TUPRS corporate-action row is the initial warmup level. All evaluated returns start at or after that close. A further corporate-action flag or an absent equity row blocks the experiment. The two October archives containing a zero-padded trading-method field preserve their original bytes. [Official BIST archive example](https://www.borsaistanbul.com/data/thb/2024/10/thb202410071.zip) · [Public source manifest](../../../../src/harns/data/course_strategy_sources.json)
- USD and EUR use CBRT indicative buying rates, normalized by the reported unit. First entry evaluation uses October 3 and 4. The October 28 half-day has no archived FX quote. The last two available fixings remain visible with their dates. Any latest fixing older than five calendar days blocks the run. [October 4 fixing](https://www.tcmb.gov.tr/kurlar/202410/04102024.xml)

## Signals and execution

The first six closing observations run from September 27 through October 4. At session T the decision uses prices and FX through the preceding session, together with documents dated strictly before T. The existing daily execution engine applies that decision at the open of T+1. This deliberately leaves an extra session boundary after the observed closing prices. No intraday availability clock is imputed. TUPRS starts flat with TRY 100,000. Entry invests available cash in whole units. Commission is 10 basis points and adverse slippage is 5 basis points on each fill. A failed signal exits at the next open. Term-end open holdings are marked to market. Dividends, cash interest and short positions are excluded.

| Arm | Required conditions |
|---|---|
| A | The last close exceeds its five-session moving average. |
| B | A and the target's five-session return is at least the two peers' median return. |
| C | B and the latest standalone-quarter net margin is positive and the issuer reports net cash. |
| D | C, domestic repo exceeds trailing annual CPI, Fed upper bound is at most 5%, and neither USD nor EUR appreciated more than 2% between the latest two available fixings. |
| E | D and the dated easing decision agrees with the magnitude reported in the prepared speech, which explicitly qualifies the future policy path. |

Each condition is a declared educational rule. Interest minus trailing inflation is an observed nominal-policy versus realized-inflation comparison. It supplies no forecast of the real interest rate. Prices, quantities and financial calculations stay outside the language model.

## Results

| Arm | Net return | Max drawdown | Annualized Sharpe | Fills | Closed trades | Win rate | Net minus TUPRS hold | Net minus gross XU100 | Net minus peer hold |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A | −4.83% | 6.06% | −4.74 | 7 | 3 | 33.3% | +1.81 pp | −1.87 pp | +2.96 pp |
| B | −3.39% | 4.64% | −3.41 | 5 | 2 | 50.0% | +3.26 pp | −0.43 pp | +4.41 pp |
| C | −3.39% | 4.64% | −3.41 | 5 | 2 | 50.0% | +3.26 pp | −0.43 pp | +4.41 pp |
| D | −3.39% | 4.64% | −3.41 | 5 | 2 | 50.0% | +3.26 pp | −0.43 pp | +4.41 pp |
| E | −3.39% | 4.64% | −3.41 | 5 | 2 | 50.0% | +3.26 pp | −0.43 pp | +4.41 pp |

The target buy-and-hold returned −6.64% net. A passive two-stock portfolio that initially allocated TRY 50,000 each to PETKM and SASA returned −7.79% net. XU100 declined 2.96% from the first open to the last close. A separate hypothetical whole-index-unit calculation with the same capital and costs returned −2.85%, including the effect of idle cash. XU100 uses the pinned Yahoo index snapshot; the gross index level is not a directly investable unit.

The fundamental, macro and context conditions passed at every decision. Their ledgers therefore match B exactly. The sector condition removed two fills relative to A. Every arm lost money. A chronological sensitivity restarted capital and positions on October 21, preserving only lagged inputs for warmup. Each arm returned −1.64% in the remaining sessions. The 19-session window and the inspected second half cannot establish independent predictive performance. The Sharpe calculation assumes 252 sessions per year and zero daily cash return. Small sample annualization magnifies differences.

## Reproduction

Use an isolated copy of the course calibration SQLite workspace and its immutable artifacts. The public acquisition index pins raw source bytes, URL, source date and normalized PDF extraction hashes. Poppler's `pdftotext` is required only for staging. A workspace with all verified artifacts replays offline without an external PDF reader. The source snapshots identify the instruments and supplementary long history. The A–E ledger uses the separate BIST raw price records.

```sh
python experiments/strategy-evaluation/compare_arms.py "$workspace" --stage --archive "$source_archive" > "$private/comparison.json"
python experiments/strategy-evaluation/compare_arms.py "$workspace" > "$private/replay.json"
cmp "$private/comparison.json" "$private/replay.json"
```

Omit `--archive` during staging to request absent bytes from the pinned public URLs. If a provider changes the bytes, exact replay requires the retained source artifact. The per-document normalized extract must also match its pinned digest. The retained result records the 51 sources, feature inputs, decisions, fills, daily equity, metrics and passive benchmark legs. An independent cash-and-quantity calculation using the original BIST opens and closes reproduced all 95 arm-by-session equity marks and all 27 fills. The complete second run matched the original JSON bytes (SHA-256 including the terminal newline, `b6567cae80b8ad164785bb4c7ae6f139864f554504cc15341b402293f60c924e`). The first-morning preview is hash-linked to the measured report.

The reports attest to dated publisher releases and exchange sessions. They do not certify the historical identity of every archive byte, cutoff-time provider revisions, or formal approval of a commentary substitution. Strict historical certification remains separate. [Regime and full-cohort analyses](market-regimes.md)

## Parameterized price arms

The existing MCP workflow accepts a `strategy` object on `preview_course_study`.
Set `target` and `benchmark` to snapshot UUIDs and `peers` to one to eight
distinct equity snapshot UUIDs. The caller declares peers explicitly. Use members
of the intended frozen universe and preserve that selection in the study record.
The benchmark must use index points. All inputs must match the TRY BIST daily
price contract. The request also accepts `start`, `as_of`, `initial_cash`,
`commission_bps`, `slippage_bps`, and an explicit `descriptive` flag. Cash and
costs are decimal strings. The workflow requires six scheduled sessions before
the window and complete in-window coverage. It retains source fingerprints,
quality exclusions, benchmark comparisons, decisions, fills and risk outcomes.

Run `preview_course_study`, `run_backtest`, then `explain_course_study` with the
same study UUID. The preview records the requested drawdown limit. In descriptive
mode A and B use the same five-session rules and execution engine as the frozen
experiment. The benchmark comparisons include target buy-and-hold, gross index
return and equal-cash peer sleeves. Pending final-session signals remain in the
ledger without a fill beyond the cutoff.

The optional `strategy.evidence` object provides `issuer_path`, `releases`,
`macro`, and `context`. Each reference uses the retained `key`, `digest`, and
`size` contract. Empty arrays and a null context declare unavailable sources.

- C takes each release's KAP `disclosure` evidence reference, issuer
  `transcription` manifest reference and offset-aware `assumed_available_at`.
  HARNS checks the KAP issuer path and ticker against the enrolled target. It
  reproduces the standalone-quarter TRY consolidated net margin and requires a
  single matching period-end net-debt measure with a pinned definition page.
  Negative net debt represents net cash. The selected release must be available
  from a previous day, and the transcription cannot precede the displayed KAP
  publication under the market clock assumption. A positive margin or an EBITDA
  leverage ratio alone supplies incomplete evidence.
- D takes `macro` rows with `decision_day` and `bundle`. The existing macro
  verifier must reproduce a descriptive bundle at 09:00 Istanbul for each
  decision session. The rule uses prior-day policy and inflation evidence and
  the last two paired prior-day USD/EUR indicative buying fixings. The latest
  fixing must be within five calendar days. D applies the frozen repo-versus-CPI,
  Fed upper bound and FX-change thresholds after C.
- E accepts an optional retained `context` selection report for provenance.
  The current context pipeline produces observed source claims. E requires a
  verified, time-bound easing decision and a corroborated, approved speech claim
  with its reported change and conditional policy path. The claim-verification
  and approval contract is still missing. Context references never activate E.

Unknown evidence on any decision withholds the affected arm and its dependent
arms. Valid evidence that fails a rule produces a normal decision to stay out
or exit. Strict mode withholds all arms because the current source contracts
lack certified historical availability. Omit `strategy` to replay the original
frozen profile.
