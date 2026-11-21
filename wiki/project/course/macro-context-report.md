# Macro and contextual evidence integration

The fifth course question asks how EREGL returns moved with USD/TRY and what contemporary macro and commentary evidence can accompany that measurement. HARNS calculates the return pairs first. A separate admission step decides which observations and excerpts may accompany them. The scope covers 1 January 2024 to 10 September 2026.

## Stock and currency

The descriptive study matched 660 adjacent-session EREGL and USD return pairs and excluded 13 dates. Pearson's correlation was −0.1471. This describes weak negative linear co-movement in the selected history. It supplies neither a causal exchange-rate sensitivity nor a forecast. Missing sessions stay excluded. The strict study withholds the measurement because availability and original data vintages remain unverified. [Calculation and replay](../../domains/market-data/macro-context.md) · [Five-question results](deterministic-acceptance.md)

## Five required macro components

A separate end-of-day diagnostic uses 10 September 2026 at 23:59:59 in Istanbul and a maximum FX observation age of three calendar days. The table reproduces the two retained macro bundles at this specific cutoff. The observations use their source-specific units.

| Component | Descriptive value | Timing and meaning |
|---|---|---|
| USD/TRY | 48.4069 buying, 48.4941 selling | CBRT indicative TRY quotes per USD on 10 September. |
| EUR/TRY | 56.3113 buying, 56.4128 selling | Same bulletin, per EUR. |
| CBRT one-week repo | 37.00% | Latest effective entry in the retained source was 23 January 2026. |
| Federal funds target | 3.50–3.75% | Latest effective range in the retained source was 11 December 2025. |
| Turkish CPI | Unavailable | The imported table distinguishes monthly and year-on-year percentage changes. The selected import lacks bound release evidence for the required observation. |

Four components passed the descriptive selection and zero passed strict selection. Both bundles returned `ANALYSIS_UNSAFE` because eligibility requires all five. A final-date value cannot be carried back to an earlier trade. Strategy D first requires an eligible C ledger and dated macro inputs for each candidate entry. The demonstrated EREGL C ledger was withheld. [Macro bundle and data sources](../../domains/market-data/macro-context.md#combined-current-macro-evidence) · [Strategy comparison](delivery-report.md#strategy-comparison)

## Written and spoken evidence

The project selected the Federal Reserve's 18 September 2024 written statement and Chair Powell's press conference. The written release states 14:00 EDT (18:00 UTC). At the course's 18:10 Istanbul cutoff on 10 September 2026 the observed selector admitted one statement excerpt under its explicit availability assumption. Strict selection admitted zero. The original caption import contains 1,149 cues, including 17 ending after the publisher's declared video length. Caption availability remains unknown. The admission workflow committed zero claims and withheld Strategy E. [Official statement](https://www.federalreserve.gov/newsevents/pressreleases/monetary20240918a.htm) · [Official press conference](https://www.federalreserve.gov/monetarypolicy/fomcpresconf20240918.htm) · [Item-level selection decision](data-readiness.md#project-decision-for-the-course-delivery)

A separate audio exercise used the MP4 linked by the official player. We decoded media seconds 47.166–67.556 to mono 16 kHz PCM and transcribed this 20.390-second clip offline with Whisper.cpp 1.9.1 and the large-v3-turbo weights. It produced four cues. The final cue ends at clip second 20.400, 0.010 seconds beyond the audio. The publisher's corresponding numerical phrase is in cue 18, at publisher seconds 88.956–92.376. These two timebases disagree. Each locator stays attached to its own source. One segment provides no basis for correcting the rest of the recording.

| Manually reviewed feature | Reading of this clip |
|---|---|
| Topic and event | United States monetary policy, target-rate decision. |
| Speaker and stance | Chair Jerome Powell describes reduced policy restraint. |
| Verifiable claim | A half-percentage-point cut. The structured Fed table gives 5.25–5.50% before the decision and 4.75–5.00% effective 19 September. Each bound fell 50 basis points. HARNS reparsed the retained original table to check both differences. |
| Uncertainty | The speaker expresses confidence conditional on recalibrating policy. This qualitative outlook has no verified probability or measured labor-market effect in this exercise. |
| Use | Retrospective consistency across two publications from the same institution. The annotation has no instructor approval, verified historical availability or automatic admission to a trading strategy. |

The public item and the structured table have different clocks. The decision was announced on 18 September and took effect on 19 September. Word matches and aligned magnitudes alone establish neither the exact historical cue time nor the economic truth of a forecast. [Federal Reserve rate table](https://www.federalreserve.gov/monetarypolicy/openmarket.htm) · [Context admission](../../domains/market-data/context-ingestion.md)

## Reproduction

The private calibration workspace holds the original source bytes. To verify the excerpt selection, use its `artifacts` directory and the following content-addressed index.

```sh
python experiments/acceptance/context.py "$ARTIFACTS/9d9b78c7352e6f86af3dc2589f0d00072234906aff785cd42cf0c803c93fe046" "$ARTIFACTS"
```

Strict selection reproduces `71d4ff2d64687df8d9449b558c6b92acddf628945287baa8d09085558ff96033` and observed selection reproduces `f70e550c0e5a0fce3384c00112c90e2af34fa2d3702bf1fe42dd0903df069a3a`. The end-of-day macro bundle digests are `f37c380d678157d8011552304da50e342c362bc3314574328267b01838dbfb44` (descriptive) and `b2e79c3bace04cf29982eda73d00f0d1a30f268a4f79532635e9f186f5108976` (strict). Each can be replayed with `load_macro_bundle` and the matching retained artifact reference.

For the speech exercise, set `WHISPER_MODEL` to the local model file and run these commands in a private output directory. The source player can change its media offerings. Use the retained clip for an exact offline replay.

```sh
media_url=$(yt-dlp --no-warnings -f http-995k-360p-1 -g 'https://players.brightcove.net/66043936001/default_default/index.html?videoId=6362125774112')
ffmpeg -v error -ss 47.166 -i "$media_url" -t 20.390 -vn -ac 1 -ar 16000 -c:a pcm_s16le clip.wav
whisper-cli -m "$WHISPER_MODEL" -f clip.wav -l en -t 2 -ng -ovtt -of clip
python "$HARNS_ROOT/experiments/acceptance/speech.py" "$ARTIFACTS" clip.wav clip.vtt
```

| Retained object | SHA-256 |
|---|---|
| PCM WAV | `f02c78bd411a19b4f38ae4f71e003287ff65c93a1187eab9002fccb170dfb5d1` |
| Local ASR WebVTT | `162a17c8333e6392100be86691b14ff95dcf63463fca5fcc128770e17643081d` |
| Whisper model | `1fc70f774d38eb169993ac391eea357ef47c88757ef72ee5943879b7e8e2bc69` |

The private source archive and model are required for exact offline reproduction. Public publication of the media, captions, and financial data is outside the delivery. [Source provenance and reuse](../../domains/market-data/context-ingestion.md#genuine-retained-source-proof)
