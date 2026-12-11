# Sector catch-up and financial filing reactions

## Which laggards caught up?

The experiment uses every exact sector label shared by at least two of the 30 frozen
stocks. Six sectors supply two stocks each. Eighteen stocks have a unique sector label
and therefore no eligible peer. The peer return is the other stock's close-to-close
return. The retrospective frozen classification labels do not establish historical index membership.

For each 5-, 10- and 20-session lookback, rank stocks by their return less their peer's
return. Detect a lag when the peer rose and the stock trailed by at least five percentage
points. Follow each detection for 5, 10 and 20 exchange sessions. Suppress repeat signals
for the same stock through its longest outcome horizon. Omit windows with missing
session prices. In-sample signals end in December 2025, and chronological test signals
run from January 2026 through September 10. The test uses earlier prices for warmup.
Both partitions censor forward outcomes at their own cutoff.

With the 20-session lookback, the following counts refer to the **20-session outcome**.
A false positive means the stock subsequently underperformed its peer. Equal returns
would be ties. No ties occurred in these cells. A positive relative return can shrink
the initial deficit without closing it.

| Sector | In-sample positive / completed | Test positive / completed | Test false positives | Test full gap closures |
| --- | ---: | ---: | ---: | ---: |
| Automotive | 9 / 21 | 2 / 6 | 4 | 2 |
| Basic Metals / Steel | 7 / 19 | 3 / 7 | 4 | 1 |
| Electric Utilities | 9 / 21 | 3 / 8 | 5 | 2 |
| Retail Trade | 7 / 20 | 5 / 7 | 2 | 2 |
| Telecommunications | 9 / 18 | 5 / 6 | 1 | 1 |
| Transportation / Airlines | 9 / 18 | 0 / 5 | 5 | 0 |

For example, PGSUS trailed THYAO by 5.91 percentage points on January 7, 2026.
Over the next 20 sessions it trailed by another 9.06 points. BIMAS trailed MGROS
by 5.05 points on May 26 and underperformed it by a further 4.07 points.

| Lookback | Forward sessions | In-sample positive / completed | In-sample missing | Test positive / completed | Test missing |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 5 | 20 | 67 / 131 | 10 | 19 / 42 | 2 |
| 10 | 20 | 51 / 115 | 12 | 20 / 40 | 3 |
| 20 | 5 | 61 / 126 | 3 | 27 / 43 | 1 |
| 20 | 10 | 65 / 125 | 4 | 23 / 41 | 3 |
| 20 | 20 | 50 / 117 | 12 | 18 / 39 | 5 |

The counts are event observations. Common peers, repeated stocks and overlapping dates
can make observations dependent. This descriptive sample gives no stable cross-sector
catch-up rule. Identifying a *structural* lag requires causally available issuer and
macro evidence at the signal date. A second period of underperformance alone does
not identify its cause.

## Did TUPRS filing reactions vary with prior price direction?

Use the 11 retained financial disclosures in the reproduced TUPRS reaction study. For
each release, compare standalone-quarter consolidated net profit divided by revenue
with the corresponding prior-year quarter **inside the same filing**. Eight filings
have one eligible comparison. The three annual filings lack this standalone-quarter
comparison. Mixing their annual margins with quarter margins would change the measure.

Classify the pre-filing price trend by the direction of the 20-session close-to-close
move ending one session before the anchor. This intentionally excludes the anchor bar.
The four observed groups below show unweighted five-session mean differences in
percentage points. The sector comparison uses the reaction study's stated PETKM/SASA
peer basket. The market comparison uses XU100. All eight observations have both
comparators at this horizon.

| Same-filing YoY net margin | Prior price trend | Filings | Return minus XU100 | Return minus peer median |
| --- | --- | ---: | ---: | ---: |
| Fell | Down | 2 | +0.78 | +1.30 |
| Fell | Up | 1 | −0.81 | −1.52 |
| Rose | Down | 1 | −5.00 | −0.96 |
| Rose | Up | 4 | +2.39 | +3.48 |

Two contrasting groups each contain a single release. A margin change measures a
reported difference. A fundamental surprise additionally needs an independently
timestamped expectation. A [separate dated-release study](quarterly-releases.md) compares three pre-announcement
consensus estimates and verifies official publication-labelled KAP prints. It also
records the limits of the available vintage and accounting evidence.
Price anchoring uses the local release-time assumption in the source study. These
groups support a descriptive comparison only.

## Reproduce

From the repository root with HARNS installed, supply the retained calibration workspace
and its frozen selection file. The command reads their pinned snapshots and raw KAP
captures, verifies the source reaction run and emits the per-event audit trail, including
all lookbacks and 1/5/20-session filing comparisons. Preserve output outside Git.

```sh
python experiments/strategy-evaluation/sector_filings.py \
  "$workspace" "$selection" > "$output/sector-filings.json"
```

The retained frozen selection produced SHA-256
`137c76a73cdc66bf498fa538ce4f70aa6caa08ee9a2ac11df0c08a0af79766fd`
for the output including its terminal newline.
