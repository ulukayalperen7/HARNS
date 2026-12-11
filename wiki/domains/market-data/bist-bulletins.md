# Offline BIST equity bulletin evidence

The explicit local-file `import-bist-bulletin` command retains an official-format
ZIP, its CSV member and a source-linked report in the specified private artifact
store. It does not open a workspace database or publish/modify price snapshots.

```shell
uv run --locked harns import-bist-bulletin \
  --input /private/references/thb202404091.zip --date 2024-04-09 \
  --retrieved-at 2026-11-20T12:00:00Z \
  --artifacts /private/references/bist-artifacts
```

The timestamp is an explicit capture declaration; use the actual retrieval instant.
Omit it to record the current import time. The default selection is the declared
frozen research cohort. Repeat `--symbol ASELS --symbol THYAO` for an explicit subset.
No network request, ticker alias substitution or corporate-action adjustment occurs.

The parser accepts one matching `thbYYYYMMDD1.csv` ZIP member, bounded to 4 MiB
compressed and 16 MiB expanded, 50,000 rows and 128 columns. It validates dates,
unique instrument rows, required distinct header fields, selected `.E`/`EQT`
equities, positive consistent OHLC and positive integral traded quantities.
Missing requested symbols are reported explicitly; selected nontraded or malformed
rows fail the import. Derivative instruments and AOF rows cannot replace equities.
An otherwise unused trading-method field can contain exactly two zero-padding bytes, as in the official October 3 and 4, 2024 files. NUL bytes elsewhere fail validation. The retained CSV stays byte-exact. Raw source field names drive parsing. The standard second English header is recognized
by its field labels, and the row count covers instruments only.

Prices represent exchange-reported session trades in TRY, without cumulative split
or dividend adjustment factors. `TOPLAM ISLEM ADEDI` is retained as traded quantity;
`TOPLAM ISLEM HACMI` is traded value, not share volume. The source corporate-action
code is retained as a declaration, not interpreted as an adjustment multiplier.
The report marks cross-provider adjustment compatibility unknown, identity unverified,
`known_at=null`, `point_in_time_eligible=false` and `replacement_eligible=false`.
A local file matching an exchange format does not authenticate its origin.

## Confirmed public source and coverage

The exchange [equity-data page](https://www.borsaistanbul.com/veriler/pay-piyasasi-verileri)
links [its file-path inventory](https://www.borsaistanbul.com/files/DataFilePaths.zip),
which identifies `/data/thb/YYYY/AA/` and `thbYYYYAAGGS.zip` for bulletin files.
The official [April 9, 2024 ZIP](https://www.borsaistanbul.com/data/thb/2024/04/thb202404091.zip)
returned HTTP 200 without an account during the November 20, 2026 read-only review.
It contains `thb202404091.csv`: two header rows, 5,938 instrument rows and 29 exact cohort symbols
with complete OHLC and traded quantity. `TRALT.E` is absent; `KOZAL.E` is present.
Any mapping between them requires separate official identity evidence.

The exchange [November 2025 identifier notice](https://www.borsaistanbul.com/files/duyuru-41008-TR.pdf)
and its [KAP disclosure](https://www.kap.org.tr/tr/Bildirim/1516560) identify the
KOZAL-to-TRALT code change effective November 24, 2025. This provides a dated
identity candidate for an explicit `--symbol KOZAL` capture of April 9, 2024.
The importer never substitutes that symbol for a requested TRALT row, and the
notice supplies no cumulative adjustment factors or original file availability clock.

Against the retained 21 missing-session symbols, 20 have exact `.E` rows in this
bulletin: ASELS, THYAO, MGROS, KRDMD, TUPRS, AKBNK, KCHOL, TCELL, ENKAI,
MPARK, EKGYO, GUBRF, ENJSA, TTKOM, AKSEN, ISMEN, ARCLK, ECILC, PETKM and
TOASO. The remaining TRALT requirement has the dated KOZAL identity candidate.
This establishes source-row discovery for the gap inventory, not compatible
replacement bars or a completed historical path.

The ZIP SHA-256 is
`210bf58f76727cc7945374f12c9853f716b64f1354a5b99e892303d74e75692c`;
the CSV SHA-256 is
`7f62f7618918b01997c1dfb19ec9f43c02c1ea64dbee061c44de2cfd3410bc98`.
The source review used the exact bytes in memory. Local CLI validation ran against a
temporary artifact store and imported the 29 exact cohort matches and the explicitly
selected KOZAL row.

Observed sample session prices (O/H/L/C) are ASELS.E 59.1/59.1/58.45/58.5,
THYAO.E 309.5/311/308.5/309.25 and BIMAS.E 404.5/405/394/398.5.
These are actual source records, not inferred replacement bars. Their numerical
scale can differ from provider histories that incorporate later splits.
A gap can only be reconciled after documented instrument, currency, quantity and
adjustment compatibility; the command deliberately leaves that gate closed.

The exchange [equity file-format specification](https://www.borsaistanbul.com/files/pay-piyasasi-veri-bildirim-ve-kabul-formatlari.pdf)
defines daily open/high/low/close as session transaction prices and distinguishes
traded quantity, traded value and transaction counts. Its April 29, 2024 edition
includes columns absent from this April 9 file, so name-based validation is required.
The [DataStore specification](https://datastore.borsaistanbul.com/assets/files/DataStore_Veri_Bildirim_ve_Kabul_Formatlar%C4%B1.pdf)
is a separate archive schema. The [historical-data sales route](https://www.borsaistanbul.com/veriler/gecmise-donuk-veri-satisi)
remains useful for additional history/reference products; no account entitlement,
redistribution permission or complete corporate-action adjustment feed is established.

Original publication time, original file vintage and provider-compatible adjustment
factors remain unresolved.

## Compare a session with a local price snapshot

```shell
uv run --locked harns --database /private/workspace/harns.sqlite audit-bist-basis \
  --input /private/references/thb202404091.zip --date 2024-04-09 \
  --symbol BIMAS --snapshot SNAPSHOT_UUID
```

Use the exact bulletin ticker without `.E` and a specific daily BIST equity snapshot
UUID. The command reads the ZIP and the existing SQLite workspace and verifies the
referenced price and capture artifacts. Use `--artifacts` if those artifacts are stored
outside the database's sibling `artifacts` directory. The JSON includes ZIP and CSV
checksums, the expected exchange URL, the snapshot and instrument UUIDs, the snapshot
fingerprint and its artifact references.

Each source reports its session status, OHLC, price currency and basis, and volume
unit and basis. The snapshot distinguishes a missing session within the requested
window, a rejected capture, and a session outside the window. An explicit
missing-OHLC exclusion is shown when archived in the snapshot manifest. Decimal
differences are snapshot minus bulletin using like units. A difference is null when
a required observation is absent or the units differ. Reported zero volume is
preserved. Both price and quantity compatibility remain unknown.

To inspect the TRALT snapshot for April 9, pass `--symbol KOZAL` with the TRALT
snapshot UUID. The command cites notice 41008, dated 2025-11-12, and requires a
bulletin session before the 2025-11-24 effective date and a snapshot captured on or
after that date in Istanbul. Passing `--symbol TRALT` for this bulletin reports
the absent TRALT row. The exchange notice supports the code change. Independent
historical provider identity, original bulletin availability and vintage, and
provider-compatible cumulative price and volume adjustment conventions remain open.

### April 9, 2024 local verification

The official ZIP and isolated copies of retained Yahoo/yfinance snapshots gave:

| Bulletin / snapshot | Bulletin OHLC | Bulletin trade quantity | Snapshot OHLC | Snapshot volume | Snapshot session status |
|---|---|---:|---|---:|---|
| ASELS.E / ASELS.IS | 59.1 / 59.1 / 58.45 / 58.5 | 10,142,074 | — | — | Missing (archived OHLC exclusion) |
| BIMAS.E / BIMAS.IS | 404.5 / 405 / 394 / 398.5 | 1,535,393 | 201.125 / 201.125 / 201.125 / 201.125 | 0 | Present |
| KOZAL.E / TRALT.IS | 24.68 / 25.06 / 24.4 / 24.72 | 50,161,321 | — | — | Missing (archived OHLC exclusion) |

BIMAS differences were −203.375 / −203.875 / −192.875 / −197.375 TRY for
O/H/L/C and −1,535,393 for volume. This single-session diagnostic leaves historical
and replacement eligibility false. The audit prints JSON and leaves all input
files intact.
