# Explicit event-success denominators

Catch-up positive relative return and complete gap closure are different outcomes. The
backend must expose named rates/counts so a later interpreter need not infer the denominator.
Replace the catch-up summary's ambiguous hit_rate with positive_relative_return_rate;
add unclosed_gaps, gap_closure_rate and unclosed_gap_rate. Divide each numerator by
completed windows only; zero completed windows retain null rates. Preserve event selection,
prices, outcomes, existing means and full extended-lookback gap-closure definition.

Weekday positive Wednesday-to-Friday return differs from positive Thursday AND Friday.
Replace hit_rate with positive_endpoint_rate; add full_pattern_failures and
full_pattern_match_rate. Both use completed selected weeks; incomplete weeks are excluded
from rates, not silently removed from counts. No independence/significance claim follows.

One canonical current calculation per module, no compatibility aliases on dataclasses.
Publish catch-up workflow4/calculation2 and weekday workflow2/calculation2. Preserve
stored-view export of original catch-up3/weekday1 JSON: package recognizes both source
contracts, renders original versions with unchanged column recipes and current versions
with explicit fields. Keep the packaged dictionary bytes stable; existing package replay
must still work. Do not change original reports or any trading/harness/model behavior.

Update analytics/catchup.py, analytics/weekday.py, application/research.py,
application/weekday_research.py, application/report_package.py, matching tests and docs.
Validate a positive relative return that fails to close a gap, and a positive weekly
endpoint that fails the full weekday sequence; check empty/incomplete denominators.
Re-execute actual core studies and check archived package replay after the source changes.

The general technical catalogue also needs the two mandatory lower-touch combined cohorts,
not just all/high-volume: confirmed RSI trough with high volume, and bearish Supertrend
below the displayed cloud. Reuse the same point-level definitions as the focused lower-band
study. Record tri-state rsi_volume/bearish_cloud and RSI pivot date in event metadata;
only lower-touch summaries add these cohorts. Preserve unknown-condition counts and
the same anchor, full/IS/OOS censoring and within-window/endpoint distinctions.
Publish catalogue workflow2/calculation2, retain catalogue1 stored views unchanged.
Default summary count becomes552; verify full-period completed/positive counts against
the existing focused calculator. No new indicator formula or event selection is introduced.
