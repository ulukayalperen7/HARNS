# Local financial disclosure evidence

**Status:** Offline KAP financial HTML evidence import is implemented. Canonical facts,
financial ratios, revision/as-of selection and Scenario 4 price-reaction research are not.

## Operation

Provide an authorized local DOM capture of an individual Turkish KAP financial report,
after the page has rendered in a normal browser. Capture the document's outerHTML and
preserve origin/time separately when available. The importer does not execute scripts or
retrieve the page. Unrendered streamed HTTP with hidden transport content is rejected.

```shell
uv run --locked harns import-kap --input /private/references/financial-report.dom.html --disclosure-id 1643116 --artifacts artifacts/disclosures
```

This command needs no database, provider credentials, network or model. Exit 0 returns
an `evidence_only` manifest with source/evidence SHA-256 references and table/row counts.
Exit 2 reports a safe failure category without source content or paths. Inputs are bounded
at 10 MiB and 128 element nesting levels. Unsupported/ambiguous shapes fail; success does
not certify source authenticity or retention rights.

Exact supplied file bytes are archived and read-verified. JSON evidence links the capture
hash, parser/schema version and UTC import time. Same bytes/ID/import instant yield the
same manifest independent of the caller's timezone. A new CLI import records a new actual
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
stay distinct. No number, currency scale, YTD/quarter basis, inflation adjustment, EBITDA
or net-debt formula is inferred from column positions.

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

Next: verified numeric/column mappings, units, period/accounting/revision compatibility,
explicit EBITDA/net-debt definitions, canonical publication and cutoff-controlled price
reaction. Instructor acceptance of official/free sources instead of Fintables and
authorized retention/reuse remain open in [C4](OPEN_QUESTIONS.md#course-mvp).
Local captures/full evidence stay outside Git.
