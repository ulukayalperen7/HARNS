# Fixed-cohort data and calculation readiness

Executed against the declared 30-stock course selection over 2024-01-01–2026-09-10,
with chronological split 2026-01-01. Captures/normalized inputs, calculation reports
and generated proof indexes remain private local artifacts, outside Git.

| Check | Executed result |
|---|---|
| Declared stock sources with usable normalized rows | 30/30 |
| Complete scheduled daily series | 9/30 |
| Series retaining a scheduled gap | 21/30; each lacks 2024-04-09 |
| Scheduled sessions in the requested window | 673 |
| Technical catalogue measurements | 30/30 |
| Weekday measurements | 30/30 |
| Strategy A full-period complete price paths | 9/30 |
| Strategy A 2026 OOS complete price paths | 30/30 |
| Fixed-course sector peer groups | Six pairs; 12 stocks have a peer, 18 are singletons |

Missing-OHLC captures are archived and explicitly quarantined into derived inputs.
Missing dates remain gaps; original source captures and exclusion lineage remain.
Event studies omit affected/incomplete forward windows and reset indicator histories.
The trading engine withholds incomplete-period equity metrics; an independently valid
OOS period can remain inspectable. A missing period is not a zero-return strategy.

These are descriptive latest-vintage provider results, not certification of historical
identity, tradability, adjustments, original-time availability or complete course evidence.
All corresponding eligibility flags remain false. Singletons cannot acquire an invented
peer; the sample-question BIMAS/MGROS/MAVI comparison is an explicit research group,
not an automatic change to the instructor's sector taxonomy.

## Bounded missing-session requery

A read-only check of all 30 retained cohort records found that each of the 21 affected
captures contained 673 source rows, including a 2024-04-09 row with all four OHLC fields
missing. Each normalized derivative records that row's exclusion and retains 672 usable
rows. The other nine records retain all 673 scheduled rows. The reviewed BIST calendar
lists April 9 as a scheduled half-day. The provider gaps alone cannot establish an
exceptional closure or supply compatible replacement prices.

Six additional latest-vintage Yahoo/yfinance queries checked ASELS, THYAO and control
BIMAS with both 2024-04-08–2024-04-16 and 2024-04-09–2024-04-10 end-exclusive windows.
Adjustment, repair and rounding were disabled; actions and missing rows were retained.
ASELS and THYAO each returned one April9 row with incomplete OHLC in the wider query
and `YFPricesMissingError` in the single-session query. BIMAS returned complete April9
OHLC in both windows. Thus narrowing the request did not recover the two sampled gaps;
this check does not isolate Yahoo from SDK behavior or verify the other19 affected series.
Private records preserve query windows and either capture time, returned rows and metadata,
or the error category.
No source rows, calendar entries or published snapshots were replaced.

## Research use of the chronological test partition

The2026 partition has been repeatedly inspected during engineering and acceptance work.
Its OOS label denotes chronological position; it does not certify an untouched holdout or
independent predictive skill. Retain all inspected configurations and failures. A fresh
validation claim requires a frozen rule/selection protocol and genuinely uninspected
outcomes, subject to source eligibility. Replaying these same inputs verifies calculation
reproducibility, not fresh predictive validation.

## Frozen pilot conventions

The A pilot uses 20/50 SMA, independent flat 100000 TRY initial capital per partition,
commission 10 bps and slippage 5 bps per side, an 8% stop and next-scheduled-open execution.
The B pilot adds the fixed-course peer 20-session/5% lag filter. These are declared
experiments, not optimized rules or verified broker fees. Weekday cost sensitivity
uses 10 bps per side; it is not a trading simulation. Risk metrics use an explicit 252
session annualization convention and no inferred risk-free reference.

## Remaining source/research boundaries

The 21 missing historical observations need a separately sourced, economically compatible
price/adjustment basis before full-period trading paths can be complete. Do not interpolate
or splice incomparable prices. Comparable quarterly issuer definitions/periods, complete
disclosure coverage and original publication/vintage evidence remain unresolved.

The [official April 9 exchange bulletin](../../domains/market-data/bist-bulletins.md#confirmed-public-source-and-coverage)
contains complete session bars for 20 affected symbols as named and a KOZAL equity row for
the instrument whose symbol changed to TRALT in November 2025. The offline importer
retains the source ZIP, CSV and calendar date. Exchange session prices and provider
split-adjusted observations need documented basis reconciliation before any replacement.
Strict macro/news/speech admission also requires verified timing/approval evidence;
source consistency alone does not supply it. C/D strategy gates and E admission may
therefore remain blocked. Regime/dependence-aware inference is not established by
descriptive event proportions or nominal intervals.

[Reproduced strategy stability](../../domains/research/evaluation/strategy-stability.md) measures daily means with an explicit
Bartlett covariance lag and past-only same-stock benchmark conditions. This is a separate
bounded diagnostic, not verification of stationarity or general market-regime inference.

Harness integration and local LLM work are scheduled separately by the user. This
readiness record covers deterministic services and executed data checks, not those phases.

## Authoritative acquisition routes and unresolved gates

A November 20, 2026 source review confirms the exchange's
[2024 equity-market holiday schedule](https://www.borsaistanbul.com/files/duyuru-22379_ENG.pdf)
explicitly schedules April 9 as a half-day. The missing OHLC observations cannot be
reclassified as an exchange holiday from the Yahoo result.

The exchange [market-data page](https://www.borsaistanbul.com/en/market-data) routes
historical files to DataStore. Its
[historical-data sales page](https://www.borsaistanbul.com/veriler/gecmise-donuk-veri-satisi)
identifies DataStore for historical and selected reference data. The public
[DataStore landing page](https://datastore.borsaistanbul.com/) provided no readable product
rows in this review. No account entitlement, purchased file, exact OHLC product coverage,
price-adjustment definition or redistribution permission is established. This is an
authoritative acquisition route to evaluate, not a connected fallback provider.

| Required evidence | Retained local evidence | Remaining acquisition/validation |
|---|---|---|
| April 9 prices | 21 missing OHLC rows and explicit exclusions; nine complete controls | Lawfully obtained original market/vendor records with instrument, currency, unit, session and adjustment compatibility; retain a separate capture and reconciliation before any derivative publication. |
| Historical identity and adjustments | Latest-vintage Yahoo captures and action metadata | Authoritative instrument identity and corporate-action/adjustment basis over the complete requested window; a matching ticker or close alone is insufficient. |
| FX and policy | CBRT daily XML, CBRT/Fed effective-state tables | Original vintages and independently supported availability clocks; determination/effective times are not publication evidence. |
| Inflation | CBRT-published TURKSTAT percentage-change table | Month-specific release/vintage evidence and resolution of source-label conflicts; no inferred release calendar. |
| Commentary | Project-selected Fed statement and genuine press-conference captions | Written statement for descriptive context. Captions for source/timing inspection. Historical Strategy E trades require verified item vintage, timing and corroboration. |

Existing source feasibility, retained captures and source restrictions are documented in
[macro context](../../domains/market-data/macro-context.md#official-source-feasibility) and
[context ingestion](../../domains/market-data/context-ingestion.md#genuine-retained-source-proof).
The read-only `context-readiness` command makes per-source observed-selection gaps
inspectable while retaining every strict admission block. No calendar, price snapshot,
actual application database or retained research run is modified by this review.

## Project decision for the course delivery

The project owner delegated the source and scope decision on 2026-11-21.
Use the following two items for the course context demonstration. This is an
item-level project selection. Publisher identity alone does not grant approval
to other releases, channels, captions or third-party uploads.

| Item | Permitted use at acceptance |
|---|---|
| [18 September 2024 FOMC statement](https://www.federalreserve.gov/newsevents/pressreleases/monetary20240918a.htm) | Descriptive source context. The Board declares 14:00 EDT (18:00 UTC). The private extraction reproduces one source item. |
| [18 September 2024 FOMC press conference](https://www.federalreserve.gov/monetarypolicy/fomcpresconf20240918.htm) | Inspect the provenance and cue timing of the 1,149 retained captions. Caption release time and first vintage are unknown. Exclude caption text from historical decisions. |

T10 and T11 deliver the descriptive calculations and the strict blocked outcomes.
Certification of the original filing/price vintages, historical availability clocks
and independent leverage inputs is outside this delivery. Keep the 9 April 2024
half-day scheduled. Preserve all 21 missing OHLC observations and each affected
window's exclusion. The exchange bulletin is comparison evidence. Substituting its
nominal prices into the adjusted series is outside this delivery.

Strategy E delivers a context admission result for this source pair. A historical
P&L comparison using this statement/caption pair is unavailable because the captures lack
the required first-vintage and corroboration evidence. The EREGL ledger therefore has no E return. The separate TUPRS strategy
window uses its own dated evidence and assumptions. A blocked strict run counts as a
successful exclusion check only. The course plan requires no external reply to apply
these decisions. Reopening historical admission requires new source evidence.

Run the item-level acceptance check with the two retained manifests and source index
as described in [the context contract](../../domains/market-data/context-ingestion.md#course-source-selection).
