# Weekday pattern measurement

## Intent and approach

Implement the pure deterministic core of Scenario 2 before adding storage/CLI/MCP
or LLM integration. Use the existing Decimal/event-study style. A general strategy
engine is unnecessary; a retrospective five-day filter would bias outcome measurement.
The implementer selects the bounded core under the user's instruction to continue.

## Contract

`analyze_weekday(prices, sessions, config)` consumes one pinned close-price series,
independent sorted unique scheduled dates and inclusive start/as-of plus an OOS split.
Return all Wednesday-selected events, two period summaries, and excluded weeks with
reasons. No network or storage dependency. Arithmetic has fixed Decimal precision 28.

The fixed question is Mon/Tue/Wed strictly negative daily close-to-previous-scheduled-close
returns, then Thu/Fri strictly positive. Selection uses only Mon–Wed. The retrospective
five-day match count is separate from selected events and forward-return statistics.
Outcomes measure Friday/Wednesday minus one, including losing and flat outcomes.
Daily Thu/Fri signs determine full-pattern matches; positive combined return alone does not.

Summaries for IS `[start, split)` and OOS `[split, as_of]` report eligible/selected weeks,
completed/incomplete selected outcomes, full-pattern matches, positive/nonpositive combined
outcomes, hit rate, mean/median gross and cost-sensitivity returns. The unconditional
comparator uses all weeks with a valid Mon–Wed window and complete Thu/Fri outcome,
regardless of the condition. Preserve dated events and exclusions for audit.

Only full Mon–Fri scheduled weeks qualify. Exclude holiday weeks, partial start weeks,
weeks crossing the IS/OOS boundary, and missing/unavailable condition windows. Monday's
return requires the prior scheduled close, including warm-up outside the study range.
Never bridge a missing scheduled price. Selected final-week events retain incomplete
outcomes when Friday exceeds as-of. Future prices cannot alter results or detection.

Per-side cost in basis points is an explicit required assumption, finite in `[0,10000)`.
Cost sensitivity is `(1+gross)*(1-c)/(1+c)-1`, where `c=bps/10000`; it is hypothetical
Wednesday-close entry/Friday-close exit, not an executable fill or trading backtest.
Return fractions, no investment advice, no significance/stability claim. Warnings cover
multiple testing, sample uncertainty, latest-vintage/point-in-time prerequisites and fills.

## Boundaries

No root dependencies, database schema, acquisition, catch-up behavior or model changes.
This core does not complete Scenario 2: snapshot orchestration, persisted evidence,
multi-stock/regime comparisons and statistical evaluation remain required.
