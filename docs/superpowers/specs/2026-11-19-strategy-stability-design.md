# Reproduced strategy stability

Measure uncertainty and conditional outcomes without changing any strategy, execution
rule, source eligibility or model/harness behavior. Consume a retained performance run
only after exact read-only reproduction of its A–D source chain. Preserve full/research/OOS
partitions and blocked strategy versus independently available benchmark distinctions.

Use an intercept-only Newey–West/Bartlett estimate for the mean daily return, explicit
maximum lag, no finite-sample correction and fixed normal 95% approximation. For centered
returns u and n observations: S=sum(u²)+2*sum_l[(1-l/(L+1))*sum_t(u_t*u_(t-l))];
variance(mean)=S/n². No automatic bandwidth, p-value, significance claim, annualization or
Sharpe correction. Require at least two observations and n>L; constant data has unavailable
uncertainty, not zero uncertainty. Return the measured mean even when uncertainty is absent.
Roundoff-only negative variance is bounded at zero. Inputs are finite Decimal tuples with
at most10000 observations; explicit max_lag0..250 and lookback1..252.

Compare strategy, buy-and-hold and their paired daily arithmetic difference. Daily
differences are not differences in compounded total return or an investable spread.
For aligned strategy/benchmark vectors, classify each session using only the previous
lookback benchmark returns compounded: positive, negative or flat. Warmup is unknown;
no research-period state carries into OOS. Report group counts, means, medians and positive
fractions, with no subgroup interval: selecting nonconsecutive sessions does not create
an equally spaced sample. Benchmark wealth includes its declared costs and is the same
stock, not XU100 or a general market/liquidity regime. No data-driven rule selection.

Alternatives considered: IID-only uncertainty ignores serial covariance; automatic
bootstrap/bandwidth/market classifiers introduce extra unvalidated choices. This bounded
diagnostic exposes the explicit assumptions and retains source warnings. It does not
certify stationarity, multiple-testing control, an economic edge or causal performance.

New analytics/stability.py, application/stability_research.py, CLI entry strategy-stability,
related pure/application/PostgreSQL tests and docs. Keep dependencies unchanged. Source
reports are bounded16MiB and output2MiB, all hashes/identities/versions/mode/snapshot IDs
validated before publication. Identical retries/reopened replay preserve bytes. Actual
retained30-stock results execute without copying data into Git.
