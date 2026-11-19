# Reported monetary observations

Extend the existing local `import-kap` pipeline: source → table evidence → reported
monetary observations. No new command, provider, SQL, dependency, workflow engine or model.
The user asks to keep the system understandable and continue deterministic fundamentals.

## Bounded normalizer

`data/financial_facts.py` consumes DisclosureEvidence and returns frozen reported fact
records, exclusions and unmapped concepts. Support the observed consolidated industrial
balance sheet role210015 and income-statement role310000 only. Exact supported concepts:
cash and cash equivalents, kap-fr_CurrentBorowings (source spelling), current portion of
noncurrent borrowings, long-term borrowings, revenue, operating profit and period profit.
Do not normalize EPS, ratios, children/totals or unknown concepts as monetary amounts.

Only TL and1.000 TL units are mapped to TRY with explicit scale1/1000. Preserve raw unit,
scope, concept/taxonomy key, disclosure/issuer route, source-local report time, cell/row/
declared-column positions, raw text and context header. Parse Turkish numeric grouping/
decimal/sign/parentheses strictly; check all numeric titles against displayed value.
Empty/dash cells are missing, never zero. Unit scaling is exact and independent of the
caller's Decimal context; no silent rounding. Unsupported/ambiguous inputs yield exclusions.

Require one simple positive-span header row and explicit context-header cells. Expand its
declared spans solely to bind each context to the value cell's col-order-class-N. Value
cells must be singleton spans; no positional zip or handling of dimensional/zero-span
layout. Duplicate headers/column IDs or selected concepts make the table ambiguous and
exclude it. Data cells need exact supported context IDs and consistent source positions.
Require exactly one empty nondimensional-context cell and an explicit taxonomy separator
with an empty, XBRL terseLabel or MKK standartCapitalsLabel role. Reject dimensional
headers/rows and unsupported taxonomy suffixes; segment amounts cannot establish totals.

Balance contexts carry one instant date; flow contexts carry two exact dates matching
calendar quarter, Jan–Jun/Jan–Sep YTD or Jan–Dec annual windows. Preserve current/prior
labels and both dates; never turn YTD into a quarter by subtraction. Contexts using
unsupported calendars, labels/dates or reversed periods are excluded. Explicit three-month
labels must describe a quarter. Fiscal/accounting comparability is unverified, including
inflation-adjusted comparisons.

Every observation remains source-reported, with accounting_basis unknown and historical
eligibility false. A comparative2025 amount in a2026 filing stays linked to that2026
disclosure/time; period end does not establish availability or an original vintage.
No ratio, change, net-debt total, EBITDA or price reaction is computed.

## Publication

`application/disclosures.py` retains the source/evidence artifacts and additionally
publishes a hash-verified reported-facts artifact linking both. Manifest schema2 contains
all refs/counts; status remains evidence_only. Source evidence schema1 is unchanged.
No published artifact is overwritten. Same source/ID/import instant remains deterministic.
The CLI follows this sequence automatically. Tables/rows outside the selected profile
remain in source evidence and are disclosed as unsupported/unmapped coverage.

Tests use authored typed fixtures/HTML and cover locale/title disagreement, empty/zero,
long exact values, current/prior and YTD/quarter dates, grid ambiguity, units and source
lineage. Two retained Tüpraş DOM captures provide bounded offline integration checks.
