# Source-bound macro Strategy D

## Explicit experiment

Strategy D admits only C entries satisfying caller-declared upper limits: indicative FX
spread (selling/buying -1) for both USD and EUR, CBRT repo annual percent, Fed upper annual
percent and CPI year-to-year percent. Require finite Decimal thresholds, with nonnegative
maximum FX spread. No optimized defaults, nominal FX-level forecast or causal stock claim.
Indicative source spreads are not broker execution costs; inherited execution costs remain.

## Source and time

Reproduce C read-only, including its B/A sources and issuer evidence. Every macro binding
maps one scheduled decision date to a reproduced five-component bundle. Mode must match;
bundle cutoff must equal that day's inherited assumed full/half-session close. Bundle
start may precede the strategy start for explicit warm-up, but cannot follow study start.
Every bound bundle uses the same source window, FX age and CPI age policies across dates;
do not change information/cutoff policy between trades. Missing bindings are unknown.
Conflicting/malformed/forged bindings fail, even if the associated C window is blocked.

Any unknown required entry blocks the period's metrics; do not select available trades
only. Preserve all C exits, execution/cost/stop/capital assumptions and independent windows.
A C window with no entries needs a complete macro readiness decision at its last scheduled
close. An end-of-study bundle cannot qualify earlier signals. Strict sources remain blocked.

## Output and limits

Retain separate D decisions, filtered signals, ledgers, no-entry readiness, source C and
bundle refs, config/calendar/versions and bounded C comparison metrics with A/B/hold refs.
Retry/replay is deterministic and source reports unchanged. Complete descriptive results
remain INVESTIGATE with false PIT eligibility. Real incomplete C/CPI sources keep actual D
blocked. This is one unoptimized pilot, not full-course risk/statistical validation.
