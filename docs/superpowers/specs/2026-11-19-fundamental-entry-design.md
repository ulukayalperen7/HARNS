# Temporal fundamental entry admission

## Goal and scope

Provide a pure deterministic prerequisite for Strategy C. Stored C simulation and source
bindings are subsequent composition work; this module cannot certify course completion.
Use the existing issuer measure/ratio/prior-year comparison functions, not model-produced
numbers or a separately trusted numeric summary.

## Contract

A release pins an explicit source identifier, an optional assumed availability instant
and raw typed reported measures. Configuration declares issuer, scope, currency, margin
period basis, minimum margin change (fraction points), maximum leverage change (multiple
points), and maximum statement age in calendar days. All are required.

For each aware decision instant, select the most recently available release. Unknown
availability is never inferred from period end; future releases cannot affect a past
decision. Tied latest releases are ambiguous. Do not fall back to an earlier release or
earlier complete period when the latest selected release/period lacks required evidence.

Recompute same-source prior-year changes from that release. Select the latest period end
for the configured issuer/scope/currency and either required metric. Require exactly one
margin comparison with the configured period basis and one net-debt/EBITDA comparison,
matching source, period end and declared accounting/measurement basis. Their inputs and
price-level dates cannot follow assumed release availability. Require both numeric changes.
Admit when margin change >= minimum and leverage change <= maximum. No derived annualization
or quarter/year-to-date substitution. Statement age is measured from period end, not fetch.

Strict mode returns unknown: these typed transcriptions and assumed publication clocks
do not certify historical eligibility or accounting comparability. Descriptive results
keep those limitations. Missing, stale, conflicting and insufficient evidence is unknown,
not a valid failed/zero-return strategy. Output retains selected release, period, changes,
status/reason and false eligibility flags. Thresholds define an explicit experiment only.
