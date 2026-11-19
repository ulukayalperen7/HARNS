# Source-verified macro evidence bundle

Compose exact retained FX, policy and CPI contexts at one cutoff, mode and start month.
Reproduce each context/source read-only before using summaries. Context start dates must
match CPI start_month exactly; no implicit widening, truncation or mixed modes. This is a
current-context bundle, not certification of full historical coverage or a Strategy D filter.

Five required components are USD/TRY, EUR/TRY, CBRT one-week repo, Fed target range and CPI.
FX values are normalized buying/selling TRY per one foreign unit, with an explicit positive
max_fx_age_days measured from observation date in Istanbul. Missing/stale values are
unavailable. Policy effective states persist under source assumptions; do not reinterpret
their age as missing daily observations. CPI uses its own retained completion/availability/
age rules. A missing component yields ANALYSIS_UNSAFE while preserving other available
components and all reasons. All present yields INVESTIGATE only, never causal/advice labels.

Pin all three context refs, configuration and bounded component values. Keep underlying
warnings and false point-in-time eligibility. Replay reproduces the whole bundle read-only;
forged component values, mismatched refs/parameters or oversized reports must fail. CLI
accepts bounded key/digest/size reference files and emits bounded components/refs only.
