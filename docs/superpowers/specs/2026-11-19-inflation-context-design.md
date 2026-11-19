# Retained temporal CPI context

Reproduce a pinned CBRT-published TURKSTAT CPI import from exact retained capture bytes
before selecting observations. Reject forged metadata, counts, refs or report values;
verification must publish no source objects. Do not change the existing import contract.

Context input is a bounded strict JSON index with schema_version="1", manifest (the import
manifest) and availability (an array of observation_month/assumed_available_at pairs).
Bindings are unique and must refer to source months; omitted/null availability stays unknown.
No release date or clock is derived from the observation month or download timestamp.

InflationContextConfig(start_month:date,as_of:datetime,max_age_days:int) requires a first-day
month, aware cutoff and positive age limit. Descriptive selection needs an explicit aware
availability per admitted month, after that observation month's completion in Istanbul and
at or before cutoff. Keep chronological in-window observations and the latest active month.
Age uses statement month end, not a recent download/assumed timestamp. Stale active values
are unavailable. Strict mode exposes no numerical CPI changes and retains false eligibility.
All assumptions, base-label conflicts, exclusions, source/index refs and reasons remain
inspectable. These are reported percentage changes, not levels or causal stock effects.

The report loader reproduces source and selection read-only. CLI returns bounded active
values/counts/refs and sanitized errors; no full history on stdout. Actual retained source
has no evidenced release times: a proof with no bindings must block, not invent a schedule.
This supplies a D prerequisite; combined D strategy simulation remains separate work.
