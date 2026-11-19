# Issuer-defined source measurements

**Status:** A bounded Python API calculates ratios from explicitly transcribed issuer
measurements and publishes a standalone immutable source-claim artifact. It does not
parse PDFs, certify transcriptions/definitions or join these inputs to historical runs.
The KAP importer and its schema-3 manifests remain independent.

## API and source contract

`domain/issuer_metrics.py` defines immutable MeasureContext and ReportedMeasure records.
Context pins issuer, scope, currency, exact calendar window/basis and declared accounting/
measurement metadata. Supported windows are instant, calendar quarter/YTD/annual and
quarter-end trailing twelve months. Monetary values are finite Decimals already expressed
in context currency base units; callers normalize source scales explicitly. Reported
leverage uses unit `multiple`. Negative EBITDA or net debt remain source observations.

Every observation pins a source artifact SHA-256 digest and a positive page number.
An EBITDA definition reference identifies a page in that same document. These references
do not prove transcription/page accuracy or complete reconciliation. Unknown metadata
uses None. Explicit unknown/undisclosed/unverified markers cannot establish accounting
compatibility merely because both observations contain the same string.

`analytics.issuer_metrics.analyze_issuer_measures(measures)` returns derived metrics,
exclusion reasons and a separate collection of reported leverage observations:

- `issuer_ebitda_margin` divides one reported issuer EBITDA by one positive revenue from
  exactly the same source/context. A source definition reference is required. Loss EBITDA
  is valid, but the output is not relabelled as a universally defined EBITDA measure.
- `net_debt_to_ebitda` divides one reported net-debt instant by a positive same-source
  full twelve-month EBITDA ending on that date. Full calendar annual EBITDA qualifies
  at year end; quarter/YTD values are never annualized. Issuer/scope/currency and nonempty
  accounting declarations must match. Measurement basis must be explicitly nominal or
  inflation-adjusted, with matching declared price-level date for inflation adjustment.
- `reported_net_debt_to_ebitda` observations remain separate. No denominator is inferred
  from a rounded source ratio, and a reported ratio cannot replace a blocked calculation.

Duplicate, missing or incompatible inputs retain reasons without numbers. Arithmetic
pins all Decimal context settings at 28 digits/HALF_EVEN; overflow/inexact underflow
excludes only the affected calculation. Derived values always retain
`definition_reconciled=false` and `point_in_time_eligible=false`.

## Immutable publication

`application.issuer_metrics.publish_issuer_metrics(measures, sources, artifacts)` accepts
a URL-to-ArtifactRef mapping containing exactly the referenced source documents. Sources
are public HTTPS metadata without user credentials; the function does not fetch them.
It read-verifies bytes through ArtifactStore and writes a version-1 artifact containing
source URLs/refs, the transcribed observations, calculation version, result and warnings.
The return value supplies the report ref and source/measure/computed/excluded/observed
ratio counts. Retain this manifest and its referenced source/report bytes.

The artifact status is `evidence_only`, with `transcription_verified=false` and no
historical eligibility. Decimal rendering pins capitalization for stable hashes.
Matching inputs yield the same artifact. No database, model or network call is needed
after source preparation; no new CLI, dependency or SQL migration is introduced.

```python
from harns.application.issuer_metrics import publish_issuer_metrics

# Prepare typed observations from a retained, explicitly reviewed source document.
# Values use base monetary units; source/page/definition declarations remain auditable.
publication = publish_issuer_metrics(
    measures,
    {source_url: source_artifact_ref},
    artifacts,
)
report_bytes = artifacts.read(publication.report)
```

Automatic PDF extraction, historical source selection, independently verified issuer
definitions, full EBITDA reconciliation and Scenario 4 integration remain separate work.

## Bounded source feasibility

The official [2026 Q2 presentation](https://tupras.com.tr/assets/uploads/yatirimci-iliskileri/sunum/tupras-2c26-telekonferans-sunumu.pdf)
provides revenue/issuer EBITDA on page 14 and reported net debt/leverage on page 16.
Its EBITDA footnote excludes exchange-related items; it does not quantify a complete
operating-profit-to-EBITDA reconciliation or establish the leverage denominator convention.
Page 2 declares TMS29-adjusted reporting. The
[2025 Q2 presentation](https://tupras.com.tr/assets/uploads/yatirimci-iliskileri/sunum/tupras-2c25-telekonferans-sunumu.pdf)
uses its own reporting vintage; its observations cannot be spliced into the later
document's restated comparative series.

[KAP announcement 1643171](https://kap.org.tr/tr/Bildirim/1643171), displayed on 4 August
2026, says the related investor presentation was available on the company website.
This supports availability before the course cutoff, without certifying that a PDF
retrieved today has the identical historical bytes or proving a timezone/upload instant.

The statutory [H1 2026 report](https://tupras.com.tr/assets/uploads/finansal-rapor/tupras-konsolide-spk-30062026.pdf)
allows an arithmetic bridge from cash plus current financial investments to the
presentation's broader cash total. That agreement does not prove a universal net-debt
inclusion policy. No company-specific formula is hardcoded from it.

The private probe retains both PDFs, local text extraction and explicit transcribed
observations. It computes four EBITDA margins per source, preserves two reported
leverage observations and blocks two leverage recomputations per source for missing
twelve-month EBITDA. Source rights, transcription accuracy, historical vintages and
complete definition reconciliation remain unverified. Source bytes, transcriptions,
financial values and generated reports stay outside Git.
