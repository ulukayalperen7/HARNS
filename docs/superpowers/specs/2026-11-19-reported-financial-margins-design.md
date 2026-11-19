# Source-linked financial margins

## Intent and scope

Continue deterministic fundamentals before local model training. Compute operating and
net profit margins from the exact reported operating profit / period profit and revenue
concepts in consolidated industrial income-statement role tbl_general_role_310000.
No EBITDA substitution, net-debt approximation, YTD subtraction, monetary growth,
cross-filing splice, canonical accounting certification or historical eligibility upgrade.
The unchanged base facts remain source observations, not a fundamental snapshot.

## Pure calculation

Create analytics/fundamentals.py. calculate_reported_metrics(facts, descriptive=False)
returns immutable metrics, same-filing prior-year comparisons, unsupported metric names
and warnings. Group only exact filing/issuer/time/statement/scope/currency/context-column/
header/period identities. Both inputs must exist exactly once in that context and have
positive finite revenue and finite Decimal profit. Negative profit is valid; missing,
duplicate, invalid or mismatched inputs yield explicit reasons without a metric value.
Preserve both source ReportedFact objects as calculation lineage. Source context and
historical eligibility remain explicit; every derived metric remains ineligible.

Metrics are fractions; numerator is operating profit or period profit, denominator is
revenue. Pin all Decimal context fields (28 digits, HALF_EVEN, Emin/Emax -999999/999999,
capitals 1, clamp 0, empty flags and InvalidOperation/DivisionByZero/Overflow/Underflow traps),
independently of ambient/process defaults. Only supported calendar quarter, YTD and
annual windows are accepted. No bank-specific metrics are inferred.
Handle range failures per metric and per difference with an unavailable reason; inexact
underflow cannot silently turn a nonzero input into a zero margin. Financial JSON
capitalization is pinned in import composition for both reported-fact and metric artifacts.

For each current-period metric, find exactly one previous-labelled metric for the same
filing/issuer/time/role/scope/currency, same window basis and month/day boundaries exactly
one year earlier. Never use a comparative from a different filing or a different-length
period. Missing/ambiguous prior matches yield reasons. Unknown accounting comparability
blocks numeric differences by default. Explicit descriptive mode may return current minus
prior margin, with comparability false and an unverified-accounting reason. It cannot
classify a quarter as improving or compute a monetary growth rate. Difference units are
fraction points: .05 corresponds to 5 percentage points, not 5% relative growth.

## Import integration

Extend the same import-kap command with optional --descriptive. Its source schema-1 and
reported-facts schema-1 artifacts remain byte-identical for matching bytes/ID/import time.
Publish a separate version-1 derived-metrics artifact linking reported facts and exact
source/capture refs, mode/version and results. Manifest schema 3 adds the metrics ref,
metric/comparison counts and preserves evidence_only status. The existing reaction CLI
accepts schema-2 and schema-3 saved manifests; both resolve the unchanged source evidence.
Stored price-reaction workflow/report contracts are untouched.

## Verification and limits

Authored tests independently specify 20/100=.20 and 10/100=.10, prior margins .15/.05
and descriptive differences .05/.05. Cover precision/process defaults, loss and zero/
negative revenue, duplicate/missing inputs, mismatched filing/issuer/scope/currency/
context/period, ambiguous prior matches and quarter/YTD isolation. Verify default blocks,
explicit descriptive warnings and immutable lineage across manifest versions. Two retained
filings should produce 8 margins and 4 comparisons each where inputs are complete;
verify actual counts rather than assuming them. No downloaded source or financial values
are committed. Full PG suite, lint/types, independent review, clean build and installed
offline CLI checks precede authorized GitHub integration.
