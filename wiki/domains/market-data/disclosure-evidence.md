# Local financial disclosure evidence

**Status:** Offline KAP financial HTML evidence import and bounded source-reported
monetary observations and derived operating/net profit margins are implemented. Canonical
facts, verified accounting comparability, EBITDA/leverage ratios, revision/as-of selection
and complete Scenario 4 coverage are not.
Stored descriptive price-reaction research requires explicit clock assumptions.

## Operation

Provide an authorized local DOM capture of an individual Turkish KAP financial report,
after the page has rendered in a normal browser. Capture the document's outerHTML and
preserve origin/time separately when available. The importer does not execute scripts or
retrieve the page. Unrendered streamed HTTP with hidden transport content is rejected.

```shell
uv run --locked harns import-kap --input /private/references/financial-report.dom.html --disclosure-id 1643116 --artifacts artifacts/disclosures
```

This command needs no database, provider credentials, network or model. Exit 0 returns
an `evidence_only` schema-3 manifest with source/evidence/reported-facts/reported-metrics
SHA-256 references and table/row/fact/metric/comparison/exclusion counts. Metric and
comparison counts include records whose numeric value is excluded; metric_exclusion_count
counts unavailable metrics. Read the artifact's reasons to distinguish measured values.
Exit 2 reports a safe failure category without source content or paths. Inputs are bounded
at 10 MiB and 128 element nesting levels. Unsupported/ambiguous shapes fail; success does
not certify source authenticity or retention rights.

Exact supplied file bytes are archived and read-verified. JSON evidence links the capture
hash, parser/schema version and UTC import time. Same bytes/ID/import instant yield the
same manifest independent of the caller's timezone. Financial Decimal JSON uses pinned
capitalization so scientific notation does not change hashes with caller settings.
A new CLI import records a new actual
import time; it is not a database snapshot/run. Keep metadata and referenced bytes. Do not
render raw untrusted HTML as application content or treat its text as instructions.

## Evidence contract

Preserve current disclosure ID from visible EN navigation, canonical URL, issuer route/raw
labels, FR type, declared year/period label and displayed Gönderim Tarihi. Issuer routes
are source evidence, not verified HARNS mappings. Other disclosure links are raw references,
not automatically corrections. Timezone, published_at, known_at and source-capture time
remain unknown; revision status is unverified and point-in-time eligibility is false.
Import time is not publication time.

Each table keeps its role and own immediately preceding unit/scope header, ordered source
rows/cells, taxonomy keys, Turkish text, classes, cell/descendant titles, positions and spans. Nested label
rows are excluded. Hidden English, hidden-attribute and inert subtrees cannot establish
evidence. Zero source spans are retained without expanding a grid. Empty and zero values
stay distinct. Raw evidence retains source representations without numeric interpretation.

## Reported monetary observations

The same command normalizes seven exact concepts from consolidated industrial balance
sheets (`tbl_general_role_210015`) and income statements (`tbl_general_role_310000`):

- `ifrs-full_CashAndCashEquivalents`
- `kap-fr_CurrentBorowings` (source spelling)
- `kap-fr_CurrentPortionOfNoncurrentBorrowings`
- `ifrs-full_LongtermBorrowings`
- `ifrs-full_Revenue`
- `ifrs-full_ProfitLossFromOperatingActivities`
- `ifrs-full_ProfitLoss`

Only explicit `TL` and `1.000 TL` units map to TRY at scale 1 or 1000. Turkish grouped
numbers and decimal commas are parsed exactly and checked against numeric titles; unit
scaling does not depend on ambient Decimal precision. Blank/dash values remain missing.
One simple positive-span header binds dated contexts to explicit value-column IDs.
Rows require an empty nondimensional context and a supported taxonomy label role;
segment/dimensional or ambiguous rows are excluded instead of becoming company totals.
Exact context labels/dates distinguish instant, calendar-quarter, YTD and annual windows.
An explicit three-month label cannot describe a six-month window. No YTD subtraction,
child-total addition, EPS/ratio normalization, EBITDA or net-debt calculation is performed.

Each observation preserves the disclosure identity/time, issuer route, full taxonomy key,
row/cell/context positions, raw text/unit, period dates/basis and exact reported/base-unit
values. Comparative figures remain attached to the filing that contains them. Accounting
basis and publication/known times remain unknown; revisions are unverified and historical
eligibility remains false. Operating profit is not treated as EBITDA.

A separate version-1 reported-facts artifact links the exact capture and schema-1 source
evidence references. Existing source/evidence bytes remain immutable. Unsupported roles,
ambiguous layouts and invalid values have explicit exclusions; nonselected populated
concepts are listed as unmapped. This bounded profile does not certify complete coverage
or produce a canonical fundamental snapshot.

## Derived margins and period differences

The importer derives only operating profit / revenue and period profit / revenue from
matched consolidated income-statement contexts. Positive finite revenue is required;
losses and zero profit are valid. Missing/duplicate/nonfinite/mismatched inputs and
numeric overflow/inexact underflow retain reasons without erasing other metrics.
Both input facts remain attached as lineage. Derived values remain historically ineligible.

Default imports compute within-period margins but block numeric period comparisons for
unknown accounting compatibility. Add `--descriptive` to permit explicitly unverified
same-filing prior-year margin differences. Pairing requires matching issuer, source filing/
time, scope, currency and calendar window; quarter and YTD stay separate. A difference
of .05 means 5 percentage points, not 5% relative growth. No cross-filing growth, YTD
subtraction or improving-quarter classification is produced. EBITDA margin and Net Debt /
EBITDA remain explicitly unsupported; operating profit cannot substitute for EBITDA.

The version-1 metrics artifact links the exact capture, source evidence and version-1
reported facts; matching source/ID/import time preserves their references. The reaction
command accepts saved schema-2 and schema-3 manifests and resolves the same source
evidence. A derived artifact does not make the evidence a canonical fundamental snapshot.
See [calculation contract](../research/methodology.md#implemented-source-reported-margins).

## Source feasibility

KAP's [REST description](https://www.kap.org.tr/tr/api/about/content-file/8a019492945fbe080194b26d8bed4873)
requires a distribution agreement and authorization and directs high-volume requests to
that service. No paid credentials or bulk downloader is added. KAP
[help](https://kap.org.tr/tr/icerik/Diger/yardim) describes financial-table/announcement-date
downloads; this does not establish redistribution or model-training rights.

The [Tüpraş summary page](https://www.kap.org.tr/tr/sirket-finansal-bilgileri/4028e4a140f2ed720140f37f139c01bc)
warns about delayed updates and comparative-period changes not represented by its summary.
Individual filings are necessary for historical work. Two bounded public-page checks,
[2025 six-month report](https://www.kap.org.tr/tr/Bildirim/1467923) and
[2026 six-month report](https://www.kap.org.tr/tr/Bildirim/1643116), each retain 5 tables
and 738 direct source rows after normal browser rendering. Displayed local times are
2025-07-29 18:33:39 and 2026-08-04 18:24:32, without timezone/availability certification.
This verifies those shapes only, not every issuer, filing or correction.

Horizon completeness needs actual disclosure evidence and a declared event anchor.
The BIST scheduled grid has 27 sessions after the displayed 4 August 2026 date through
10 September 2026; its 20th date is 1 September. That count does not establish price
availability or eligible entry. Do not label every Q2 window incomplete merely because
the course example says it may be incomplete.

Next: broader verified mappings and period/accounting/revision compatibility,
explicit EBITDA/net-debt definitions, canonical publication and cutoff-controlled price
reaction workflow. The [pure price-reaction core](../research/methodology.md#implemented-disclosure-price-reaction-core)
requires explicit session closes and eligible publication/known-time event inputs; it does
not infer them from this evidence-only import. The
[stored descriptive workflow](../research/commands.md#disclosure-reaction-workflow)
uses explicit clock assumptions while preserving unknown source times and false
eligibility. Instructor acceptance of official/free sources instead of Fintables and
authorized retention/reuse remain open in [C4](../../project/open-questions.md#course-mvp).
Local captures/full evidence stay outside Git.

## TUPRS publication and document versions

The eleven-period source matrix links the statutory filings, their PDF covers, the issuer
decks and the separate KAP presentation notices. Six statutory filings and seven
presentation notices have different HTML submission and PDF cover publication clocks
within the same date. For example, the 2026 H1 report displays 18:24:32 in HTML and
18:24:31 on its KAP PDF cover. Preserve each display with its source. KAP timestamp
semantics and the complete revision history remain open.
[Source matrix](issuer-metrics.md#official-presentation-availability-acquisition-inventory),
[2026 H1 report](https://www.kap.org.tr/tr/Bildirim/1643116),
[2026 H1 cover](https://www.kap.org.tr/tr/api/BildirimPdf/1643116).

For the 5 November 2024 results, the financial report displays 18:21:33. The separate
notice at 19:22:13 says the deck was available on the issuer's website. Its attachment
count is zero. A next-day archive capture verifies the Turkish deck bytes at the crawl
time. The exact file at the notice time remains open.
[Financial report](https://www.kap.org.tr/tr/Bildirim/1353828),
[availability notice](https://www.kap.org.tr/tr/Bildirim/1353858),
[deck version evidence](issuer-metrics.md#5-november-2024-presentation).
