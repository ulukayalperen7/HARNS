# Causal technical event study

`analytics.technical_events.analyze_technical_events` composes the shared indicator and
trend calculators into22 fixed event families. It runs no network, model or storage code.
The focused lower-band sample-question report remains in `reversal`; this catalogue owns
the broader multi-family comparison.

| Family | Completed-bar detection |
|---|---|
| Bollinger lower/upper | Low<=current lower band / high>=current upper band |
| Middle continuation/rejection | Prior close above/prior middle and current range touches/current close above middle; symmetric below/below rejection |
| RSI trough/peak | Strict extremum at t-1, confirmed from t-2,t-1,t on t; ties disqualify |
| KAMA price cross | Prior close on/below KAMA and current above, or symmetric downward cross |
| KAMA slope change | Adjacent nonzero slopes have opposite signs |
| KAMA persistence | First bar reaching3 consecutive strictly positive/negative slopes by default; flat/missing resets |
| Supertrend flip | Two available adjacent directions differ |
| Cloud breakout | Prior close on/below displayed upper boundary, current above; symmetric lower-boundary downward breakout |
| Cloud rejection | Prior close outside a cloud side, current range touches that side's boundary, current close remains outside |
| Cloud return | Prior close outside, current close within inclusive cloud; no forward directional hypothesis assigned |
| Support/resistance touch | Current range contains most recent pivot level confirmed strictly before today |

Up/down are declared hypotheses for evaluating price movement, not advice or established
reversals. Pivot detection and confirmation dates remain distinct. Missing scheduled OHLC
resets indicators, KAMA slope/streak and carried support/resistance. History before the
study start may warm features. Future bar values never affect earlier event membership.

## Outcomes and samples

Default windows are1/3/5/10 scheduled sessions after detection. Anchor at detection close.
Retain endpoint raw return and direction-adjusted endpoint movement separately from the
maximum favorable/adverse subsequent **close** movement and any favorable close within
the window. This does not measure intraday extrema, fills or executable short profits.
Missing intermediate OHLC invalidates the whole window. Incomplete windows retain nulls.

Every family includes all-events and high-volume cohorts; relative volume>=1.5 is the
default confirmation. Unknown volume remains unknown and is counted independently of
false. Include zero-event family/cohort rows. Full/in-sample/out-of-sample summaries use
an explicit start/split/cutoff. In-sample outcomes reaching the split are unavailable;
their counts are distinguished from missing-price and incomplete-cutoff windows.

Lower-band touches additionally include confirmed-RSI-trough/high-volume and bearish-
Supertrend/below-cloud cohorts, with explicit RSI confirmation/pivot metadata and unknown
condition counts. Default configuration yields 552 summary rows. The focused lower-band
calculator independently checks their full-period counts and completed outcomes.

Summaries report counts, endpoint/within-window successes, raw mean/median, directional
mean and small-sample flags. A sensitivity sample greedily selects earliest completed
closed windows with no shared endpoint and reports its count/mean/hit-rate reference.
This does NOT establish independent observations or remove regime/autocorrelation bias.
Wilson bounds are nominal independent-Bernoulli references, not validated confidence
intervals for these dependent market events. No p-values, significance, stability,
optimized thresholds or stronger financial conclusion is claimed. Multiple families,
cohorts, periods and horizons remain multiple comparisons; Holm receives no fabricated
p-values. Unavailable-feature day counts are not event-trial denominators.

## Stored command

```shell
uv run --locked harns technical-events --snapshot SNAPSHOT_UUID \
  --start 2024-01-01 --split 2026-01-01 --as-of 2026-09-10 \
  --horizons 1 3 5 10 --high-volume-ratio 1.5 --persistence 3 \
  --min-sample 20 --descriptive --artifacts /private/research/artifacts
```

Uses the local SQLite workspace and the snapshot/calendar/price/volume quality gates. Strict
mode blocks unverified historical inputs. Explicit descriptive mode retains assumptions,
false point-in-time eligibility and INCONCLUSIVE assessment. Reports pin configuration,
indicator/calculation versions, calendar and input snapshot. Repeated identical attempt
IDs reuse the published run; changed outputs/configurations conflict. `replay` displays
the original stored artifact without provider/model calls. Reports are bounded16MiB.

This completes the declared event-family calculation catalogue; source identity/price
coverage, additional regime/stability evaluation, broader course reports and strategy
performance remain separate work. No harness integration or model training is included.
