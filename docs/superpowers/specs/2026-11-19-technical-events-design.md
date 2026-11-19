# Complete causal technical event catalogue

Complete the required Scenario3 event families using the existing indicator/trend calculators.
Keep the sample-question lower-band cohort study as its focused report. New catalogue study
owns the broader multi-family experiment, not a replacement indicator implementation.
Files: analytics/technical_events.py, application/technical_event_research.py,
interfaces/research.py, interfaces/cli.py, tests/test_technical_events.py,
tests/test_technical_event_research.py and relevant research/status/development docs.

All signals are recognized at the completed current bar; no future outcome selects them.
Lower/upper Bollinger touches use low<=lower/high>=upper, with upward/downward hypotheses.
Middle continuation up requires prior close>prior middle, current range touching current
middle and current close>middle; middle rejection down is the symmetric below/below rule.
RSI strict trough/peak at t-1 is confirmed on t from t-2,t-1,t; ties disqualify.
KAMA price crosses compare closes to their contemporaneous KAMA; slope changes require
strict opposite nonzero adjacent slopes; persistence emits once at N consecutive strictly
positive/negative slopes, default3. Flat slopes reset the streak.
Supertrend flips require two available opposite directions.
Cloud breakout up/down crosses the displayed upper/lower boundary. Rejection above/below
requires prior close outside that side, current range touching the boundary, and current
close still outside. Returns from outside into the inclusive cloud have no directional
success hypothesis. Support/resistance touches use the most recent strict pivot confirmed
BEFORE today and require level inside today's range. Missing bars reset carried levels,
KAMA slopes and streaks. No retrospective pivot-day detection.

Each event records family, detection/pivot dates, directional hypothesis (1/-1/0), and
high-volume confirmation (current relative volume>=explicit ratio; unknown stays None).
Measure endpoint close return plus direction-adjusted endpoint, maximum favorable/adverse
close movement and any favorable close within the full 1/3/5/10-session window. Missing
intermediate OHLC or incomplete horizons yield unavailable metrics, never shortened windows.
Direction-adjusted movement is NOT an executable short/trading return.

Summaries retain every family (including zero-event families), all/high-volume cohorts and
full/in_sample/out_of_sample periods. In-sample outcomes cannot cross the explicit split.
Full/recent summaries are not independent tests. Report counts, means/medians, endpoint and
within-window hits, minimum sample warnings, nominal Wilson bounds and an earliest-first
nonoverlapping completed-window sensitivity (closed windows cannot share even an endpoint).
Neither sample is certified independent; no p-values/significance/stability/advice labels.
No inferred regime classification or optimized thresholds. Use fixed28-digit arithmetic.
Dates/sessions/semantics validated by shared calculators, future bars ignored.

Config: start<split<=as_of; typed existing IndicatorConfig/TrendConfig; strictly increasing
unique1..252 horizons, at most16; finite positive Decimal volume ratio; positive min_sample;
persistence2..252. Stored study uses shared price/volume quality gates, immutable report and
existing repository retry/view replay. Strict data stays blocked; descriptive never grants
historical eligibility. Add CLI technical-events with explicit dates/split/config.
Harness/MCP and model work are outside this task. Real coverage/approval gaps stay visible.
