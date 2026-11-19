# Course-Peer Entry Filter

Prepare the deterministic entry predicate for technical Strategy B without changing
Strategy A exits, execution, costs or stops. This is a declared experimental rule: at a
technical entry close T, target trailing return minus the median other selected course
peer return must be <= -minimum_lag, and that peer median must be strictly positive.
Lookback and lag threshold are explicit; no optimizer or universal course threshold.

Use the independent scheduled grid from T-lookback through T inclusive. Require every
target/selected peer close in that window. Missing/unready history gives unknown, not
pass or a smaller silently selected peer set. Empty peer groups give no_within_cohort_peer.
One peer is allowed but disclosed as one observed peer, not sector-wide confirmation.
Dates/values after cutoff cannot influence earlier decisions. Fixed Decimal arithmetic
and explicit numeric-range failures follow existing analytics policy.

Return pass/fail/unknown, target/peer returns, median/gap, window/missing reasons and peer
coverage. Preserve deterministic peer ordering. The pure calculation certifies neither
source eligibility, historical classification nor profitability. An application adapter
must load a verified frozen course configuration, bind exact snapshots and preserve every
entry decision; exits remain active regardless of entry-filter readiness.

Unknown required entry evidence suppresses that entry with reasons. A wholly unavailable
peer definition cannot be presented as a validated zero-return strategy. Full Strategy B
source composition, ledgers and comparisons follow after the primitive is verified.
