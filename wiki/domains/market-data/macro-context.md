# Macro source inputs

## Implemented FX import

`data.cbrt.parse_cbrt_fx(payload, expected_date)` parses bounded CBRT-shaped daily XML.
Both source date labels must match the requested date. USD/EUR CurrencyCode/Kod must
agree and occur exactly once; Unit and ForexBuying/ForexSelling are retained explicitly.
Quotes mean TRY per source Unit, not banknote/cross rates or executable market prices.
Duplicate/malformed fields, unsafe XML declarations/encodings, nonfinite/nonpositive
rates and missing currencies fail. No date is silently forward-filled.

`application.macro.import_cbrt_fx(payload, expected_date, retrieved_at, artifacts)` retains
exact source bytes and a separate source-linked report. Retrieval is aware and normalized
to UTC; the observation cannot postdate retrieval in the source timezone. Published_at
and known_at stay null, source authenticity/vintages remain unverified and eligibility
is false. Matching inputs and retrieval instant reproduce identical refs.

```shell
uv run --locked harns import-cbrt-fx --input /private/references/fx.xml \
  --date 2026-09-10 --retrieved-at 2026-11-19T12:00:00+03:00 \
  --artifacts /private/references/macro-artifacts
```

Retrieval defaults to the current UTC instant. The command reads at most 2 MiB plus an
over-limit sentinel, requires no database/network/model, and returns manifest plus report.
Exit 2 emits a sanitized error/category without paths/source contents. A computed official
URL identifies intended origin, not authentication of a supplied local file.

## Official source feasibility

- Dated CBRT XML: `https://www.tcmb.gov.tr/kurlar/YYYYMM/DDMMYYYY.xml`; actual retained
  [2024-01-02](https://www.tcmb.gov.tr/kurlar/202401/02012024.xml) and
  [2026-09-10](https://www.tcmb.gov.tr/kurlar/202609/10092026.xml) samples parse successfully.
- [CBRT FX methodology](https://www.tcmb.gov.tr/wps/wcm/connect/EN/TCMB%2BEN/Main%2BMenu/Core%2BFunctions/Exchange%2BRate%2BPolicy/Foreign%2BExchange%2Band%2BBanknotes%2BMarkets/Indicative%2BExchange%2BRates)
  and [FAQ](https://www.tcmb.gov.tr/wps/wcm/connect/TR/TCMB%20TR/Main%20Menu/Banka%20Hakkinda/Sikca%20Sorulan%20Sorular/Doviz%20Kuru%20Politikasi%20ve%20Rezerv%20Yonetimi/)
  do not establish identical determination and website-publication instants. Do not stamp
  historical known_at from a clock assumption. Holidays/half working days have no fixing;
  an HTTP failure alone does not certify a scheduled absence.
- [CBRT one-week repo table](https://www.tcmb.gov.tr/wps/wcm/connect/tr/tcmb%2Btr/main%2Bmenu/temel%2Bfaaliyetler/para%2Bpolitikasi/merkez%2Bbankasi%2Bfaiz%2Boranlari/1%2Bhafta%2Brepo)
  reports effective dates, not all announcement timestamps or unchanged decisions.
- [Fed releases](https://www.federalreserve.gov/newsevents/pressreleases/monetary20240918a.htm)
  and [implementation notes](https://www.federalreserve.gov/newsevents/pressreleases/monetary20240918a1.htm)
  distinguish announcement and effective dates. Preserve target lower/upper bounds.
- [TUIK bulletin portal](https://veriportali.tuik.gov.tr/) can serve a JavaScript shell;
  receiving HTTP 200 is not proof of actual statistical content. Index bases differ within
  the experiment period; do not concatenate raw CPI levels across bases.
- [EVDS3 guide](https://evds3.tcmb.gov.tr/igmevdsms-dis/documents/showDocument?docId=13)
  requires an account/key and current catalog verification. No credential or paid access
  is assumed. Its terms are not automatically the terms of the separate daily XML site.

Controlled tool exposure and complete historical source evidence remain in the implementation queue. Real source values/files
stay private; source access/provenance is not equivalent to verified historical vintage.

The TCMB decision indexes for [2024](https://www.tcmb.gov.tr/wps/wcm/connect/TR/TCMB%2BTR/Main%2BMenu/Temel%2BFaaliyetler/Para%2BPolitikasi/PPK/2024),
[2025](https://www.tcmb.gov.tr/wps/wcm/connect/TR/TCMB%2BTR/Main%2BMenu/Temel%2BFaaliyetler/Para%2BPolitikasi/PPK/2025)
and [2026](https://www.tcmb.gov.tr/wps/wcm/connect/TR/TCMB%2BTR/Main%2BMenu/Temel%2BFaaliyetler/Para%2BPolitikasi/PPK/2026)
separate rate decisions from their later meeting summaries. Retain the individual
decision and its documented release time when a cutoff requires intraday visibility.
For the September 2026 study cutoff, the [August CPI bulletin](https://veriportali.tuik.gov.tr/Bulten/Index?dil=1&p=Tuketici-Fiyat-Endeksi-Agustos-2026-58290)
shows September 3, 2026 at 10:00 as its publication time. Use the dated bulletin and
its unit/base metadata for that observation. The [FOMC calendar](https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm)
links the original announcements. The [September 18, 2024 release](https://www.federalreserve.gov/newsevents/pressreleases/monetary20240918a.htm)
identifies 2:00 p.m. EDT as its release time. These references establish specific source
routes and clocks. Retained bytes, amendment status and approval remain separate checks.

## Retained as-of FX context

`load_cbrt_fx(manifest_bytes, artifacts)` reproduces retained source reports through the
shared read-only verification adapter. Modified flags/values/metadata and missing source
objects fail; verification writes no artifacts.

`build_macro_context(index_bytes, MacroContextConfig(start, as_of, assumed_fixing_time),
artifacts, descriptive=False)` selects one explicit source vintage per date. The version-1
index has exactly schema_version, manifests and unavailable; manifests are saved FX
imports, unavailable records have ISO date/reason. Duplicate or contradictory dates fail.
The input index bytes are pinned as a separate immutable artifact for later reproduction.
`load_macro_context(ref, artifacts)` verifies the entire source chain and exact report
reproduction without writes. It cannot upgrade source/time eligibility.

```shell
uv run --locked harns macro-context --index /private/references/fx-index.json \
  --start 2024-01-01 --as-of 2026-09-10T23:59:59+03:00 \
  --descriptive --assumed-fixing-time 16:30 --artifacts /private/references/macro-artifacts
```

Strict mode emits references/exclusions only and returns ANALYSIS_UNSAFE/exit1. Explicit
descriptive mode requires the assumed naive fixing clock in Europe/Istanbul. Ambiguous/
nonexistent wall times fail; dates before start or assumed availability after cutoff
exclude values. Units normalize as TRY per one foreign currency under fixed arithmetic.
The stored report retains observations, source refs, exclusions, unavailable requests and
first/last observed-level summaries. Single observations have no computed change. Gaps
are not filled or called holidays. Arithmetic range failures retain explicit reasons.

CLI input is bounded to8 MiB; stdout contains the publication ref/counts and summary, not
the entire observation series. Operational failures return sanitized exit2. No database,
network or model is used. A private actual-history proof admits667 in-window bulletins
under explicit time assumptions, retains one pre-window source exclusion and37 unavailable
requests. Strict mode admits no values. Changes are descriptive endpoint comparisons,
not causal relationships or executable FX returns; runtime tool
composition are separate queued work.

## Policy history and effective-state context

`data.policy` parses the source-specific CBRT one-week repo table and Fed target-range
tables. CBRT levels are annual percentages; Fed lower/upper levels remain a range and
source increase/decrease cells remain basis points. Fed table selection is bounded to
2023–2026 and reports ignored year headings. Effective dates do not identify announcement
times, unchanged decisions or surprises. Scheduled future effective dates can legitimately
appear in a source captured before their effective date.

`application.policy.import_policy` retains exact bytes and a deterministic report with
unknown publication/known_at, unverified revisions and false eligibility. Capture/report
refs and exact readback are checked. `load_policy` replays retained imports read-only;
forged values, URLs, flags or counts fail.

```shell
uv run --locked harns import-policy --input /private/references/policy.html \
  --source cbrt --retrieved-at 2026-11-19T12:00:00+03:00 \
  --artifacts /private/references/macro-artifacts
uv run --locked harns policy-context --index /private/references/policy-index.json \
  --start 2024-01-01 --as-of 2026-09-10T23:59:59+03:00 \
  --descriptive --assumed-effective-time 09:00 --artifacts /private/references/macro-artifacts
```

The version-1 index contains exactly schema_version and manifests (saved policy import
manifests). Choose one explicit source vintage per series; duplicates fail. The assumed
clock uses Europe/Istanbul for CBRT and America/New_York for Fed. DST ambiguity/nonexistent
wall times fail. This is an effective-state assumption, never verified announcement or
historical availability evidence. Strict mode exposes no levels and returns exit1.

The retained report pins index/source artifacts, latest pre-window seed, in-window
effective changes and active state. Future effective assumptions and superseded seeds
have explicit exclusions. Missing seed is reported rather than invented. Persistence
of an effective policy state is distinct from filling missing market observations.
`load_policy_context` reproduces the exact report read-only. CLI stdout contains active
levels and counts rather than complete histories; input is bounded and failures sanitized.

## CPI percentage-change import

The [CBRT Consumer Prices table](https://www.tcmb.gov.tr/wps/wcm/connect/EN/TCMB%2BEN/Main%2BMenu/Statistics/Inflation%2BData/Consumer%2BPrices)
explicitly identifies TURKSTAT as statistical origin. This adapter records CBRT as
publisher, not a direct TURKSTAT download. `data.inflation.parse_cbrt_cpi` preserves monthly
and annual percentage changes, ascending observation months and exact heading/table
summary labels. First-day dates identify observation months only, never release instants.

```shell
uv run --locked harns import-cbrt-cpi --input /private/references/cpi.html \
  --retrieved-at 2026-11-19T12:00:00+03:00 --artifacts /private/references/macro-artifacts
```

The actual retained page has conflicting base-year labels. Both labels and a mismatch
warning remain in the report; the parser neither chooses a base nor constructs index
levels. All source rows can be archived, including months outside an eventual research
window. Import does not admit these rows to historical analysis: release/vintage evidence
is still required for strict use. Actual publication/known_at stays
null and eligibility false. Exact capture/report integrity and Decimal serialization are
checked; raw values/source files remain private.

## Temporal CPI context

`load_cbrt_cpi` reproduces a pinned import against retained source bytes without writing
source objects. `application.inflation_context` selects observations through a bounded
strict JSON index containing schema_version="1", manifest and availability. Each optional
availability entry contains observation_month and assumed_available_at. Bindings must be
unique source months; absent/null availability remains unknown. No monthly release schedule
is inferred from month labels or download time.

`InflationContextConfig` requires start_month (first day), an aware as_of and positive
max_age_days. Explicit descriptive assumptions must follow the completed observation month
in Istanbul and precede or equal the cutoff. The latest admitted month is active only when
its age, measured from month end, meets the limit. Stale evidence is retained but active
values are unavailable; there is no fallback to older observations. Strict mode exposes
no numeric CPI changes and both modes preserve false historical eligibility.

```shell
uv run --locked harns inflation-context --index /private/references/cpi-index.json \
  --start-month 2024-01-01 --as-of 2026-09-10T18:10:00+03:00 \
  --max-age-days 45 --descriptive --artifacts /private/references/macro-artifacts
```

The age limit is an explicit research setting, not an official release convention. CLI
returns active values, counts and refs only; complete observations/exclusions stay retained.
`load_inflation_context` reproduces the source and selection read-only. Actual retained CPI
without availability bindings stays ANALYSIS_UNSAFE. This does not certify source revision
history, reconcile conflicting base labels or complete D strategy/tool composition.

## Combined current macro evidence

`application.macro_bundle` reproduces FX, policy and CPI context reports read-only and
requires identical start/cutoff/mode. Five required components are USD/TRY, EUR/TRY, CBRT
one-week repo, Fed target range and CPI. FX summaries use TRY per one foreign unit and
an explicit observation-age limit. Policy effective states persist until replaced under
their source assumptions; they are not treated as daily observations. CPI keeps its own
month-completion, availability and age gates.

A missing/stale component makes the combined report ANALYSIS_UNSAFE while retaining
available components and exclusion reasons. All five available gives INVESTIGATE only;
historical eligibility stays false. This is current-context composition, not complete
historical coverage, a stock-effect claim or a Strategy D trading rule. Underlying source
warnings remain inspectable through the bundle and its pinned references.

```shell
uv run --locked harns macro-bundle --fx-ref /private/references/fx.ref.json \
  --policy-ref /private/references/policy.ref.json \
  --inflation-ref /private/references/inflation.ref.json \
  --max-fx-age-days 3 --artifacts /private/references/macro-artifacts
```

Reference files contain only key/digest/size; CLI reads them with a4KiB bound. The3-day
limit is an explicit research setting. Output contains five bounded components and refs,
not full histories. `load_macro_bundle` reproduces all sources and composition without
source writes. Actual unbound CPI leaves a four-of-five descriptive bundle unsafe.

Stored [Strategy D](../research/backtesting/engine.md#stored-macro-strategy-d-pilot) binds these reports
to individual C entry dates and inherited assumed session closes. A same-final-cutoff
bundle is insufficient for earlier decisions. Explicit spread/policy/inflation ceilings
are experimental filters; source availability and causal interpretation remain unverified.

[CBRT direct-site terms](https://www.tcmb.gov.tr/wps/wcm/connect/TR/TCMB%2BTR/Bottom%2BMenu/Diger/Kullanim%2BSartlari)
require attribution and written permission for commercial use. These are separate from
EVDS access terms. [Fed reuse terms](https://www.federalreserve.gov/disclaimer.htm) retain
exceptions for marked third-party material. Capturing a source does not certify reuse
rights for every deployment or model-training dataset.

## Stored FX/stock association

`analytics.fx_relationship.analyze_fx_relationship` pairs simple fractional stock and FX
returns across adjacent scheduled sessions. It requires both levels for both endpoints;
missing fixings/prices exclude affected pairs without filling or bridging. Pearson
correlation requires the configured minimum pair count and nonzero variance. Otherwise
the result preserves an explicit reason and no correlation. Positive/negative/zero
quadrants are separate; the calculation does not certify independent observations.

`application.fx_stock_research.run_fx_stock_relationship` verifies the retained macro
report, exact query cutoff, window coverage and matching mode. It loads one pinned TRY
per-share stock snapshot, normalizes no additional FX units and uses the report's selected
buying-per-unit currency. Full/half-day assumed clocks determine completed sessions before
price validation; unknown future-close values cannot influence intraday measurements.
Calendar source-zone DST ambiguity/nonexistent wall times fail.

```shell
uv run --locked harns fx-stock-relationship --snapshot SNAPSHOT_UUID \
  --macro-report /private/references/macro-report-ref.json \
  --start 2024-01-01 --as-of 2026-09-10T23:59:59+03:00 --currency USD \
  --minimum-pairs 20 --descriptive --assumed-full-close-time 18:10 \
  --assumed-half-close-time 12:40 --artifacts /private/references/research-artifacts
```

The reference file contains exactly key, digest and size for an existing macro report;
the CLI reads at most4 KiB plus a sentinel. All source objects must be present in the same
artifact store. Use the SQLite workspace that contains the inputs. Clock values above are
explicit assumptions, not certified exchange publication times. No network/model call
occurs during this command. CLI stdout contains run/report refs, pair/exclusion counts,
means, correlation/reason and quadrants; full paired observations remain in the artifact.

Strict mode requires a strict macro report and no close clocks. Current unverified sources
block measurements and return ANALYSIS_UNSAFE/exit1. Explicit descriptive mode retains
all source/corporate-action/vintage limitations and returns INVESTIGATE, never buy/target
advice. CBRT fixing and stock close are nonsynchronous; descriptive association does not
establish causation, predictive stability or executable FX/trading returns. Policy/CPI
and finance-commentary corroboration remain separate runtime composition work.

A private actual EREGL/CBRT proof produces660 pairs and13 exclusions, with identical stored
retry/replay results. These counts document execution, not a validated investment signal.

### Controlled FX-stock studies

New study → FX and stock, CLI `analyze-fx-stock`, and MCP `start_fx_stock` share a
durable request. The study pins an accepted retained TRY equity snapshot and a
verified FX context report. The FX context mode and cutoff must match the request,
and its history must begin by the requested start date. Strict requests use null
close clocks. Descriptive requests supply both full and half-day close clocks.

| Field | Contract |
|---|---|
| `snapshot_id` | UUID of the retained TRY equity snapshot. |
| `macro_context` | Retained CBRT FX report reference with `key`, `digest` and `size`. |
| `macro_bundle` | Null, or a verified same-mode, same-cutoff bundle that refers to the selected FX context. |
| `context_selection` | Null, or a verified same-cutoff observed selection. Strict mode accepts a strict exclusion audit with no excerpt text. |
| `parameters` | `start`, offset-bearing `as_of`, `currency` (`USD` or `EUR`), integer `minimum_pairs`, and nullable `assumed_full_close_time` and `assumed_half_close_time`. |
| `descriptive` | Explicit boolean selecting the source eligibility mode. |

```sh
uv run --locked harns analyze-fx-stock --request selection.json \
  --attempt-id SUBMISSION_UUID --output fx-stock.html
uv run --locked harns inspect-fx-stock --run-id LIFECYCLE_UUID
```

The desktop catalog can select retained artifacts already associated with the workspace.
Add a saved report or source reference to register it for later selection. News plaintext
and UTF-8 WebVTT can be imported locally with a public source URL and declared provenance.
Observed selection uses explicit availability instants, terms and item/text limits. It
preserves source approval, original references, independent excerpts and temporal exclusions.
Macroeconomic context and excerpts are shown separately from deterministic return arithmetic.

The controlled actual EREGL replay preserves the raw report bytes with 660 complete pairs
and 13 exclusions. A same-cutoff macro bundle contains four descriptive components. CPI
remains unavailable without bound release evidence. A same-cutoff Fed selection shows one
written statement as an unverified source claim. The speech transcript's 1,149 cues remain
excluded because their availability is unknown. The strict replay withholds financial
measurements and source claim text. The result leaves investment advice and price targets
outside the calculation.
