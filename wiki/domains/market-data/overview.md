# Market data

## Purpose and scope

Own capture, normalization, source identity, time and immutable publication for retained
financial inputs. Scenario-specific calculations belong to [research](../research/overview.md).

## Modules

| Page | When to read |
| --- | --- |
| [Provenance](provenance.md) and [data dictionary](data-dictionary.md) | Interpret units, source and effective times, calendars, identity and artifact references |
| [Validation evidence](validation-evidence.md) and [macro evaluation](macro-context-evaluation.md) | Check observed source coverage, eligibility limits and evaluated context selection |
| [SQLite workspace](sqlite-workspace.md) | Locate persisted records, initialize an isolated workspace or create a consistent backup |
| [BIST bulletin audit](bist-bulletins.md) | Compare official daily exchange observations with a pinned provider snapshot |
| [Disclosure evidence](disclosure-evidence.md) and [issuer metrics](issuer-metrics.md) | Interpret retained KAP filings, accounting definitions, TUPRS source coverage and revisions |
| [Macro context](macro-context.md) and [context ingestion](context-ingestion.md) | Import and select FX, macro, news and permitted speech records at a cutoff |

## Rules and verification

Keep captures and their manifest references together. Report missing or unverified source
properties explicitly. Verify eligibility independently of the fact that a file was
retrieved, hashed or compared. Review the
[historical data validation](validation-evidence.md) for exercised inputs.

## BIST Equity Market calendar

The installed XIST calendar covers January 2023 through December 2027. Each
edition retains source URLs and digests for annual holiday exceptions. The
calendar includes the February 2023 closure and cancellation of that day's
trades. Unpublished dates fail with a coverage error. The 2022 reference
remains separate for archived research. [2023 equity holiday notice](https://borsaistanbul.com/files/pay-piyasasi-2023-yili-tatil-tablosu.pdf) · [February 2023 exchange notice](https://www.kap.org.tr/en/Bildirim/1111497) · [2027 equity holiday notice](https://www.borsaistanbul.com/files/equity-market-2027-holiday-schedule.pdf)

HARNS records the current ordinary equity schedule for 2027 in Europe/Istanbul.
The scheduled opening-auction collection starts at 09:40 and trading ends at
18:10 on full days and 12:40 on half days. Historical session times, actual
publication times, and unannounced deviations remain unverified. Completed
research and pending operations retain their original calendar edition.
[Equity Market Procedure, Annex 11](https://www.borsaistanbul.com/files/equity-market-procedure.pdf)

## Instruments and price acquisition

The installed directory is an offline bootstrap from the KAP directory and
exchange notices. In Markets, **Search OpenFIGI** discovers BIST equity
identifiers beyond the bootstrap and saves new matches in the workspace. Only
the public search text is sent. OpenFIGI search has no exchange-verified listing
status or effective dates. Those matches remain marked unverified until an
authorized update arrives. A failed search, no matches, or omission from an
update leaves previously saved instruments available. [OpenFIGI API](https://www.openfigi.com/api/documentation) · [KAP company directory](https://www.kap.org.tr/en/bist-sirketler)

Use **Update verified listings** with a UTF-8 export prepared from exchange
notices or licensed reference data. Supply the publication reference and date,
and the header `ISIN,FIGI,Ticker,Name,Status,EffectiveDate,PreviousTicker`.
Supply at least one stable identifier. `Status` is `listed` or `delisted`.
Use the actual effective date in ISO format. `PreviousTicker` explicitly links
an existing listing when adding its stable identifier or recording a rename.
Use the existing ticker in that column when adding identifiers to a bootstrap
record whose ticker stayed the same. Include an explicit delisting event.
Conflicting identifiers, ticker reuse between distinct identities and stale events
require review and reject the batch. Dates spanning a rename require separate
price requests. Saved prices, watchlist entries, portfolio lots and research keep
their original identifiers or symbols and resolve through retained aliases.
KAP's automated reference-data API requires a subscription and authorization.
[MKK KAP data service](https://www.kap.org.tr/tr/api/about/content-file/8a019492945fbe080194b26d8bed4873) · [Exchange ticker notices](https://www.borsaistanbul.com/files/duyuru-41008-EN.pdf)

Open a ticker in Markets and choose **Get prices**. Import an authorized UTF-8
daily CSV with the header `Date,Open,High,Low,Close,Volume`. Enter the source
and whether it reports unadjusted or split-adjusted, dividend-exclusive prices.
HARNS keeps the original bytes, dates, units, source declaration, quality
diagnostics and calendar with the snapshot. A file import establishes neither
the source's authenticity nor the historical publication time. Unadjusted
prices can be charted and screened by level and volume. Split-adjusted prices
are required for return-based screens and the existing research workflows.

Yahoo Finance retrieval is an explicit option for users who already have
permission for automated retrieval, private retention and analysis. It reuses a
complete capture from the previous 24 hours for the same ticker and range when
available. A rate-limit response pauses new requests for one minute in the
running app. Fresh acquisition, screening and replay never substitute one
provider's prices for another. Market data should stay within permitted
workspace use. Public availability and the yfinance software license do not
confer data rights. [Yahoo terms](https://legal.yahoo.com/us/en/yahoo/terms/otos/index.html?ncid=mbr_idnedulnk00000001) · [Borsa İstanbul data dissemination](https://www.borsaistanbul.com/en/data/data-dissemination)

## Source anchors

[Source adapters](../../../src/harns/data/) · [storage](../../../src/harns/storage/)
· [reference and price contracts](../../../src/harns/domain/)
