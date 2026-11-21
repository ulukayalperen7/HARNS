# Explicit index-reference conditions

`strategy-market-regimes` groups exactly reproduced A–D net daily strategy and
buy-and-hold returns by prior index trend and volatility. The caller pins an index
snapshot, performance run and thresholds. Full, research and chronological OOS
periods remain separate. This is a descriptive diagnostic, without a trading filter,
portfolio simulation or certification of market, liquidity, macro or exhaustion regimes.

```sh
harns strategy-market-regimes --source-run PERFORMANCE_RUN_UUID \
  --index-snapshot INDEX_SNAPSHOT_UUID --lookback 20 --trend-band .05 \
  --high-volatility .30 --sessions-per-year 252 --descriptive \
  --artifacts PRIVATE_ARTIFACT_DIRECTORY
```

All parameters are explicit. Lookback is2..252 sessions, trend band a fraction in
[0,1), annualized-volatility threshold positive, and annualizer1..366. Strict mode
omits `--descriptive`; the mode must match the performance source. The command
downloads nothing and calls no model. Identical attempts reproduce the same retained
result; `harns replay` reads its immutable bytes.

## Calculation and availability

For return session T, use only the preceding N+1 scheduled index closes, producing
N simple returns ending at T−1. Cumulative change above the positive trend band is
`rising`, below its negative is `falling`, otherwise `range`. Sample standard deviation
uses N−1 and an explicit square-root annualizer. Volatility strictly above the
threshold is `high`, otherwise `normal`; equality remains range/normal.

Current and future closes cannot influence T. Missing intermediate prices are unknown,
without filling or skipping sessions. Archived warm-up closes can precede a partition;
each partition clips its inputs at its own end. Historical close dates alone do not
prove original publication or adjustment availability.

The six groups report counts and arithmetic mean/median strategy and benchmark returns,
plus their paired mean difference. Unknown conditions are counted and excluded. Strategy
and benchmark availability are separate; unavailable vectors retain null measurements.
Returns include the reproduced costs and initial-cash-to-first-close conventions.
Conditional observations are nonconsecutive: no compressed-sample HAC interval,
significance claim, compounding, position simulation or optimization is applied.

The source performance and its strategy chain must reproduce exactly. Index-point prices,
provider-index-activity units, matching currency and a distinct reference instrument are
required. Source and index quality gates remain visible, including per-period diagnostics.
Only source identifiers, fingerprints and artifact references are embedded for the index;
provider quote metadata is excluded. Source artifacts are bounded16MiB, result2MiB,
and each grid10000 sessions. No gate is relaxed or source eligibility upgraded.

## Executed validation

The declared20-session,5% trend-band,30% annualized-volatility,252-session profile
was executed over38 retained sources:30 fixed-cohort A runs and eight A–D strict/
descriptive cases. Independent Decimal checks covered41480 session conditions and3060
group measurements. All four strict cases stayed blocked. Retained98 stability runs
reproduced unchanged after sharing performance-source verification.

These are inspected descriptive results with known source gaps and unverified historical
vintages. The2026 partition is chronological OOS, without an untouched-holdout claim.
This profile does not establish robust annual risk, statistical independence or an edge.

## Equity activity and price direction

`python experiments/strategy-evaluation/evaluate.py WORKSPACE performance RUN_UUID --descriptive`
reproduces the pinned performance and A–D chain. For each return day T, it compares
target share volume at T−1 to the median of the preceding 20 sessions. Ratios at or
below 0.5 indicate low activity, at or above 2 high activity. Missing volume or a zero
reference median yields unknown. A separate comparison labels the T−2 to T−1 close
move as aligned with, opposing, or flat against the move from T−21 to T−2. Missing
scheduled prices withhold both labels. Neither calculation reads T prices or volume.
These observable proxies cannot identify spreads, market depth, causal news events,
macro regimes or trend exhaustion.

Each group reports the signed mean net strategy return minus the paired buy-and-hold
return. Every partition requires both complete verified vectors. On the 30-stock
chronological 2026 A partition, 5,160 stock-session observations split into 171 low,
265 high, 4,609 ordinary and 115 unknown activity observations. For price direction
there were 2,492 opposing, 2,574 aligned and 94 flat observations. These are cohort
coverage counts. Stock-day observations share market exposure.

The same experiment also reproduced strict and descriptive A–D performance sources.
All four strict results withheld conditional differences. For descriptive EREGL,
three B entries lacked the required issuer evidence in the full window. C withheld
its ledger and the dependent D comparison. The no-entry OOS partition also withheld
C and D because the final readiness check lacked fundamentals. These are executable
data-quality outcomes. The real TUPRS issuer inventory contains 11 presentations with
zero independently comparable leverage observations; its within-cohort B stage has
no declared sector peer. These inputs support neither a C/D return estimate nor a
stage comparison for those cases.
