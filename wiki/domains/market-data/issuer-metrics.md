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

The import accepts explicit transcriptions. Source definitions, accounting
comparability and publication-time eligibility require independent evidence.
[Disclosure study attachments](../research/commands.md#optional-issuer-evidence)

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
This supports availability before the study cutoff, without certifying that a PDF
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
income table is annual and supplies no standalone Q4 margin. The retained transcription
records net debt from page 16, whose second series is USD billions. The separate reported
leverage chart on page 15 was identified in the source review below.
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
sources with the existing research views; original-vintage coverage remains incomplete.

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

The [optional disclosure attachment](../research/commands.md#optional-issuer-evidence)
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

## Official presentation-availability acquisition inventory

The inventory binds each selected filing to the issuer's
[financial reports](https://www.tupras.com.tr/tr/finansal-bilgiler),
[earnings presentations](https://www.tupras.com.tr/tr/yatirimci-iliskileri-sunumlar) and
[announcements](https://www.tupras.com.tr/tr/duyuru-ve-yayinlar). Each selected KAP
financial report contains one consolidated statutory PDF. The report date in the matrix
also identifies the IAS 29 purchasing-power date declared in the statutory attachment.
The statements use thousand TRY. The issuer PDF links are separate archive copies.
The 2025 nine-month PDF is for 30 September even though its filename says 31 October.
The issuer announcement archive's 2024 annual financial-report link resolves to the
nine-month filing. KAP 1393446 and the statutory PDF identify the annual period.

The clocks are source displays on the listed date. In each clock pair, the first is the KAP
HTML submission clock and the second is the KAP PDF cover publication clock. A single
clock means both displays agree. Each presentation notice confirms availability on the
issuer's website and has zero attachments. The correction column gives the notice's
correction and update flags, followed by whether the selected financial filing links a
correction. This review found no separate correction record for these documents in the
checked KAP pages and issuer archive. The findings leave the full publication and revision
history open.

| Period end and statutory IAS 29 price level | Financial report | Issuer webcast PDF and financial pages | KAP presentation notice | Release date | Report clock (HTML / cover) | Notice clock (HTML / cover) | Notice correction / update, filing correction link |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 2023-12-31 annual | [KAP 1254613](https://www.kap.org.tr/tr/Bildirim/1254613), [cover](https://www.kap.org.tr/tr/api/BildirimPdf/1254613), [issuer PDF](https://www.tupras.com.tr/assets/uploads/finansal-rapor/tupras-konsolide-spk-31122023.pdf) | [PDF](https://www.tupras.com.tr/assets/all-pdfs/tupras-4uncu-ceyrek-sonuclari-telekonferans-sunumu-2023.pdf), pp. 13, 15, 16 | [KAP 1254632](https://www.kap.org.tr/tr/Bildirim/1254632), [cover](https://www.kap.org.tr/tr/api/BildirimPdf/1254632) | 2024-03-04 | 19:33:32 | 21:26:14 | No / No, none linked |
| 2024-03-31 Q1 | [KAP 1289777](https://www.kap.org.tr/tr/Bildirim/1289777), [cover](https://www.kap.org.tr/tr/api/BildirimPdf/1289777), [issuer PDF](https://www.tupras.com.tr/assets/uploads/finansal-rapor/tupras-konsolide-spk-31032024.pdf) | [PDF](https://www.tupras.com.tr/assets/uploads/investor-relations/presentation/tupras-1c-sonuclari-telekonferans-sunumu-2024.pdf.pdf), pp. 13, 15 | [KAP 1289852](https://www.kap.org.tr/tr/Bildirim/1289852), [cover](https://www.kap.org.tr/tr/api/BildirimPdf/1289852) | 2024-05-22 | 18:29:38 | 19:20:36 | No / No, none linked |
| 2024-06-30 H1 | [KAP 1321133](https://www.kap.org.tr/tr/Bildirim/1321133), [cover](https://www.kap.org.tr/tr/api/BildirimPdf/1321133), [issuer PDF](https://www.tupras.com.tr/assets/uploads/finansal-rapor/tupras-konsolide-spk-20243006.pdf) | [PDF](https://www.tupras.com.tr/assets/uploads/yatirimci-iliskileri/sunum/tupras-2C24-telekonferans-sunumu.pdf), pp. 14, 16 | [KAP 1321192](https://www.kap.org.tr/tr/Bildirim/1321192), [cover](https://www.kap.org.tr/tr/api/BildirimPdf/1321192) | 2024-08-05 | 18:20:05 | 19:50:52 | No / No, none linked |
| 2024-09-30 9M | [KAP 1353828](https://www.kap.org.tr/tr/Bildirim/1353828), [cover](https://www.kap.org.tr/tr/api/BildirimPdf/1353828), [issuer PDF](https://www.tupras.com.tr/assets/uploads/finansal-rapor/tupras-konsolide-spk-30092024.pdf) | [PDF](https://www.tupras.com.tr/assets/uploads/yatirimci-iliskileri/sunum/tupras-3c24-telekonferas-sunumu.pdf), pp. 13, 15 | [KAP 1353858](https://www.kap.org.tr/tr/Bildirim/1353858), [cover](https://www.kap.org.tr/tr/api/BildirimPdf/1353858) | 2024-11-05 | 18:21:33 | 19:22:13 | No / No, none linked |
| 2024-12-31 annual | [KAP 1393446](https://www.kap.org.tr/tr/Bildirim/1393446), [cover](https://www.kap.org.tr/tr/api/BildirimPdf/1393446), [issuer PDF](https://www.tupras.com.tr/assets/uploads/finansal-rapor/tupras-konsolide-spk-31122024.pdf) | [PDF](https://www.tupras.com.tr/assets/uploads/yatirimci-iliskileri/sunum/tupras-4c24-telekonferans-sunumu.pdf), pp. 14, 16 | [KAP 1393478](https://www.kap.org.tr/tr/Bildirim/1393478), [cover](https://www.kap.org.tr/tr/api/BildirimPdf/1393478) | 2025-02-17 | 18:26:35 / 18:26:33 | 19:31:04 / 19:31:02 | No / No, none linked |
| 2025-03-31 Q1 | [KAP 1431089](https://www.kap.org.tr/tr/Bildirim/1431089), [cover](https://www.kap.org.tr/tr/api/BildirimPdf/1431089), [issuer PDF](https://www.tupras.com.tr/assets/uploads/finansal-rapor/tupras-konsolide-spk-31032025.pdf) | [PDF](https://www.tupras.com.tr/assets/uploads/yatirimci-iliskileri/sunum/tupras-1c25-telekonferans-sunumu.pdf), pp. 13, 15 | [KAP 1431180](https://www.kap.org.tr/tr/Bildirim/1431180), [cover](https://www.kap.org.tr/tr/api/BildirimPdf/1431180) | 2025-04-29 | 18:21:36 / 18:21:34 | 19:19:36 / 19:19:35 | No / No, none linked |
| 2025-06-30 H1 | [KAP 1467923](https://www.kap.org.tr/tr/Bildirim/1467923), [cover](https://www.kap.org.tr/tr/api/BildirimPdf/1467923), [issuer PDF](https://www.tupras.com.tr/assets/uploads/finansal-rapor/tupras-konsolide-spk-30.06.2025.pdf) | [PDF](https://www.tupras.com.tr/assets/uploads/yatirimci-iliskileri/sunum/tupras-2c25-telekonferans-sunumu.pdf), pp. 14, 16 | [KAP 1467958](https://www.kap.org.tr/tr/Bildirim/1467958), [cover](https://www.kap.org.tr/tr/api/BildirimPdf/1467958) | 2025-07-29 | 18:33:39 | 19:28:53 / 19:28:52 | No / No, none linked |
| 2025-09-30 9M | [KAP 1510162](https://www.kap.org.tr/tr/Bildirim/1510162), [cover](https://www.kap.org.tr/tr/api/BildirimPdf/1510162), [issuer PDF](https://www.tupras.com.tr/assets/uploads/finansal-rapor/tupras-konsolide-spk-31102025.pdf) | [PDF](https://www.tupras.com.tr/assets/uploads/yatirimci-iliskileri/sunum/tupras-3c25-telekonferans-sunumu.pdf), pp. 13, 15 | [KAP 1510258](https://www.kap.org.tr/tr/Bildirim/1510258), [cover](https://www.kap.org.tr/tr/api/BildirimPdf/1510258) | 2025-10-31 | 18:19:22 / 18:19:21 | 19:21:02 / 19:21:01 | No / No, none linked |
| 2025-12-31 annual | [KAP 1554106](https://www.kap.org.tr/tr/Bildirim/1554106), [cover](https://www.kap.org.tr/tr/api/BildirimPdf/1554106), [issuer PDF](https://www.tupras.com.tr/assets/uploads/finansal-rapor/tupras-konsolide-spk-31122025.pdf) | [PDF](https://www.tupras.com.tr/assets/uploads/yatirimci-iliskileri/sunum/tupras-4c25-telekonferans-sunumu.pdf), pp. 14, 16 | [KAP 1554178](https://www.kap.org.tr/tr/Bildirim/1554178), [cover](https://www.kap.org.tr/tr/api/BildirimPdf/1554178) | 2026-02-06 | 18:34:29 / 18:34:27 | 19:24:16 / 19:24:15 | No / No, none linked |
| 2026-03-31 Q1 | [KAP 1602029](https://www.kap.org.tr/tr/Bildirim/1602029), [cover](https://www.kap.org.tr/tr/api/BildirimPdf/1602029), [issuer PDF](https://www.tupras.com.tr/assets/uploads/finansal-rapor/tupras-konsolide-spk-31032026.pdf) | [PDF](https://www.tupras.com.tr/assets/uploads/yatirimci-iliskileri/sunum/tupras-1c26-telekonferans-sunumu.pdf), pp. 14, 16 | [KAP 1602109](https://www.kap.org.tr/tr/Bildirim/1602109), [cover](https://www.kap.org.tr/tr/api/BildirimPdf/1602109) | 2026-05-06 | 18:18:37 / 18:18:35 | 19:27:01 / 19:27:00 | No / No, none linked |
| 2026-06-30 H1 | [KAP 1643116](https://www.kap.org.tr/tr/Bildirim/1643116), [cover](https://www.kap.org.tr/tr/api/BildirimPdf/1643116), [issuer PDF](https://www.tupras.com.tr/assets/uploads/finansal-rapor/tupras-konsolide-spk-30062026.pdf) | [PDF](https://www.tupras.com.tr/assets/uploads/yatirimci-iliskileri/sunum/tupras-2c26-telekonferans-sunumu.pdf), pp. 14, 16 | [KAP 1643171](https://www.kap.org.tr/tr/Bildirim/1643171), [cover](https://www.kap.org.tr/tr/api/BildirimPdf/1643171) | 2026-08-04 | 18:24:32 / 18:24:31 | 19:22:20 / 19:22:19 | No / No, none linked |

### 5 November 2024 presentation

The statutory filing displays 18:21:33. KAP notice 1353858 states that the presentation
was already available on the issuer's site at the notice's displayed time of 19:22:13.
[KAP statutory filing](https://www.kap.org.tr/tr/Bildirim/1353828),
[availability notice](https://www.kap.org.tr/tr/Bildirim/1353858),
[notice PDF](https://www.kap.org.tr/tr/api/BildirimPdf/1353858#page=2).

The issuer's results archive and both language versions of the deck are dated
5 November. [Results archive](https://www.tupras.com.tr/tr/sonuc-aciklama),
[Turkish deck](https://www.tupras.com.tr/assets/uploads/yatirimci-iliskileri/sunum/tupras-3c24-telekonferas-sunumu.pdf),
[English deck](https://www.tupras.com.tr/assets/uploads/investor-relations/presentation/tupras-q324-results-webcast-presentation.pdf).

The Turkish PDF retrieved from Tüpraş matches the bytes of the
[6 November 2024 08:15:35 UTC Wayback capture of the issuer URL](https://web.archive.org/web/20241106081535id_/https://www.tupras.com.tr/assets/uploads/yatirimci-iliskileri/sunum/tupras-3c24-telekonferas-sunumu.pdf).
Both have SHA-256 `c7ef1cd289a2a684d844b2675b8778cada0ffbaad511574d5232b29c8d6bc2cd`.
This pins the Turkish file at the crawl time. The KAP notice names the issuer site
without giving a file URL or digest. The exact upload instant, exact bytes at 19:22:13
and any intervening versions remain open. The byte match covers the Turkish PDF.

### Presentation versions and input coverage

The date on each Turkish deck and any later file metadata describe the retrieved copy.
Five Turkish copies have dates later than their availability notices. The 2024 annual
deck is dated the same day, with PDF creation and modification metadata later than
the notice. These observations leave the first-release copy open in those rows.
For 2026 Q1, the English deck is dated 6 May. The Turkish issuer archive labels the
announcement 7 May, and the individual KAP notice displays 6 May.
[English 2026 Q1 deck](https://www.tupras.com.tr/assets/uploads/investor-relations/presentation/tupras-q126-results-webcast-presentation.pdf).

| Period | Date on the Turkish webcast PDF | EBITDA and leverage inputs found |
| --- | --- | --- |
| 2023 annual | 2024-03-05, after notice | Annual EBITDA. Page 15 shows a reported multiple. Page 16 shows net debt in TRY and USD. |
| 2024 Q1 | 2024-05-22 | Quarter EBITDA, closing net debt and reported multiple. Full twelve months open. |
| 2024 H1 | 2024-10-01, after notice | Quarter and H1 EBITDA, closing net debt and reported multiple. Full twelve months open. |
| 2024 9M | 2024-11-05 | Quarter and 9M EBITDA, closing net debt and reported multiple. Full twelve months open. |
| 2024 annual | 2025-02-17 | Quarter and annual EBITDA, closing net debt and reported multiple. Annual statutory bridge below. |
| 2025 Q1 | 2025-06-12, after notice | Quarter EBITDA, closing net debt and reported multiple. Full twelve months open. |
| 2025 H1 | 2025-07-29 | Quarter and H1 EBITDA, closing net debt and reported multiple. Full twelve months open. |
| 2025 9M | 2025-10-31 | Quarter and 9M EBITDA, closing net debt and reported multiple. Full twelve months open. The EBITDA on page 3 is explicitly unindexed to Q3 purchasing power. |
| 2025 annual | 2026-02-19, after notice | Quarter and annual EBITDA, closing net debt and reported multiple. Annual statutory bridge below. |
| 2026 Q1 | 2026-05-07, after notice | Quarter EBITDA, closing net debt and reported multiple. Full twelve months open. |
| 2026 H1 | 2026-08-04 | Quarter and H1 EBITDA, closing net debt and reported multiple. Full twelve months open. |

Each deck's reporting note refers to TMS 29, the Turkish equivalent of IAS 29.
Its earnings table shows revenue and issuer EBITDA in million TRY and describes the
exclusion of exchange-rate items. The net-debt charts report in billion TRY, with a
separate USD series in the 2023 annual deck. The statutory basis establishes consolidated
scope and the exact period-end price level for the statutory figures. A deck-wide IAS 29
statement alone leaves the exact price-level basis and inclusion policy of each adjusted
measure open. Keep quarter, YTD, annual and comparative columns within their own
document vintage. For 2023 annual, the net debt definition and price-level bridge to annual
EBITDA remain open.

### Independent annual net debt / TTM EBITDA checks

The 2024 and 2025 statutory attachments contain full-year consolidated accounts with
all bridge inputs in thousand TRY. Each current-year bridge uses the same statement set
and IAS 29 purchasing power at its own year end. Annual EBITDA covers 1 January through
31 December, the twelve months ending on the balance sheet date.

| Input (thousand TRY) | FY2024 at 31 December 2024 prices | FY2025 at 31 December 2025 prices |
| --- | ---: | ---: |
| Total borrowings | 18,988,635 | 50,249,485 |
| Balance sheet cash and cash equivalents, note 5 | 73,534,436 | 107,237,211 |
| **Net debt (borrowings less cash)** | **−54,545,801** | **−56,987,726** |
| Operating profit | 35,709,966 | 41,646,897 |
| Add depreciation and amortization | 9,616,110 | 14,625,862 |
| Add trade-payable FX loss | 12,020,904 | 13,217,268 |
| Subtract trade-receivable FX income | 3,258,953 | 625,471 |
| Add deferred-purchase financing expense | 5,788,370 | 5,874,838 |
| Subtract deferred-sale financing income | 10,003,705 | 11,554,696 |
| Add share of equity-accounted investees' profit | 1,442,085 | 1,272,340 |
| **Reconstructed annual EBITDA** | **51,314,777** | **64,457,038** |
| **Net debt / reconstructed annual EBITDA** | **−1.0630×** | **−0.8841×** |

- FY2024 inputs appear on PDF pages 9–10, 12, 33, 35 and 55, including notes 5, 7
  and 23. EBITDA and net debt round to the independently
  published 51,315 and −54,546 million TRY on printed page 98 (PDF page 51) of the
  integrated report.
  The KAP activity-report notice is dated 6 March 2025, after the February results.
  [KAP financial filing](https://www.kap.org.tr/tr/Bildirim/1393446),
  [statutory PDF](https://www.tupras.com.tr/assets/uploads/finansal-rapor/tupras-konsolide-spk-31122024.pdf),
  [KAP activity-report notice](https://www.kap.org.tr/tr/Bildirim/1401146),
  [integrated report](https://www.tupras.com.tr/assets/uploads/entegre-faaliyet/tupras-2024-entegre-faaliyet-raporu.pdf#page=51).
- FY2025 inputs appear on PDF pages 9, 12, 37–38 and 57–58, including notes 5, 6, 21
  and 22. EBITDA and net debt round to the independently published 64,457 and −56,988
  million TRY on printed page 104 (PDF page 106) of the integrated report. The KAP
  activity-report notice is dated 17 February 2026, after the 6 February results.
  [KAP financial filing](https://www.kap.org.tr/tr/Bildirim/1554106),
  [statutory PDF](https://www.tupras.com.tr/assets/uploads/finansal-rapor/tupras-konsolide-spk-31122025.pdf),
  [KAP activity-report notice](https://www.kap.org.tr/tr/Bildirim/1557178),
  [integrated report](https://www.tupras.com.tr/assets/uploads/entegre-faaliyet/tupras-2025-entegre-faaliyet-raporu.pdf#page=106).

In both annual cases, deck revenue agrees with the consolidated statutory revenue at the
deck's displayed precision. The independent bridges also reproduce the published annual
EBITDA and closing net debt at their displayed precision. The issuer's
EBITDA footnote describes the FX exclusion. The additional financing and equity-accounted
lines are inferred from the statutory reconciliation and matched against both published
annual EBITDA amounts. The calculations use amounts from the statements and do not
use the published leverage multiples. Borrowings include leases and accrued interest.
The cash input is the balance sheet total. FY2025 note 29 gives a different
capital-management net financial debt amount of −41,455,028 thousand TRY using a
different cash basis and deducts financial investments. The EBITDA bridge uses the issuer's EBITDA series with inventory
effects included. The deck reports inventory-adjusted EBITDA separately.

The FY2025 integrated report presents FY2024 comparative EBITDA of 67,167 million TRY
and net debt of −71,396 million TRY on the FY2025 price basis. Those figures belong to
that comparative column. Use the FY2024 statement set for FY2024 year-end purchasing
power. The two annual ratios above are source checks and do not update the stored
reaction results or certify the methodology for other periods.

### Open source requirements

- Obtain a KAP/MKK or issuer release record with timestamp semantics, time zone and
  revision history, plus original files or authoritative digests for each first-release
  presentation. For November 2024, bind the file at the time of the KAP notice or obtain
  the issuer's version history through the next-day capture.
- Obtain a period-specific full twelve-month EBITDA series for the interim dates and
  the remaining net-debt and EBITDA inclusion policies. Require consolidated TRY figures
  at a documented common IAS 29 price level and a reconciled definition for every period
  to be compared. A later comparative column supplies evidence only for its own vintage.
- Confirm authorized retention and reuse separately from source eligibility. The
  matrix, clock observations and arithmetic are documentation evidence. Strict
  point-in-time admission remains open.
