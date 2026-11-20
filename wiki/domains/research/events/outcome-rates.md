# Explicit observed event rates

Rates describe completed selected observations, not forecast probabilities.

| Catch-up field | Numerator / denominator |
|---|---|
| positive_relative_return_rate | Strictly positive forward peer-relative returns / completed windows |
| gap_closure_rate | Original extended-lookback gaps closed / completed windows |
| unclosed_gap_rate | Original gaps not closed / completed windows |
| unclosed_gaps | Completed windows minus closed gaps; failures under the declared signal rule |

A small positive relative return can leave the original lag open. Nonclosure among
selected signals is not a population false-positive rate over all negative cases.
Incomplete/gapped windows remain counted as incomplete and do not become failures.
Zero completed observations produce null rates, not zero-probability estimates.

| Weekday field | Numerator / denominator |
|---|---|
| positive_endpoint_rate | Positive gross Wednesday-to-Friday close returns / completed selected weeks |
| full_pattern_match_rate | Thursday and Friday both up / completed selected weeks |
| full_pattern_failures | Completed selected weeks that do not meet both daily-up conditions |

Selection remains Monday–Tuesday–Wednesday strictly down, known on Wednesday.
A positive two-day total does not require both individual days to be positive.
Cost-sensitivity returns remain separate; these endpoint rates concern gross prices.

Current stored contracts are catch-up workflow 5/calculation 3 and weekday
workflow 2/calculation 2. Catch-up explicitly selects other peers or the entire selected group;
see [question definitions](../../../project/course/question-contracts.md). The report package also reads retained catch-up 3/4 and weekday 1 artifacts
with their original column recipes. No compatibility aliases remain on current summary
dataclasses, and stored source reports are not rewritten.

The general technical catalogue workflow 2 includes the two mandatory lower-touch combined
cohorts: newly confirmed RSI trough with high volume, and bearish Supertrend below the
displayed cloud. Tri-state flags and RSI pivot date remain distinct from detection.
These cohorts share the same close anchor and endpoint/within-window, sample-censoring
and nonoverlap rules as the other technical summaries. The default catalogue has 552
summary rows; neither rate naming nor added cohorts establishes statistical significance.
