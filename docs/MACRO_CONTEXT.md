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

Historical context selection, FX/stock-return relationships, policy/CPI/Fed imports and
runtime tool composition remain in the implementation queue. Real source values/files
stay private; source access/provenance is not equivalent to verified historical vintage.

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
not causal relationships or executable FX returns; policy/CPI/Fed and stock relationships
are separate queued work.
