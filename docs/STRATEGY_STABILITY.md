# Reproduced strategy stability

`strategy-stability` adds diagnostics to an existing `strategy-metrics` run after
exact read-only reproduction of the performance report and its A–D source chain.
It does not change fills, signals, costs, risk-free assumptions or source eligibility.
Full, research and OOS periods remain separate; unavailable strategies retain null
diagnostics while an independently valid buy-and-hold benchmark can remain available.

```sh
harns strategy-stability --source-run PERFORMANCE_RUN_UUID \
  --max-lag 5 --lookback 20 --descriptive --artifacts PRIVATE_ARTIFACT_DIRECTORY
```

Both integers are explicit: maximum lag0..250, benchmark lookback1..252. Omit
`--descriptive` for strict mode; the mode must match the source. Identical attempts
are idempotent, and `harns replay` reads the retained result without recalculation.
Sources are bounded16MiB, results2MiB and each return vector10000 observations.
Nothing in this command downloads data or calls a model.

## Mean uncertainty

For n consecutive scheduled-session returns, center each observation around the sample
mean. Add the sum of squared residuals to twice each lagged residual cross-product,
weighted by `1-lag/(max_lag+1)`. Divide by n² to estimate variance of the mean.
This is intercept-only Newey–West with Bartlett weights and no finite-sample correction;
the [statsmodels formula reference](https://www.statsmodels.org/stable/_modules/statsmodels/stats/sandwich_covariance.html)
documents the covariance construction. Standard error is its square root; nominal95%
bounds use fixed z=1.959963984540054 and an asymptotic normal approximation.

Report strategy returns, benchmark returns and their aligned per-session arithmetic
difference separately. This difference is not an investable spread or the difference
between compounded total returns. First returns include initial cash to first close;
costs already enter the reproduced net ledger and are not subtracted again.

Fewer than two observations, lag not smaller than the sample, constant observations or
zero estimated variance withhold uncertainty with an explicit reason. The measured mean
can remain available. No automatic bandwidth, annualized interval, Sharpe correction,
p-value, significance label or multiple-testing certification is supplied. Weak dependence,
stationarity and asymptotic adequacy remain assumptions; a computed interval does not
verify them or prove an economic edge.

## Past-only conditional comparisons

At each session, compound only the preceding lookback benchmark returns and classify the
result as positive, negative or flat. The current day's return cannot affect its condition.
The first lookback observations in each partition are unknown; research state does not
carry into OOS. Each group reports its count, mean/median strategy return, positive fraction,
benchmark mean and paired mean difference. Empty groups retain null values. Selected group
observations are nonconsecutive, so no HAC interval is applied to compressed group arrays.

The benchmark is the same stock's net buy-and-hold wealth, including its stated entry/exit
costs and first cash-to-close return. These groups do not identify XU100 market, volatility,
liquidity or macro regimes and do not establish a tradable filter. Cross-stock results are
not pooled as independent trials. Explicit lag sensitivities preserve every result and do
not authorize choosing the best setting after inspecting outcomes.
