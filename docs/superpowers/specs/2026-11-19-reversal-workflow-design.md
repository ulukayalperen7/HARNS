# Stored technical reversal workflow

Connect the pure lower-band pilot to one pinned OHLC snapshot and existing immutable
run/report/replay storage. No provider/model calls, SQL migration or root dependencies.
The user authorizes continuing implementation and integrating verified changes.

Extract the existing weekday snapshot loading/quality checks into
`application/price_research.py`, returning a bounded input record (snapshot, observed bars,
independent sessions, calendar ref, source-quality evidence, coverage, diagnostics,
block reasons and warnings). Weekday consumes that record with identical report semantics;
technical reversal consumes its OHLC bars. This avoids duplicating the actual shared
quality policy. No generic workflow engine or callback/plugin architecture.

Technical analysis additionally checks archived volume-unit agreement because relative
volume is an indicator input. Keep its condition separate so weekday behavior is preserved.
Strict historical eligibility and rejected snapshots remain blocked; descriptive mode
never silently quarantines. Missing/corrupt artifacts are operational failures. Future
bars are excluded before financial validation/measurement. Independent calendar/history
and explicit warm-up remain pinned; study coverage outside the calendar fails.

`run_reversal(attempt_id, snapshot_id, config, artifacts, repository, *, calendar,
descriptive=False)` publishes CompletedRun and safe JSON evidence with parameters,
indicator/event versions, cohort definitions, overlap/fill/sample limitations and ordered
stages. Computed results are INCONCLUSIVE/INVESTIGATE, never a candidate/advice claim.
Same-attempt identical retries return the same record; changed configuration conflicts.
Existing replay reads the hash-verified saved report without prices, network or recalculation.

CLI `reversal --snapshot UUID --start DATE --as-of DATE --artifacts PATH
[--descriptive] [--attempt-id UUID] [--horizons 1 3 5 10]
[--high-volume-ratio 1.5] [--min-sample 20]` uses declared IndicatorConfig defaults.
All indicator defaults are serialized even though the CLI does not expose tuning flags.
Use existing exit0 descriptive,1 stored unsafe,2 operational/input failure semantics.
Help works without DB; storage errors redact connection strings.

This is the stored lower-band pilot, not all Scenario 3 event families, strict source
verification, executable backtests, MCP, statistical robustness or LLM integration.
