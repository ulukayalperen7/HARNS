# Issuer-defined source measurements

**Status:** A bounded Python API calculates ratios from explicitly transcribed issuer
measurements and publishes a standalone immutable source-claim artifact. It does not
parse PDFs, certify transcriptions/definitions or grant these inputs historical eligibility.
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
after source preparation. The local import command below adds no dependency or SQL migration.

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
definitions, full EBITDA reconciliation and complete Scenario 4 integration remain separate work.

## Local transcription command

```shell
uv run --locked harns import-issuer-metrics \
  --input /private/references/issuer.transcription.json \
  --source /private/references/presentation.pdf \
  --artifacts /private/references/issuer-artifacts
```

Repeat `--source` for multiple documents; selection order does not matter. No database
connection is used. The command never fetches a source URL or extracts a PDF table.
Prepare UTF-8 JSON with exactly `schema_version`, `sources` and `measures`. Version is
string `"1"`; each source has exactly `url` (public HTTPS metadata) and `digest` (SHA-256
of the selected file bytes). Each measure has all ReportedMeasure fields and every
MeasureContext field from the API contract, including explicit nulls for unknown optional
metadata. No additional fields or duplicate JSON keys are accepted. Monetary values
are ASCII decimal strings (optional sign/exponent, no whitespace or grouping separators)
already scaled to base currency units; dates use `YYYY-MM-DD`.

For example, this is **synthetic input structure**, with a placeholder digest that must
be replaced everywhere by the actual selected document hash:

```json
{
  "schema_version": "1",
  "sources": [{"url": "https://example.invalid/report", "digest": "<SHA256>"}],
  "measures": [{
    "name": "issuer_ebitda", "value": "20", "unit": "TRY",
    "source_ref": "<SHA256>", "page": 2, "definition_ref": "<SHA256>#page=2",
    "context": {
      "issuer_ref": "synthetic:issuer", "scope": "consolidated", "currency": "TRY",
      "period_start": "2026-04-01", "period_end": "2026-06-30",
      "period_basis": "quarter", "accounting_basis": null,
      "measurement_basis": null, "price_level_date": null
    }
  }]
}
```

This single-observation example retains an excluded margin with missing revenue. Add a
`revenue` observation with the exact same source/context and positive value to calculate
the margin. Unknown accounting/measurement metadata cannot establish leverage compatibility.
Do not put private paths, credentials or secrets into source metadata or transcriptions.

The command bounds input reads to 2 MiB for JSON and 32 MiB per source file; empty inputs
fail. Sources must match exactly the distinct referenced digests: missing, wrong, duplicate
or unused selected documents fail. The application validates the entire typed input before
source publication; a storage failure can leave unreferenced objects.

Successful stdout is a JSON manifest with schema_version `"1"`, status `evidence_only`,
`transcription` ArtifactRef for the exact input bytes and nested `publication` containing
the issuer report ref/counts. Save this manifest outside Git alongside the artifact root.
Matching input bytes reproduce identical refs/counts independently of local file paths.
Whitespace changes in transcription JSON change its retained ref while equivalent typed
observations preserve the calculation report. The output and report contain no file paths
added by the importer. Exit 0 means evidence publication succeeded, including excluded
calculations; exit 2 emits a sanitized error/category without source contents or paths.
Transcription accuracy, definitions and historical eligibility remain unverified.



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

## Read-only evidence verification

### Eleven-disclosure TUPRS source execution

The official [financial-report archive](https://www.tupras.com.tr/tr/finansal-bilgiler)
and [earnings-presentation archive](https://www.tupras.com.tr/tr/yatirimci-iliskileri-sunumlar)
provide eleven candidate period documents from2023 year-end through2026 half-year.
Private captures include11 statutory PDFs,11 presentations and11 rendered KAP financial
pages. Identity, fiscal year and period labels match the selected disclosures. This does
not establish complete amendment/revision history or original-time source bytes.

An issuer-page link labelled2024 year-end points to a2024 nine-month KAP disclosure.
The selected annual identity is checked against primary KAP1393446 rather than inferred
from that link label. Raw server-streamed HTTP HTML and admitted rendered financial
captures remain separate; parser identity/visibility guards are not relaxed.

Eleven explicit presentation transcriptions retain114 source observations:72 income
measurements,22 net-debt amounts and20 reported leverage multiples. Existing tools compute
36 same-source EBITDA margins across quarter/YTD/annual and current/prior columns.
Ten selected current periods have standalone quarter margins. The2023 year-end selected
income table is annual; it does not supply a standalone Q4 margin. Its debt chart's second
series is USD billions, not a leverage multiple, so no reported ratio is invented there.
Net debt signs, scales, page locators and document-vintage boundaries remain explicit.

All22 independent leverage recomputations are unavailable. Eleven read-only source-chain
reproductions pass;58 period comparisons retain21 accounting-compatibility and37 missing
prior-year exclusions, with no numeric period differences. Unknown presentation price-level
dates and debt measurement bases remain unknown. Half-year figures are not annualized,
and a rounded reported ratio does not supply a missing denominator.

Separate stored strict/descriptive disclosure runs cover11 events and33 complete1/5/20
scheduled-session price windows. Each conditional return and XU100/declared PETKM-SASA
reference difference matches an independent calculation from stored closes. No endpoint
passes the2026-09-10 cutoff. Two four-scenario stored-view packages preserve these11-event
sources with the existing research views; course completion remains false.

Strict mode withholds measurements. Descriptive windows use explicit Istanbul publication
and close-clock assumptions and inherit price/identity/adjustment/vintage limitations.
The presentation packets are standalone source claims: historical availability at each KAP
release is not certified, and they are not committed as event-time evidence. Footer dates,
statutory disclosure times and earnings-call availability are distinct. These results do
not answer whether comparable improving quarters received better reactions. Source bytes,
values, browser profiles, transcriptions, generated reports and operational scripts stay
outside Git; no runtime dependency, harness behavior or model is changed.

`load_issuer_transcription(manifest_bytes, artifacts)` accepts the saved version-1 import
manifest, validates exact fields/types/counts and read-verifies all source/transcription/
report bytes. It reproduces the importer against a read-only existing-object adapter: a
computed artifact must already exist with its exact hash/size. Modified result values,
verification flags or manifest counts fail. Verification performs no artifact writes or
network/model/database calls. Integrity/reproducibility do not certify financial facts.

The [optional disclosure attachment](DETERMINISTIC_RESEARCH.md#optional-issuer-evidence)
uses this loader, with explicit unverified issuer/filing/time bindings and strict or
descriptive value inclusion gates. It does not establish canonical issuer definitions,
source publication times or point-in-time eligibility.

## Guarded prior-year period changes

`analytics.issuer_changes.compare_issuer_metrics(metrics, descriptive=False)` pairs exact
prior-year calendar windows within one source vintage/issuer/scope/currency/period basis.
It preserves missing/ambiguous/unavailable inputs and incompatible or unknown declared
accounting/inflation bases as exclusions. Strict mode emits no numeric differences.
Explicit descriptive mode can subtract compatible source-defined margin fractions or
leverage multiples; outputs remain accounting_comparable=false and historically ineligible.
Differences are fraction_points/multiple_points, never relative percentage growth or
certified improvement labels. An annual/YTD window is not relabelled as a quarter.

`publish_issuer_changes(manifest, artifacts, descriptive=False)` read-verifies the retained
issuer chain and publishes a separate version-1 evidence-only artifact. Source issuer
report bytes/manifest schemas are unchanged. The report references the exact base report
and transcription, records the mode, exclusions and calculation version.

```shell
uv run --locked harns issuer-changes --manifest /private/references/issuer.import.json \
  --descriptive --artifacts /private/references/issuer-artifacts
```

Input manifests are bounded to 64 KiB; no database/provider/model is used. Add
`--compare-issuer-periods` to disclosure-reaction with issuer bindings to attach this
separate evidence. Only attachments already admitted by descriptive source-time/period
gates receive changes; strict/future attachments contain no changes. This optional mode
uses workflow version3; without it baseline version1/2 bytes remain unchanged. Price
measurements and analytical states are unchanged. Missing price-level declarations in
the two retained real presentations exclude numeric differences; no metadata is inferred
to make the real-data example pass. Independent authored compatible examples verify math.


## Reproduced source coverage inventory

`issuer-coverage` provides a bounded read-only inventory over one to 64 saved issuer
import manifests in one artifact root:

```shell
uv run --locked harns issuer-coverage \
  --manifest /private/references/2026Q2.import.json \
  --manifest /private/references/2026Q1.import.json \
  --artifacts /private/references/issuer-artifacts
```

Each manifest is bounded to 64 KiB. The command reproduces and verifies the complete
source/transcription/report chain before emitting any inventory. Duplicate report digests,
missing or modified artifacts, forged counts and invalid manifests fail with a sanitized
error and exit 2. It performs no network/model/database calls or artifact publication.
The Python entry point is `application.issuer_coverage.inspect_issuer_coverage`.

Schema-1 JSON lists each report/transcription digest, source digests and every metric or
reported-ratio window with issuer, source, dates, basis, availability and exclusion reason.
Counts distinguish computed margins, exact standalone-quarter margins, independently
computed leverage and source-reported leverage. They cover all current **and comparative**
windows in each report; they are not counts of distinct filings or current quarters.
Annual/YTD margins do not establish standalone Q4 coverage. No ratio denominator,
publication clock, original vintage or accounting comparability is inferred.
Report ordering follows report digest; the command does not merge observations across
vintages or combine reports into a financial series.

A read-only execution over the eleven retained TUPRS presentation manifests reproduced
36 margins, including 20 standalone-quarter windows across current/comparative columns,
and 20 reported leverage observations. Independent leverage coverage is zero: 16 windows
lack same-source full-twelve-month EBITDA and six have unverified/incompatible accounting
bases. These are exclusion categories, not evidence of invalid issuer reporting. All
reports retain false historical eligibility and explicit timing/vintage/definition gates.
The generated inventory stays outside Git.

### Evidence still required for strict admission

The official [KAP announcement 1643171](https://www.kap.org.tr/tr/Bildirim/1643171)
currently displays 4 August 2026 at 19:22:20 and declares that the interim financial
reports and presentation were made available on the issuer website. Its correction and
update fields read No. These observations describe that announcement, not the complete
amendment history of every financial report or the historical identity of a website PDF.
They do not resolve the separate financial-report HTML/PDF clock discrepancy documented
in [disclosure evidence](DISCLOSURE_EVIDENCE.md).

Strict closure requires authoritative KAP/MKK or issuer investor-relations evidence of
each original release and revision, including the original document bytes or an
authoritative digest, timestamp/timezone semantics and when the exact presentation became
available. A current website capture alone cannot establish these. The selected filing
IDs and retained document hashes provide the identities for that evidence request.
For independent leverage, the issuer must supply a full-twelve-month EBITDA observation
and net-debt observation with a reconciled inclusion/definition policy, consistent currency,
scope and explicitly compatible inflation price-level basis in the same source vintage.
Rounded leverage and cross-vintage YTD subtraction cannot fill these gaps. Authorized
retention/reuse and instructor acceptance remain separate gates.

## Official presentation-availability acquisition inventory

A bounded public-web review on 20 November 2026 followed the issuer's
[Turkish announcement archive](https://www.tupras.com.tr/tr/duyuru-ve-yayinlar)
to the individual KAP announcements below. Each listed KAP page explicitly states
that the period's investor presentation is available on the issuer website. Each
shows zero attachments, No update and No correction. These are observations about
that announcement; they do not establish a complete revision history.

| Financial period | KAP availability announcement | Displayed submission date and clock |
| --- | --- | --- |
| 2023 annual | [1254632](https://www.kap.org.tr/tr/Bildirim/1254632) | 2024-03-04 21:26:14 |
| 2024 Q1 | [1289852](https://www.kap.org.tr/tr/Bildirim/1289852) | 2024-05-22 19:20:36 |
| 2024 H1 | [1321192](https://www.kap.org.tr/tr/Bildirim/1321192) | 2024-08-05 19:50:52 |
| 2024 nine months | Availability announcement not verified in this review | Unverified |
| 2024 annual | [1393478](https://www.kap.org.tr/tr/Bildirim/1393478) | 2025-02-17 19:31:04 |
| 2025 Q1 | [1431180](https://www.kap.org.tr/tr/Bildirim/1431180) | 2025-04-29 19:19:36 |
| 2025 H1 | [1467958](https://www.kap.org.tr/tr/Bildirim/1467958) | 2025-07-29 19:28:53 |
| 2025 nine months | [1510258](https://kap.org.tr/tr/Bildirim/1510258) | 2025-10-31 19:21:02 |
| 2025 annual | [1554178](https://www.kap.org.tr/tr/Bildirim/1554178) | 2026-02-06 19:24:16 |
| 2026 Q1 | [1602109](https://www.kap.org.tr/tr/Bildirim/1602109) | 2026-05-06 19:27:01 |
| 2026 H1 | [1643171](https://www.kap.org.tr/tr/Bildirim/1643171) | 2026-08-04 19:22:20 |

The issuer archive labels the 2026 Q1 announcement 7 May; the selected KAP page
displays 6 May. Preserve both observations rather than substituting the archive
label for the individual announcement clock. For 2024 nine months, the verified
[financial filing 1353828](https://www.kap.org.tr/tr/Bildirim/1353828) establishes a
separate financial-report identity. The issuer's [results archive](https://www.tupras.com.tr/tr/sonuc-aciklama)
and [Q3 webcast PDF](https://www.tupras.com.tr/assets/uploads/yatirimci-iliskileri/sunum/tupras-3c24-telekonferas-sunumu.pdf)
identify November 5, 2024 as the results and presentation date. The original PDF
publication clock and revision identity remain unverified.

These announcements support period-level availability claims for ten selected
periods. None identifies the presentation's exact download URL, original bytes or
authoritative digest, and the displayed clock does not certify timezone semantics.
The availability announcement must remain distinct from the statutory filing's
release clock. No runtime admission flag changes on the strength of this inventory.

The official [English earnings presentation for 2024 annual results](https://www.tupras.com.tr/assets/uploads/investor-relations/presentation/tupras-q424-results-webcast-presentation.pdf)
is an accessible additional acquisition candidate: page 2 declares IAS 29 reporting,
page 14 supplies annual EBITDA and page 16 supplies net debt. The official
[February 2026 investor presentation](https://www.tupras.com.tr/assets/uploads/investor-relations/presentation/investor_presentation_february_2026.pdf)
and [March 2025 investor presentation](https://www.tupras.com.tr/assets/uploads/investor-relations/presentation/investor-presentation-march-2025.pdf)
are also accessible annual-result candidates. These do not resolve independent
leverage admission: an annual denominator alone does not certify debt inclusion,
EBITDA reconciliation, common inflation price-level declarations or original-vintage
identity. No interim TTM denominator is inferred from reported leverage or assembled
across presentation vintages. Downloaded source bytes and generated evidence remain
outside Git; this inventory is public acquisition metadata, not a retained artifact
manifest or verified financial transcription.
