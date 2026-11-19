# Stored SMA Strategy Evaluation

Connect the daily engine to a reproducible technical Strategy A pilot. This is an explicit
experimental strategy, not an instructor-mandated rule or a resolved universal C7 default.
Require fast/slow SMA periods, capital, commission/slippage and chronological split in
configuration. Optional initial stop is recorded explicitly, including no-stop settings.

After a completed close, enter when fast SMA crosses strictly above slow SMA (previous
fast <= slow); exit when fast crosses strictly below (previous fast >= slow). Missing or
unready averages break comparison. Signals execute next scheduled open through the pure
engine. A signal on the terminal date remains pending, never filled on that close.

Evaluate full, research and out-of-sample windows from independent flat states and equal
initial capital. Warm-up before each window is allowed; no pre-window position/signal is
carried into the engine. Research ends before split_on and OOS starts at split_on. Valid
future prices cannot alter research measurements. Require scheduled observations in each
partition. Apply a precommitted buy-and-hold comparator using the same costs/capital and
first scheduled open; benchmark stops are disabled by definition. XU100 and sector/issuer/
macro/context variants remain separate required work.

Load quality-gated pinned prices separately through each period's cutoff. Strict source
gates suppress measurements. Descriptive results retain normalized-unit/corporate-action,
availability/tradability and price-only dividend limits. Missing-data/incomplete periods
are explicit, never zero-return successes. No strong candidate/action or advice follows.

Persist execution/strategy versions, the eight strategy responsibilities, config artifact,
snapshot fingerprint/price ref, calendar, per-window quality and full ledgers. CLI returns
per-window performance/counts and run refs only, not full fills/equity. All input financial
settings are explicit. No provider calls, new dependency or actual source values in Git.
