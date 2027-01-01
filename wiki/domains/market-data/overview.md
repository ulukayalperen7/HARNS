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

For a scheduled publisher export, run the same transactional import against
an initialized workspace after confirming the source and retention rights.

```sh
harns --database /private/workspace/harns.sqlite import-listing-updates \
  --input listings.csv --source "Exchange reference export" \
  --source-date YYYY-MM-DD --authorized
```

Open a ticker in Markets and choose **Get prices**. Import an authorized UTF-8
daily CSV with the header `Date,Open,High,Low,Close,Volume`. Enter the source
and whether it reports unadjusted or split-adjusted, dividend-exclusive prices.
HARNS keeps the original bytes, dates, units, source declaration, quality
diagnostics and calendar with the snapshot. A file import establishes neither
the source's authenticity nor the historical publication time. Unadjusted
prices can be charted and screened by level and volume. Split-adjusted prices
are required for return-based screens and the existing research workflows.

**Connect Twelve Data** in the price form to use your own entitled account. HARNS
stores its key in Windows Credential Manager or macOS Keychain, and sends the
ticker, exchange, dates and price adjustment to the vendor after confirmation.
The adapter uses the daily `/time_series` API and validates the returned symbol,
MIC, quote currency, interval, timezone and asset type. The chart reports the
last returned trading date, historical ranges and missing recent observations.
BIST is an end-of-day feed. The current Markets view offers daily history and
does not offer live or delayed intraday quotes. [BIST coverage and trial symbol](https://twelvedata.com/exchanges/xist) · [API authentication](https://twelvedata.com/docs/introduction/libraries) · [Historical OHLCV](https://support.twelvedata.com/en/articles/12682324-end-of-day-eod-pricing-market-data)

A fully verified capture from the past 24 hours can satisfy a second request
for the same provider, instrument, price basis and covered sessions. A rate
limit pauses requests to that provider in the running app. Ask for only newer
dates to extend coverage in a separate capture. Historical split-adjusted
captures may be different vintages, so HARNS keeps each snapshot separate.
The existing explicit Yahoo capture contract remains available where the
operator has the required rights. [Yahoo terms](https://legal.yahoo.com/us/en/yahoo/terms/otos/index.html?ncid=mbr_idnedulnk00000001)

### Available sources and licensing

Pricing and access reviewed on 2026-12-30. Confirm the applicable dataset terms
with the provider before relying on retention, display or redistribution rights.

| Source | Published access and cadence | HARNS path |
| --- | --- | --- |
| [OpenFIGI](https://www.openfigi.com/api/documentation) | Free public identifier search with request limits. Listing status and timing require independent exchange evidence. | Online BIST equity discovery on request. |
| [Borsa İstanbul DataStore](https://datastore.borsaistanbul.com/) and [licensed distributors](https://www.borsaistanbul.com/en/data/data-dissemination/data-vendors-directory) | Historical packages; distributors can offer real-time, delayed or end-of-day products under the exchange agreement. Prices and rights depend on the product. [Exchange fees](https://www.borsaistanbul.com/files/borsa-istanbul-fee-schedule.pdf) | Authorized reference and OHLCV file imports. |
| [MKK KAP](https://www.kap.org.tr/tr/api/about/content-file/8a019492945fbe080194b26d8bed4873) | Listed companies, ISIN reference data and disclosures over authenticated REST for subscribers. | Exchange or licensed listing export; no unauthenticated scraping. |
| [Twelve Data](https://twelvedata.com/exchanges?country=Turkey&level=) | XIST end-of-day requires Grow for individuals or Venture for businesses. The listed entry prices were [USD 29/month](https://twelvedata.com/pricing) and [USD 149/month](https://twelvedata.com/pricing-business) on monthly billing. [Usage terms](https://support.twelvedata.com/en/articles/18932660-how-you-can-use-the-data) | Daily equities over HTTPS with the user's subscription. Other markets, intervals and asset classes are outside the verified application path. |
| [Matriks](https://www.matriksdata.com/website/egitim/sikca-sorulan-sorular/veri-ve-icerik-saglayici-servisler-sss) | Licensed BIST feeds via REST, XML and streaming with exchange-dependent fees. | Candidate for direct integration after access and retention rights are verified. |

Live discovery added two FIGI-identified BIST equities to a clean Windows
workspace and retained them on restart. The vendor's documented THYAO trial
request returned HTTP 401 with the public demo key. A genuine BIST quote
workflow awaits an entitled credential or a licensed export. Transport tests
use synthetic responses and exercise the actual validation, capture and chart
path locally.

## Live euro reference rates

Open **Markets → Foreign exchange** to discover ECB currency pairs and load a
daily range. The catalogue accepts series with the ECB public-observation flag
and retains the most recent published date for each pair, including historical
series. Selecting a pair retrieves rates and periodically checks for new data
while the FX view is open. The desktop can reopen saved rates without a network
connection. The feed provides quote currency per euro on ECB publication days.
Ordinary publication is around 16:00 CET, excluding TARGET closing days. The
observations are information-only reference rates. [ECB daily rates](https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/index.en.html) · [ECB SDMX API](https://data.ecb.europa.eu/help/api/data) · [Reuse policy](https://www.ecb.europa.eu/stats/ecb_statistics/governance_and_quality_framework/html/usage_policy.en.html)

HARNS bounds ranges to five years per request, caches the catalogue for 12 hours
and full price ranges for four hours, and pauses briefly after throttling. For
the current date it rechecks after the daily publication window. The latest
range rolls forward while Markets is open. Explicit dates remain fixed. For
rolling ranges it requests the newest dates with seven calendar days of overlap
to pick up updates and recent corrections. It periodically recaptures the full
range to bound verification work. No missing day is filled. Each capture retains
the exact ECB CSV response and its request window. SQLite indexes instrument IDs,
capture references and saved runs through the existing workspace schema. The
artifact store deduplicates identical values and preserves previous vintages.

**Open in Research** compares the first and last published rates, calculates the
percentage change, and reports the observed minimum and maximum. These are
HARNS calculations from attributed ECB inputs. The report and exact inputs are
saved. Opening the report after restart verifies its capture chain and recomputes
the results. ECB series such as EUR/USD go back to January 1999. Actual depth and
last publication vary by currency. The ECB API requires no key or fee. Its public
documentation provides request filters without a numeric quota guarantee.
[ECB EXR catalogue](https://data.ecb.europa.eu/data/datasets/EXR) · [ECB copyright terms](https://www.ecb.europa.eu/services/using-our-site/disclaimer/html/index.en.html)

### Other feed options reviewed on 2027-01-01

| Market | Access, history and cadence | Requirement |
| --- | --- | --- |
| BIST equities | Twelve Data daily EOD history with Grow or Venture. Exchange licenses also cover paid real-time and delayed feeds. Depth varies by symbol and plan. | Existing licensed adapter needs an entitled key. [BIST data dissemination](https://www.borsaistanbul.com/en/data/data-dissemination) · [Twelve Data coverage](https://twelvedata.com/exchanges?country=Turkey&level=) |
| International equities | Alpha Vantage offers daily and intraday datasets and a free key with a published 25 calls per day. Full or adjusted history and exchange feeds vary by entitlement. | Commercial use requires agreement. [API documentation](https://www.alphavantage.co/documentation/) · [Allowances and plans](https://www.alphavantage.co/premium/) · [Terms](https://www.alphavantage.co/terms_of_service/) |
| Cryptocurrency | Kraken offers public unauthenticated spot candles, with about 720 completed candles per interval and rate limiting by IP. Coin Metrics Community has a noncommercial tier with 10 requests per six seconds and limited series history. | Verify retention and product-use rights before extending HARNS. [Kraken API](https://docs.kraken.com/exchange/guides/general/historical-data) · [Kraken terms](https://www.kraken.com/legal/global-terms) · [Coin Metrics API](https://github.com/coinmetrics/product-docs/blob/master/docs/access-our-data/api/README.md) |
| Gold | LBMA publishes the benchmark after a delay. Historical tables use its members' portal. | Verify access and IBA licensing for commercial use. [LBMA history and licensing](https://www.lbma.org.uk/articles/lbma-benchmark-prices-data-tables-are-moving) |
| Energy commodities | EIA offers official daily WTI history from 1986. API v2 requires a free key, bounds responses to 5,000 rows and applies dynamic throttling. Publication lags vary. | An EIA key and application compliance are required for an API integration. [WTI daily series](https://www.eia.gov/dnav/pet/hist/RWTCd.htm) · [EIA API terms](https://www.eia.gov/opendata/register.php) · [API limits](https://www.eia.gov/opendata/faqs.php) |

## Source anchors

[Source adapters](../../../src/harns/data/) · [storage](../../../src/harns/storage/)
· [reference and price contracts](../../../src/harns/domain/)
