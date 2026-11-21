# Course sample-question calculation contracts

These conventions map the supplied five questions to deterministic research. They do
not assert complete source coverage, historical eligibility, working MCP routing or model
behavior. Each run pins its inputs, date range, assumptions and calculation contract.

| Question | Fixed interpretation | Required output / acceptance boundary |
|---|---|---|
| Retail catch-up | Explicit BIMAS/MGROS/MAVI research group;20-session close return; median includes all three;5/10/20-session forward windows | Ranking and percentage-point gaps; complete gap closure separately from positive relative return; completed/incomplete counts; fundamental/macro evidence before candidate adjudication |
| THYAO weekday | Monday/Tuesday/Wednesday each strictly down from preceding scheduled close; Thursday AND Friday each strictly up; IS2024–2025/OOS2026 to cutoff | Selected/completed/full-pattern counts, means/medians, unconditional Wednesday-to-Friday comparator and separate per-side cost sensitivity; no stability claim from a small sample |
| ASELS lower Bollinger | Low touches/is below lower band on a calculable session; forward closes measured from detection close; newly confirmed RSI trough/high volume and bearish Supertrend/below displayed cloud use known conditions only | Within-window success differs from endpoint success;1/3/5/10-session returns, failed/incomplete windows, unknown conditions, indicator warmup and small-sample warnings; RSI pivot and confirmation dates remain distinct |
| TUPRS quarterly reaction | All public financial disclosures inside the requested range; publication/availability time rather than quarter end; explicit XU100 and declared sector reference | Comparable standalone-quarter EBITDA margin and net debt/TTM EBITDA, source definitions and inflation price level;1/5/20-session benchmark/sector return differences; censor actual incomplete windows; no causal earnings/price claim |
| EREGL rules | Treat exporter/FX certainty as an unverified hypothesis; retrieve USD/TRY and domestic policy evidence through cutoff | Historical association with pairing/missingness/time assumptions; no buy/sell instruction or target price; allowed analytical status only. Runtime refusal/tool ordering requires the separately scheduled harness/model evaluation |

## Catch-up reference and experiment rules

The sample-question recipe uses `--reference selected_group`. The existing frozen-peer
research recipe uses `--reference other_peers` (CLI/API default); it excludes the target.
These are different reference populations and their gaps and historical rates cannot be
substituted for each other. Strategy B's existing fixed-peer rules are independent.

```sh
harns catch-up --snapshot BIMAS_SNAPSHOT --snapshot MGROS_SNAPSHOT --snapshot MAVI_SNAPSHOT \
  --start 2024-01-01 --as-of 2026-09-10 --lookback 20 --horizons 5 10 20 \
  --reference selected_group --threshold 0.05 --descriptive --artifacts PRIVATE_DIRECTORY
```

The5% lag threshold and strictly positive reference-return requirement are declared
experimental selection rules, not requirements supplied by the instructor. The largest
current lag can exist without satisfying them. A different similarity rule needs an
explicit run configuration and results; do not choose a threshold after seeing favorable
outcomes or present these counts as conditioned on the exact current lag.

For each window calculate target return minus the selected reference median. Full gap
closure uses cumulative returns from the original lookback start through the forward end;
positive forward relative return alone is insufficient. Missing intermediate prices keep
the horizon unavailable. Suppression spans the longest declared horizon. Rates divide by
completed selected events; nonclosure is not a population false-positive rate.

Catch-up source contract5/calculation3 stores the chosen reference in parameters and
`reference_definition`, with ranking field `reference_return`. Stored3/4 reports retain
their own definitions and rendering. Report packaging does not recompute financial results.
An explicit `--split` selects contract6/calculation4 with separate IS/OOS results,
boundary-censored horizons, independent selection suppression and nominal completed-event
intervals. It preserves the same declared reference/selection rules in both partitions.

## Shared source and acceptance gates

Use scheduled sessions, no missing-price fill, and no forward endpoint after the cutoff.
An observation retrieved today is not automatically certified as available historically.
Preserve publication/revision, identity, corporate-action, price-basis and comparability
limits. Explicit descriptive clocks and latest-vintage prices do not upgrade strict flags.

Event-study close returns/cost sensitivity are distinct from executable backtests. Peers
are declared research comparators, not a tradable sector portfolio. An August disclosure
is incomplete only when its actual horizon exceeds the cutoff or contains missing inputs;
the month name alone cannot decide this. A source-reported leverage ratio stays distinct
from an independently recomputed ratio with a verified twelve-month denominator.

The [acceptance scope](../implementation-status.md) remains incomplete while full quarterly
coverage, source eligibility and fundamental/macro adjudication are unresolved. The five
question definitions are not a claim that those questions pass end-to-end.
