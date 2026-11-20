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
course cohort. Repeat `--symbol ASELS --symbol THYAO` for an explicit subset.
No network request, ticker alias substitution or corporate-action adjustment occurs.

The parser accepts one matching `thbYYYYMMDD1.csv` ZIP member, bounded to 4 MiB
compressed and 16 MiB expanded, 50,000 rows and 128 columns. It validates dates,
unique instrument rows, required distinct header fields, selected `.E`/`EQT`
equities, positive consistent OHLC and positive integral traded quantities.
Missing requested symbols are reported explicitly; selected nontraded or malformed
rows fail the import. Derivative instruments and AOF rows cannot replace equities.
Raw source field names drive parsing; documentation column positions are not assumed.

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
It contains `thb202404091.csv`: 5,939 instrument rows and 29 exact course symbols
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
The inspection downloaded and parsed bytes in memory; it did not retain a source file,
run the application importer or mutate existing artifacts.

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

No tests, lint, build or application import were executed for this implementation,
per the task restriction. Original publication time, original file vintage, historical
identity and provider-compatible adjustment factors remain unresolved.
