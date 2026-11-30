# HARNS scope

HARNS supports reproducible financial research and human review. Its Python core
measures outcomes from dated sources. Users can inspect the inputs, assumptions,
exclusions and evidence behind a result. The desktop currently covers BIST equities.
Additional markets require their own data, identity, calendar and price conventions.
[Implementation status](implementation-status.md) · [Product roadmap](roadmap.md)

## Course and personal use

The CSE-481 profile freezes a stock cohort and sector map for the course questions.
It requires deterministic scenario reports, strategy and benchmark comparisons,
controlled model interpretation, human review and replay. The research core accepts
explicit selections so that a course fixture does not become a default for personal
research. [Course acceptance](course/overview.md) · [Cohort and index](course/cohort-and-index.md)

The personal workspace supports exploration of market observations and retained
studies. A model may propose an analysis or interpret committed evidence. A human
disposition records a review of the research. Actual transactions, broker execution
and automated trading fall outside this scope. [Product checklist](product-checklist.md)

## Course Reference Alignment

The integrated specification defines the course requirements. Teaching materials and
sample scripts illustrate them. Contributors with access can inspect the originals
under the private, read-only `local_reference/course/` directory. The team also
reports that the course model can run locally or on a remote GPU. Instructor decisions about the separate trading
challenge and group-project AI rules belong in [open questions](open-questions.md#course-mvp).

| Local source | Verified relevance |
|---|---|
| `Engineering Economics Project_2026_CSE-481.pdf` | §§5/34: 30-stock cohort, simplified sector map, membership checks and experiment freeze. §§7–18: technical families, four scenarios, fundamentals, macro, contextual evidence and historical verification. §§20–30: specialized roles, deterministic services, MCP, harness, three memory types, evidence, gates, review, replay, strategy variants and harness experiments. §§36–37: deliverables and quality. |
| `week_1_BIST_Python_MCP.pdf` | OHLCV, support/resistance/pivots, indicators, signal shifting, fundamentals, reusable trading rules and MCP; AI-use slide requires materially used prompts/outputs in the appendix. |
| `week_2 -BIST_Agentic_Harness_Lecture_Slides.pdf` | Result + Why + Risks + Human Review; state/tool permissions, specialized reasoning roles, deterministic workers, committed evidence, memory and safe failure. |
| `week_3 -BIST_Strategy_Lecture_Slides.pdf` | Common eight-part rule framework, market-regime behavior and cross-stock comparison. Strategy examples are teaching options, not additional mandatory HARNS scenarios. |
| `BIST_Algorithmic_Trading_Challenge_Revised.pdf` | Separate six-stock strategy assignment and per-stock comparison requirements; not a replacement course universe or universal sample-size threshold. |
| `scenario2_thyao_weekday_patterns.py`, `scenario3_technical_reversal_events_3_periods.py` | Read-only illustrations of calendar/event statistics and multiple time windows, not validated reusable implementation. [Research safeguards](../domains/research/methodology.md#37-course-examples-and-their-limits). |
