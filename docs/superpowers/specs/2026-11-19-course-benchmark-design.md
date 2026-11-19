# Course Peer Selection and Index Comparison

Freeze the exact30 ticker/sector pairs transcribed from course project §5 in
DATA_AND_PROVENANCE. Treat this as a declared study cohort, not verified historical
BIST100 membership, a BIST30 index, alias history or an official classification service.
Record study dates, explicit UTC freeze instant and source document/section. Same-label
peers exclude the target. Six pairs/eighteen singletons stay separate; do not merge
apparel into retail trade or refining into petrochemicals automatically.

Add pure index-price comparison using an independent scheduled grid and explicit date
window. The anchor is first scheduled open and endpoint final scheduled close. Require
positive compatible index-point OHLC and one identity/currency/basis/timezone. This is a
gross descriptive price return, not integer-purchasable shares, an ETF or executable
total return. No capital, commission, share sizing or investment advice is attached.

Endpoint price return can be measured when both endpoints exist even if an intermediate
observation is missing. Preserve exact missing dates and mark the equity/drawdown path
unavailable in that case. Missing endpoints leave endpoint return unavailable too. With
a complete path, close/open-anchor wealth and drawdown include initial wealth1. Future
input contents cannot affect results through cutoff. Fixed Decimal arithmetic and
controlled numeric-range errors follow the existing analytics policy.

Application composition will pin an explicit index snapshot separately from stock
strategy inputs; index gaps cannot alter strategy trades. Existing XU100 quarantined
Christmas gaps remain missing observations. Source/time/corporate-action eligibility and
strong conclusions remain gated. Source captures/values and generated reports stay private.

## Retained composition

Publish the frozen course selection as a canonical configuration artifact; its domain
digest must match the shared artifact JSON convention. Read-only loading reproduces the
fixed source map and rejects forged labels, flags or timestamps. Freeze time establishes
no historical source availability. A bounded offline CLI returns refs and optional peer
lookup without a database or inferred instrument bindings.

A separate stored index-comparison use case references an existing SMA backtest run and
one explicit index snapshot. Reproduce the baseline from pinned inputs through read-only
artifact/repository adapters before trusting its parameters or numbers. Verify workflow,
mode and calendar compatibility; only the final comparison publication may save a run.
Stock and index identities must differ. Use each baseline period's exact start/cutoff.
Source gates suppress index values; incompatible currency/basis/timezone/units block them.

Retain source-run/report refs, stock/index fingerprints, calendar, per-period index
endpoint/path availability, source quality and strategy-net minus gross-index difference.
Index gaps cannot change the source strategy report or trades. With admitted endpoints,
an incomplete path remains a weak descriptive comparison with explicit missing dates;
missing endpoints or blocked baseline/index give ANALYSIS_UNSAFE. No index purchasing or
total-return/friction equivalence is implied. CLI emits bounded counts/metrics only.
