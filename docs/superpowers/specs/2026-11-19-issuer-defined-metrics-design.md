# Issuer-defined financial measurements

## Intent and boundary

Support deterministic ratios from explicitly transcribed, source-referenced issuer
measurements. Official Tüpraş Q2 presentations disclose issuer-defined EBITDA with FX
exclusions and an observed Net Debt/EBITDA ratio, without a complete quantified EBITDA
bridge or explicit leverage denominator convention. A reported ratio is an observation,
not proof that a HARNS recomputation has a valid denominator.

Create domain/issuer_metrics.py, analytics/issuer_metrics.py and application/issuer_metrics.py
with authored tests. This bounded Python API publishes a standalone immutable evidence
artifact. It does not parse PDFs, add a CLI/dependency/SQL migration, change KAP schemas,
guess financial definitions, or integrate these observations into strict historical runs.

## Inputs

ReportedMeasure contains name, normalized Decimal value, unit, source_ref, page,
MeasureContext and optional definition_ref. Context pins issuer, consolidated/declared
scope, currency, calendar period dates/basis, accounting basis and inflation price-level
date when evidenced. Sources are immutable artifact digests; the application read-verifies
them. Page references and transcription accuracy remain unverified declarations.

Names are revenue, issuer_ebitda, net_debt and reported_net_debt_to_ebitda. Monetary units
equal context currency; the reported ratio unit is multiple. Dates require instant,
calendar-quarter/YTD/annual or quarter-end trailing-twelve-month windows. Stock contexts
have no period_start. Monetary values may be negative, but must be finite Decimals.
No company-specific formula or source mapping is hardcoded.

## Calculation and source distinction

EBITDA margin requires exactly one revenue and issuer_ebitda from the same source and
complete context. Revenue must be positive; negative EBITDA is a valid margin. EBITDA
requires an explicit source definition reference; its definition is not independently
reconciled. Return issuer_ebitda_margin in fractions, with both input observations.

For every source-reported net_debt instant, attempt net_debt_to_ebitda only with one
same-source, same-issuer/scope/currency, same-end-date EBITDA covering exactly twelve
months (TTM or full annual). Require nonempty matching accounting basis and matching
price-level date, including explicit nominal basis with no price-level date. Require
positive EBITDA. Never annualize quarter/YTD values or infer a denominator from a
rounded observed ratio. Negative net debt is valid net cash under the declared source
definition. Missing/ambiguous/incompatible inputs return no numeric result and a reason.

Retain reported leverage observations separately without recomputing or endorsing their
denominator. All derived outputs have false historical eligibility and warnings for
unverified transcription, publication/revisions and partial issuer definitions.

Pin all Decimal settings at 28 digits/HALF_EVEN and range traps, excluding only affected
calculations on overflow/inexact underflow. Publication JSON uses pinned capitalization.
Unknown accounting compatibility or incomplete reconciliation never becomes verified by
arithmetic. Publication pins all input measures and the exact source artifact references.

## Verification

Authored tests pin EBITDA20/revenue100=.2; net debt60/TTM EBITDA120=.5, with net cash
-60 giving -.5. Cover incomplete/ambiguous inputs, source/context/definition and
accounting/price-level mismatches, quarterly/YTD denominator rejection, arithmetic and
rendering independence, missing/corrupt/unreferenced artifacts and valid date windows.
Two retained official PDFs provide private transcribed input probes and a separately
reviewed arithmetic check; full source text/financial values stay outside Git. Source
availability evidence is recorded without certifying historical PDF vintage identity.
Full PostgreSQL suite, lint/types, fresh review, clean build and offline installed API
proof precede the user's authorized GitHub integration.
