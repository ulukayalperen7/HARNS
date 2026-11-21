# Quarterly financial releases and market reactions

HARNS reproduced eleven TUPRS financial releases from March 2024 through August
2026. Each official English KAP notification print identifies the filing and labels
the date and time of publication. Each clock falls after the assumed exchange
close on its anchor session. The stock, XU100 and PETKM/SASA peer windows share
the same trading calendar. All 33 one-, five- and twenty-session endpoints are
complete. The output also records the individual peer-median and index differences.
These describe the market response and cannot identify a causal effect of earnings.
[Borsa İstanbul’s description of KAP](https://www.borsaistanbul.com/en/companies/public-disclosure-platform) · [Filing and presentation inventory](../../market-data/issuer-metrics.md)

## What changed in the accounts?

For the eight interim releases, HARNS reads the current standalone-quarter revenue
and profit attributable to the parent and their matching comparative from the same
KAP table. The three annual releases supply annual comparisons. For three Q2
filings, H1 minus Q2 also recovers Q1 on the same period-end purchasing-power
basis. A Q3 year-to-date column alone cannot supply a separate Q2. Every release
records current and quick ratios for both balance sheet dates, and current and
comparative operating cash flows over the stated year-to-date window.

The issuer's rounded consolidated Q2 2024 figures yield the following changes.
The small preceding-quarter parent profit makes its percentage change unusually
large. Its reconstructed Q1 value was TRY 347 million at June purchasing power.
The downloaded English presentation carries an October 2024 date. Its EBITDA
definition and quarter comparisons support a retrospective cross-check. The
closing price event itself is anchored to the August statutory notification.
[Issuer results table, p. 14](https://www.tupras.com.tr/assets/uploads/investor-relations/presentation/tupras-Q224-results-webcast-presentation.pdf#page=14) · [Dated August KAP release](https://www.kap.org.tr/en/api/BildirimPdf/1321133)

| Q2 2024, TRY million | Q2 | Change from Q1 | Change from same quarter last year |
|---|---:|---:|---:|
| Sales | 190,716 | +6.32% | +3.86% |
| Issuer EBITDA including inventory effects | 12,424 | +19.57% | −53.79% |
| Net profit attributable to parent | 5,004 | +1,342.07% | −46.47% |

An Internet Archive capture dated 6 November 2024 at 08:15:35 UTC contains an
identical copy of the issuer's Turkish Q3 presentation. The two SHA-256 values
match. Its table reports TRY 15,109 million in quarterly EBITDA on sales of TRY
196,223 million, giving a margin of 7.70%, compared with 16.95% one year earlier.
Starting at the first exchange close after the archive capture (6 November),
the five-session return was +1.25%, or −3.70 pp relative to XU100 and +0.23 pp
relative to the peer median. The capture establishes availability by that morning.
The price series retains its separate historical-vintage limitation.
[Archived issuer presentation](https://web.archive.org/web/20241106081535id_/https://www.tupras.com.tr/assets/uploads/yatirimci-iliskileri/sunum/tupras-3c24-telekonferas-sunumu.pdf) · [Publisher copy](https://www.tupras.com.tr/assets/uploads/yatirimci-iliskileri/sunum/tupras-3c24-telekonferas-sunumu.pdf)

## Earnings surprises and the preceding stock trend

For three releases, Deniz Yatırım's morning bulletin described TUPRS earnings as
due after the close. The script extracts the separate market-consensus net profit
and compares it to the KAP parent-attributable result on that release. The price
trend uses 20 sessions ending before the anchor. These selected examples include
a positive surprise with a falling price and a negative surprise with a rising
price. Differences below are in percentage points. The original filing and all
forecast document hashes are in the [source index](../../../../experiments/strategy-evaluation/quarterly_sources.json).

| Release | Consensus / actual net profit, TRY million | Surprise | Prior price trend | Five sessions vs XU100 | Five sessions vs peers |
|---|---:|---:|---|---:|---:|
| 5 Aug 2024 | 3,740 / 5,004.075 | +33.80% | Falling | +5.93 | +3.27 |
| 29 Apr 2025 | 172 / 97.077 | −43.56% | Falling | −4.37 | −0.67 |
| 6 May 2026 | 3,808 / 3,709.759 | −2.58% | Rising | −5.33 | −9.69 |

The dated forecasts cover three of eleven filings. They were selected by public
source availability. The small, non-random sample cannot establish a general
relationship. [August forecast](https://www.denizyatirim.com/Uploads/Gunluk_Bulten_-_05.08.2024_7244.pdf) · [April forecast](https://www.denizbank.com/medium/document-file-10072.vsf) · [May forecast](https://www.denizyatirim.com/Uploads/Gunluk_Bulten_-_06.05.2026__13725.pdf)

## Dated Fintables observations

Fintables' 30 July 2025 note reported second-quarter net debt/EBITDA of −0.9×.
Its 9 February 2026 note reported −0.92× and published the Q4 2025 comparisons
below. The negative multiples indicate reported net cash. The published multiples
keep Fintables' own definition and displayed precision. The two source dates
belong to the notes and are distinct from KAP disclosure dates.
[Fintables Q2 note](https://storage.fintables.com/media/uploads/tupras-analist-toplantisi-notlari.pdf) · [Fintables Q4 note](https://storage.fintables.com/media/uploads/tuprs-analist-toplantisi-notlari-son_leq6DRr.pdf)

| Reported metric | 2025/12 | 2024/12 | Difference |
|---|---:|---:|---:|
| Quarterly EBITDA margin | 6.92% | 4.64% | +2.28 pp |
| Return on equity | 8.05% | 6.40% | +1.65 pp |
| Leverage ratio | 37.53% | 36.97% | +0.56 pp |
| Current ratio | 1.40× | 1.25× | +0.15× |

The notes have dates without verified intraday publication clocks. The separate
Fintables comparison starts at the first trading close **after** each note date.
Over the next five sessions, TUPRS trailed XU100 by 4.71 pp for the July note and
0.51 pp for the February note. The corresponding differences from the two-peer
median were −5.69 and −0.40 pp. These later windows answer what happened after the
note was available under this dating convention.

## Valuation and dating limits

Ten releases have a preceding retained statement. For each, price/book at the
pre-announcement close uses the prior publication's parent equity and paid-up
capital. The first following close uses the newly published equity and capital.
The first release has no prior retained denominator. Capital uses quoted units of
one nominal TRY and the statements' displayed thousand-TRY precision. For Q2
2024 the two estimates were 1.301× and 1.310×. For Q1 2026 they were 1.434× and
1.412×. A change can reflect both stock price and updated book value. These
industrial-company definitions apply to the selected oil refiner.
[Issuer capital structure](https://www.tupras.com.tr/en/capital-structure) · [FY2025 financing notice specifying 1 TRY nominal units](https://kap.org.tr/en/Bildirim/1570793)

KAP supplies publication-labelled prints for identifiable notifications. HARNS
pins the bytes it inspected. A later retrieval of a print does not certify that
exact PDF binary existed at the stated second, that a mirror has no revisions or
that every historical price is its original vintage. The documented Istanbul
session clocks and retained price-source limitations apply. Fintables' date-only
notes and the later English issuer presentation cannot be inserted into earlier
trading decisions.

## Reproduce

Use the private calibration workspace and selection file. The
[source index](../../../../experiments/strategy-evaluation/quarterly_sources.json)
lists 19 public document URLs, expected filenames and SHA-256 digests. Store the
matching PDFs in a private directory. Poppler's `pdftotext` must be on the PATH.
Changing the evidence bytes stops the replay. Retain the matched copies if a
publisher regenerates its PDF.

```sh
python -m experiments.strategy-evaluation.quarterly_release \
  "$workspace" "$selection" "$pdf_directory" > "$output/quarterly.json"
```

The verified output SHA-256 is
`3c0105ca51e8f46b0fa04ea01608e764092313b85af8ee2592660f2d74cb88a2`.
