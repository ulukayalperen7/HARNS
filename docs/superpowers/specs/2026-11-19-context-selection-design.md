# Retained context verification and observed selection

## Source reproduction

Reproduce news/WebVTT imports from pinned manifest/capture/metadata without writing source
objects. Preserve the existing import format. Validate exact fields, unverified approval,
false historical eligibility and positive integer item count. Bound manifest64KiB,
capture2MiB (existing parser) and source report16MiB before reading their bodies. Reparse
the original bytes and compare the entire reproduced manifest/report refs; forged content,
timing, metadata or approval fails. No URL fetching, text execution or model invocation.

## Selection boundary

This is observed context, not committed evidence or Strategy E admission. All imported
sources have unverified approval and historical eligibility. Strict selection returns no
claim text. Explicit descriptive_observed mode may select literal claims using a supplied
aware availability assumption per source; never infer it from a video's publication or
cue clock. Assumption must be at/after any declared publication, at/before analysis cutoff
and at/before retained retrieval. Unknown availability stays excluded.

Index schema_version="1" and sources entries hold manifest_ref and assumed_available_at.
Use at most32 distinct source report vintages; duplicate source URLs or reports fail rather
than automatically choosing a revision. Index is bounded8MiB; all sources are reproduced
even if later excluded. Config: aware as_of;1–8 distinct casefolded terms, each1–64 trimmed
characters; max_items1–100; max_text_bytes1–65536. No vector dependency or semantic scoring.

Eligible whole items match any casefolded literal substring. Visit source reports in digest
order, then ordinal, for deterministic selection independent of input/term order. Budgets
skip whole items, never silently truncate quoted claims. Speech cue ends outside declared
duration are excluded; unknown alignment remains a warning. No publication instant is
computed by adding relative cue time to video publication.

Retain selected literal text, raw capture/report/manifest refs, ordinal and cue timings,
source metadata once, cue-ID locators into the original report, terms and selection policy, and per-source exclusion counts. Counts
avoid unbounded per-cue exclusion reports; exact source items remain reachable. Preserve
injection-like text as untrusted source claims, never instructions. Output always has
committed_evidence=[], strategy_e_eligible=False and false historical eligibility. Missing
approval is explicitly reported; there is no command to auto-approve sources.

Loader reproduces source and selection read-only. CLI returns refs/counts/limitations, not
raw text/history. Actual retained Fed news and captions must keep approval unverified;
caption publication is unknown. No genuine financial text, generated report or caption
capture enters Git. Full E strategy, source approval and harness commitment remain work.
