# Frozen backtest performance metrics

Add analytics/performance.py with PerformanceConfig(sessions_per_year,risk_free_per_session),
PerformanceInput(initial_cash,equity,quantities,trade_pnls,trade_returns,commissions),
measure_performance(input,config). All vectors are tuples of finite Decimals; cash/equity
positive, quantities exact nonnegative integers, commissions nonnegative; aligned equity/
quantities and trade vectors. At least one equity mark. Config annualizer exact integer
1..366 and optional finite constant reference return>-1. No implicit zero risk-free rate.

Daily return includes initial cash before the first scheduled open to first close, then
adjacent close equity ratios minus one. Report total return, initial-capital-inclusive
maximum close drawdown/duration, arithmetic mean return, sample standard deviation (N-1),
annualized volatility using sqrt(sessions_per_year), and ex-post differential-return
Sharpe with optional explicit reference. Annualized Sharpe uses the same square-root
convention, with serial-correlation/compounding limitations stated. N<2, zero variability
or missing reference produce null Sharpe with explicit reason. Cash interest is not added.

Report closed-trade counts/wins/losses/breakevens, win rate, mean/median net trade return,
closed-trade profit factor (positive PnL / absolute negative PnL). No-loss/zero-trade factor
is null, never infinity or fabricated profitability. Close exposure is fraction of marks
with positive quantity, not intraday exposure. Sum commissions already included in equity;
do not subtract fees twice. All arithmetic uses the shared fixed28-digit context.

Add application/macro_verification.py to reproduce retained D output read-only through
the complete C/B/A/source chain, with strict parameter/ref/version/mode/bound checks and
ReproducedResearch guard, analogous to existing A/B/C loaders.
Add application/performance_research.py and CLI strategy-metrics for one pinned supported
A/B/C/D run and declared metric conventions. Reproduce source first; never trust JSON scalar
claims alone. Measure only available complete period strategies; A also has a complete
buy-and-hold ledger. Missing/blocked metrics stay null with original reasons; partial valid
periods may remain inspectable. Preserve source assessment/eligibility limits and all refs.
No simulated E, source approval or automatically calibrated reference series.

Store immutable metric run/config, original period windows/source identity and independent
benchmark metrics where the full ledger exists. Retry/view replay use existing repository.
No changes to trade execution, source reports, core dependencies, harness or LLM work.
Method reference: https://web.stanford.edu/~wfsharpe/art/sr/SR.htm .
