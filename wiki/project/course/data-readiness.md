# Fixed-cohort data and calculation readiness

## Strict acceptance status

The retained strict course reports withhold measurements on the restored final
selections. The following evidence is required to admit each study.

| Scenario | Strict disposition | Required evidence |
| --- | --- | --- |
| Sector catch-up | Withheld | Original-time target and peer daily prices, dated sector membership, compatible adjustment factors and complete recovery windows |
| Weekday patterns | Withheld | A complete eligible stock series aligned to full and half sessions, including the declared split and required prior closes |
| Technical reversals | Withheld | Eligible OHLCV and warm-up history, comparable price and volume basis, and completed forward-return sessions |
| Quarterly fundamentals | Withheld | Issuer-bound original KAP vintage and availability instant, comparable standalone-quarter EBITDA and revenue, same-period net debt and trailing EBITDA, plus a matching equity, sector and index session grid |
| FX / stock relationship | Withheld | Archived TCMB fixing with verified publication time and vintage, and a matched eligible stock close and previous-session pair |
| Strategy A–E | Withheld in strict mode | Certified price vintages, decision-time issuer/macro records, and approved corroboration for the contextual rule |

### Source and admission rules

The current price publisher deliberately sets `SnapshotManifest.point_in_time_eligible`
to false. `load_price_research` therefore blocks every current strict price-backed
study, even when the dates and symbols enrolled correctly. For a future strict
publication, retain independently verifiable as-traded issuer and peer identities,
effective sector membership, original-session bars and availability timestamps,
corporate-action and adjustment vintages, full/half-session close instants and any
exceptional closure records. Bind those records to the exact input snapshots in a
verified publication contract. Changing manifest metadata alone cannot satisfy the gate.

The disclosure loader also adds explicit strict blockers. It needs issuer-bound original
KAP file bytes, first publication and revision history, timestamped session closes,
dated peer and index identity, and issuer attachments with comparable standalone-quarter
EBITDA/revenue and period-matched net debt and trailing EBITDA. The FX study requires
original TCMB fixing vintages and known-at timestamps on the same completed stock
sessions. The effective-policy and CPI source rows need decision-time publication and
vintage proof for strategy admission. These records need code that verifies and binds
the proof at admission. The current reports withhold the affected measurements.

The supported KAP import preserves the report and its displayed filing metadata.
It has no independently verified first-publication clock or revision chain. The
current TCMB fixing import preserves the observed rates and capture provenance.
It cannot certify the historical fixing vintage or when it became available to
the study. A present-day retrieval cannot supply either missing timing proof.
Use appropriately labeled descriptive reports for these inputs and retain the
strict rejection. The controlled route can expose the exact quality-gate codes
from the retained lifecycle evidence.

- **Enrollment.** Enrollment checks price coverage on scheduled sessions.
  A cutoff on a nontrading day or before the assumed closing time may use the
  preceding completed session. Strict timestamped requests keep the current
  session excluded. New CLI and MCP disclosure studies require a ticker label
  matching the target in the reproduced KAP evidence. Stored replay uses the
  original report contract.
- **Replay inputs.** Restore the original SQLite workspace,
  immutable artifacts and report selections to rerun the four retained course
  outputs offline. The frozen TUPRS Strategy A–E needs its independently pinned
  market, filing, macro and speech archive as well.
- **External evidence.** The official April 9 bulletin is useful
  for coverage and identity checks. Its nominal session prices require a
  comparable corporate-action and adjustment basis before any series can
  replace provider gaps. Original price vintages and issuer publication and
  revision records are still needed. FX fixing and effective-policy records
  need independently demonstrated availability. Inflation needs release and
  vintage evidence for the selected observation.
- **Methodology.** A source-reported leverage ratio cannot stand in
  for a recomputed, comparable ratio. Quarter EBITDA is never annualized into
  trailing EBITDA. Selection of a timestamped transcript still supplies an
  observed claim. Generalized E requires a verified policy decision and an
  approved corroborating speech claim bound to that decision. The frozen
  TUPRS experiment uses a separate declared descriptive contract.

### Reproduce strict outcomes on a restored workspace

Supply the retained `strict/index.json` selection with one originating financial
run for each of the four roles. The command reproduces each report from its
pinned inputs, fails on a missing or altered report, and emits the cutoff,
receipt digest, measurement availability and reasons. It publishes no research
records. An all-withheld result verifies exclusion behavior.

```sh
uv run --locked python experiments/acceptance/reports.py PRIVATE_WORKSPACE PRIVATE_SELECTIONS --strict-status
```

### Descriptive cohort results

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

Sampled requeries for ASELS and THYAO did not recover the missing session. The
BIMAS control contains prices for that date. Neither the cause nor compatible
replacement prices can be inferred from those queries.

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

## Authoritative acquisition routes and unresolved gates

The exchange [equity holiday schedule](https://www.borsaistanbul.com/files/duyuru-22379_ENG.pdf)
lists April 9 as a half-day. The [exchange data service](https://datastore.borsaistanbul.com/)
is a potential source for historical and reference records. A replacement still requires
compatible units, adjustment basis, dated instrument identity and authorized access.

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

The course context demonstration uses the following two items. This is an
item-level project selection. Publisher identity alone does not grant approval
to other releases, channels, captions or third-party uploads.

| Item | Permitted use at acceptance |
|---|---|
| [18 September 2024 FOMC statement](https://www.federalreserve.gov/newsevents/pressreleases/monetary20240918a.htm) | Descriptive source context. The Board declares 14:00 EDT (18:00 UTC). The private extraction reproduces one source item. |
| [18 September 2024 FOMC press conference](https://www.federalreserve.gov/monetarypolicy/fomcpresconf20240918.htm) | Inspect the provenance and cue timing of the 1,149 retained captions. Caption release time and first vintage are unknown. Exclude caption text from historical decisions. |

The delivery includes descriptive calculations and strict blocked outcomes.
Certification of the original filing/price vintages, historical availability clocks
and independent leverage inputs is outside this delivery. Keep the 9 April 2024
half-day scheduled. Preserve all 21 missing OHLC observations and each affected
window's exclusion. The exchange bulletin is comparison evidence. Substituting its
nominal prices into the adjusted series is outside this delivery.

Strategy E delivers a context admission result for this source pair. A historical
P&L comparison using this statement/caption pair is unavailable because the captures lack
the required first-vintage and corroboration evidence. The EREGL ledger therefore has no E return. The separate TUPRS strategy
window uses its own dated evidence and assumptions. A blocked strict run counts as a
successful exclusion check only. Reopening historical admission requires new source evidence.

Run the item-level acceptance check with the two retained manifests and source index
as described in [the context contract](../../domains/market-data/context-ingestion.md#course-source-selection).


## Acquisition sequence for a broader universe

1. Publish the existing 30-stock course cohort separately. Build a second
   versioned, dated listing universe from authorized BIST identity and sector
   records. Keep stable instrument IDs, dated symbols, active periods, corporate
   actions, and peer/index definitions. Start with a few overlapping controls
   before extending to 100?200 eligible listings. Extend the independently sourced
   session calendar before requesting earlier or later years.
2. Reuse retained Yahoo/yfinance daily OHLCV for descriptive work within
   its permitted use. Record per-symbol requests, failures, currency, action
   fields and adjustment basis. For strict historical work, obtain an authorized
   exchange archive or data license that supplies original-time bars, availability,
   trading sessions and corporate-action vintages. Reconcile the April 9 half-day
   against exchange prices and adjustment factors. Leave unreconciled prices
   missing. Rate limits, reuse rights and any costs require source-specific
   confirmation before a batch is run.
3. Capture issuer-bound original KAP filings and amendments with first-publication
   and revision metadata. Use separately sourced comparable standalone-quarter
   and trailing metrics. Preserve TCMB FX and policy, T??K CPI releases and any
   approved commentary with observation, publication, capture and revision clocks.
   Leave unknown clocks unset and preserve descriptive eligibility only.
4. Stage batches privately by provider and vintage. Record date coverage,
   scheduled gaps, returns basis, issuer/date deduplication, and separate strict
   and descriptive admission outcomes before any corpus export. Preserve fixture
   IDs and counterfactual provenance separately from genuine financial evidence.

Examples for an approved small batch from the private workspace:

```sh
harns --database PRIVATE_WORKSPACE/harns.sqlite storage-init
harns --database PRIVATE_WORKSPACE/harns.sqlite capture TUPRS --start 2024-01-01 --end 2026-09-11
harns import-bist-bulletin --input APPROVED_BULLETIN.zip --date 2024-04-09 --artifacts PRIVATE_ARTIFACTS
harns import-kap --input ORIGINAL_FILING.html --disclosure-id DISCLOSURE_ID --artifacts PRIVATE_ARTIFACTS
harns import-cbrt-fx --input ORIGINAL_FIXING.xml --date FIXING_DATE --artifacts PRIVATE_ARTIFACTS
harns import-policy --source cbrt --input OFFICIAL_POLICY_CAPTURE --artifacts PRIVATE_ARTIFACTS
harns import-cbrt-cpi --input OFFICIAL_CPI_CAPTURE --artifacts PRIVATE_ARTIFACTS
```


For a bounded, descriptive Yahoo batch, use the frozen course membership or an
independent reviewed list. A broader manifest has 100 to 200 unique rows with
symbol (provider alias including .IS), identity_ref and permission_ref. The
references point to privately reviewed records. The dry run prints the exact
command vector. Execute at most five captures at a time and inspect failures
before advancing the offset.

```powershell
harns --database PRIVATE_WORKSPACE/harns.sqlite storage-init
python experiments/acceptance/price_capture_batch.py --cohort course --workspace PRIVATE_WORKSPACE --start 2024-01-01 --end 2026-09-11 --offset 0 --limit 3
python experiments/acceptance/price_capture_batch.py --cohort broader --broader-file REVIEWED_UNIVERSE.json --workspace PRIVATE_WORKSPACE --start 2024-01-01 --end 2026-09-11 --offset 0 --limit 3
```

Only add --execute when access and reuse are authorized. --include-xu100
adds the index as a separate row at the end. Yahoo captures are descriptive.
A multi-year window outside the independently sourced 2024-2026 calendar
requires a verified calendar extension. Review stable identities before joining
snapshots from different capture calls. Use the official KAP, bulletin, FX,
policy and CPI import commands above with publisher releases and permission
records. Captured revisions and unavailable release timestamps remain explicit.

### Bounded official macro acquisition

The optional [`acquire_official_macro.py`](../../../experiments/acceptance/acquire_official_macro.py)
runner uses the existing local artifact store and CBRT FX, policy and CPI importers.
Use an existing private root outside Git and run one writer at a time. The
operational SQLite journal is separate from the HARNS research database. It
records each attempt's response body bytes, status and time. A successful
capture records its SHA-256, selected HTTP headers and import manifest. The
runner skips completed URLs, retains invalid successful HTTP responses for
inspection, and stops on rate limits or transient failures. A later manual
resume honors backoff and `Retry-After`, with at most three attempts per URL.
The byte count measures response bodies read by the process and excludes
headers, TLS overhead and requests made outside the runner.

```powershell
python experiments/acceptance/acquire_official_macro.py PRIVATE_ROOT cbrt-fx --start 2024-01-01 --end 2026-09-10 --limit 100
python experiments/acceptance/acquire_official_macro.py PRIVATE_ROOT cbrt-policy --start 2024-01-01 --end 2026-09-10 --limit 1
python experiments/acceptance/acquire_official_macro.py PRIVATE_ROOT cbrt-cpi --start 2024-01-01 --end 2026-09-10 --limit 1
python experiments/acceptance/acquire_official_macro.py PRIVATE_ROOT cbrt-calendar --start 2024-01-01 --end 2026-09-10 --limit 3
python experiments/acceptance/acquire_official_macro.py PRIVATE_ROOT cbrt-statement --start 2024-01-01 --end 2026-09-10 --limit 40
python experiments/acceptance/acquire_official_macro.py PRIVATE_ROOT fed-policy --start 2024-01-01 --end 2026-09-10 --limit 1
python experiments/acceptance/acquire_official_macro.py PRIVATE_ROOT fed-calendar --start 2024-01-01 --end 2026-09-10 --limit 1
python experiments/acceptance/acquire_official_macro.py PRIVATE_ROOT fed-statement --start 2024-01-01 --end 2026-09-10 --limit 30
python experiments/acceptance/acquire_official_macro.py PRIVATE_ROOT nyfed-effr --start 2016-03-01 --end 2026-09-10 --limit 1
python experiments/acceptance/acquire_official_macro.py PRIVATE_ROOT ecb-fx --start 2016-01-01 --end 2026-09-10 --limit 1
```

FX dates select archived daily bulletins. The CPI and policy requests capture
whole published tables, so filter their observation or effective dates at
analysis time. The ECB request retains its whole historical reference archive.
Keep its EUR-base quotes separate from CBRT fixings and label any derived cross
rate as a calculation. Publisher calendars supply statement links. The CBRT capture
keeps the decision-date column separate from the meeting-summary dates. Statement captures
and EFFR remain research staging inputs pending evidence admission. EFFR is an
observed market rate. The Board table contains policy targets and has a parser
scope of 2023–2026. A present-day `Last-Modified` header, a dated announcement,
and the declared FX determination time do not certify the original vintage or
its availability at an earlier decision. Keep strict source admission intact.

Retain publisher attribution and review permitted downstream uses before exporting
training material. See the [CBRT terms](https://www.tcmb.gov.tr/wps/wcm/connect/EN/TCMB%2BEN/Bottom%2BMenu/Other),
[Board terms](https://www.federalreserve.gov/disclaimer.htm) and the
[New York Fed terms and EFFR presentation notice](https://www.newyorkfed.org/privacy/termsofuse.html).
The [ECB terms](https://www.ecb.europa.eu/services/using-our-site/disclaimer/html/index.en.html)
also require source credit and labeling of transformations.
