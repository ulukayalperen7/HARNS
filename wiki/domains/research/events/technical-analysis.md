# Controlled technical studies

The native desktop can originate a new full-catalogue technical study from one retained
daily price snapshot. `TechnicalRequest` contains exactly `snapshot_id`, `parameters`
and boolean `descriptive`. Parameters are the existing `TechnicalEventConfig`: start,
split, cutoff, explicit indicator/trend settings, horizons, high-volume ratio, minimum
sample and persistence. Unknown keys, malformed types and invalid configuration fail
before lifecycle creation. Decimal values remain strings across the desktop bridge.

`start_technical_analysis` uses the `technical_analysis` policy version1 and the shared
single-source lifecycle runtime. Preparation pins the complete source manifest, calendar
and request and verifies bounded capture/price artifacts. It preserves the deterministic
publisher's volume compatibility and source-quality gates. The financial handler is the
existing `run_technical_events`, with the same22 event families and calculation versions.
The interface cannot supply handlers, reorder stages or change financial policy.

Publication uses a derived operation identity after the quality stage. Matching attempts
resume after interrupted publication and do not duplicate the result; changed requests
conflict. Cancellation prevents a later publication. Strict quality blocks retain a
blocked result; explicitly descriptive outputs remain INCONCLUSIVE / INVESTIGATE.
Normal progression stops at HUMAN_REVIEW_PENDING. AI/claims stages are explicitly skipped;
candidate references are not committed evidence or authenticated human approval.

The [registered technical evidence policy](../../harness/ai-policy.md#registered-technical-measurement-evidence)
can commit and interpret the full-period lower Bollinger touch summaries for a
verified descriptive run with the four reference horizons. The desktop bridge supports
review and closure after verified interpretation and can replay the retained evidence.

`inspect_technical_analysis` reproduces the original financial result and matches every
recorded proof against the pinned recipe without publication. Desktop `inspect_run`
also returns the actual lifecycle events and a sandboxed report. The shared runtime
preserves retained weekday policy, configuration, proof and attempt namespaces.

The UI defaults use the existing indicator/trend contracts and disclose them. Users
select a retained source and explicit dates and can change forward horizons, high-volume
ratio, minimum sample and persistence within the calculator's validated bounds. Every
request includes the full configuration; default presentation does not infer hidden
financial settings. These are close-path event outcomes, not executable trading returns,
and retain source, overlap and multiple-comparison limitations.
