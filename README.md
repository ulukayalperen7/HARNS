<p align="center">
  <img src="ui/public/harns-icon.svg" width="80" height="80" alt="HARNS logo">
</p>

<h1 align="center">HARNS</h1>

<p align="center">Harnessed Analysis, Research &amp; Navigation System</p>

<p align="center">
  <a href="https://github.com/ulukayalperen7/HARNS/releases/latest">Download for Mac</a> ·
  <a href="sunum/sunum.pdf">Classroom slides</a> ·
  <a href="wiki/project/course/delivery-report.md">Research results</a> ·
  <a href="wiki/README.md">Project wiki</a>
</p>

HARNS tests historical claims about Borsa İstanbul stocks. Python calculates the results from dated sources. The model requests tools and interprets the evidence. A verifier checks its answer, and a human reviews the conclusion.

## Classroom demonstration

The Engineering Economics project studies 30 stocks and asks four questions. Do sector laggards catch up? Do weekday patterns repeat? What happens after a technical reversal signal? How do prices react when quarterly results become public?

Start with the ASELS report in **History**. Show the event, the two counts below and the source behind them. The [presentation notes](wiki/project/course/classroom-notes.md) cover the other three questions, the backtest and the review decision.

**After ASELS touched its lower Bollinger band, how often did it close above the event-day price within five trading sessions?**

In the course study, **30 of 34** complete windows had at least one higher close. **24 of 34** finished higher on the fifth session itself. The distinction matters if you want to reproduce the result. The report keeps the event definition, observation window and source snapshots together. These are descriptive counts through 10 September 2026. [Study results and limitations](wiki/project/course/delivery-report.md#four-scenario-reports)

## Run your first study

1. **Install the desktop app.** Apple Silicon users can download the DMG and drag HARNS into Applications. The linked Mac build is unsigned by Developer ID and has no Apple notarization. Windows x64 users install and build from the source checkout. [Mac release and checksums](https://github.com/ulukayalperen7/HARNS/releases/tag/v0.1.0) · [Windows source installation](wiki/domains/desktop/windows-acceptance.md)
2. **Save your inputs.** In **Markets**, select an instrument and use **Capture prices** to save a dated price snapshot. The app opens with a local workspace. Course research data and model weights are provisioned separately.
3. **Open New study.** Select a study type, its required sources and the last date it may use. Run it, then open the report in **History** to inspect the measurements, missing observations and source records.

| Study | Question it investigates |
| --- | --- |
| Sector catch-up | After a stock lags its peers, how often does it close the gap? |
| Weekday pattern | Does a pattern found in earlier weeks recur in later weeks? |
| Technical event | What happens to closing prices after a lower-band touch? |
| Disclosure reaction | How does a stock move relative to its benchmark after a quarterly filing? |
| Stock and exchange rate | How closely do stock returns and exchange-rate changes move together? |

## How the evidence works

Python calculates the financial values. The Qwen model interprets selected evidence, and a verifier checks the response against the retained results. When the sources cannot establish what was available by the cutoff, strict reports withhold the affected measurements. SQLite stores the study record alongside references to its source artifacts. [Provenance](wiki/domains/market-data/provenance.md) · [Model and tool policy](wiki/domains/harness/ai-policy.md) · [Trained LoRA adapter](https://huggingface.co/efekurucay/HARNS-Qwen3.5-4B-LoRA)

## Develop locally

From the repository root, use CPython 3.13.18 and uv 0.13.8 to check the core installation.

```sh
uv sync --locked
uv run --locked harns smoke
```

The [native launcher guide](wiki/domains/desktop/native-launcher.md) covers the desktop dependencies, UI build and launch command. The default macOS workspace lives at `~/Library/Application Support/HARNS`. Use a separate workspace for experiments.

| Directory | Contents |
| --- | --- |
| [src/harns](src/harns/) | Financial calculations, source adapters, persistence, CLI and desktop bridge |
| [ui](ui/) | React interface, native launcher and MCP server |
| [experiments](experiments/) | Strategy comparisons, model training and acceptance runs |
| [tests](tests/) | Core and application test suites |
| [wiki](wiki/) | Architecture, research methods and course evidence |
