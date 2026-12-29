# Market data

## Purpose and scope

Own capture, normalization, source identity, time and immutable publication for retained
financial inputs. Scenario-specific calculations belong to [research](../research/overview.md).

## Modules

| Page | When to read |
| --- | --- |
| [Provenance](provenance.md) and [data dictionary](data-dictionary.md) | Interpret units, source and effective times, calendars, identity and artifact references |
| [Validation evidence](validation-evidence.md) and [macro evaluation](macro-context-evaluation.md) | Check observed source coverage, eligibility limits and evaluated context selection |
| [SQLite workspace](sqlite-workspace.md) | Locate persisted records, initialize an isolated workspace or create a consistent backup |
| [BIST bulletin audit](bist-bulletins.md) | Compare official daily exchange observations with a pinned provider snapshot |
| [Disclosure evidence](disclosure-evidence.md) and [issuer metrics](issuer-metrics.md) | Interpret retained KAP filings, accounting definitions, TUPRS source coverage and revisions |
| [Macro context](macro-context.md) and [context ingestion](context-ingestion.md) | Import and select FX, macro, news and permitted speech records at a cutoff |

## Rules and verification

Keep captures and their manifest references together. Report missing or unverified source
properties explicitly. Verify eligibility independently of the fact that a file was
retrieved, hashed or compared. Review the
[historical data validation](validation-evidence.md) for exercised inputs.

## BIST Equity Market calendar

The installed XIST calendar covers January 2023 through December 2027. Each
edition retains source URLs and digests for annual holiday exceptions. The
calendar includes the February 2023 closure and cancellation of that day's
trades. Unpublished dates fail with a coverage error. The 2022 reference
remains separate for archived research. [2023 equity holiday notice](https://borsaistanbul.com/files/pay-piyasasi-2023-yili-tatil-tablosu.pdf) · [February 2023 exchange notice](https://www.kap.org.tr/en/Bildirim/1111497) · [2027 equity holiday notice](https://www.borsaistanbul.com/files/equity-market-2027-holiday-schedule.pdf)

HARNS records the current ordinary equity schedule for 2027 in Europe/Istanbul.
The scheduled opening-auction collection starts at 09:40 and trading ends at
18:10 on full days and 12:40 on half days. Historical session times, actual
publication times, and unannounced deviations remain unverified. Completed
research and pending operations retain their original calendar edition.
[Equity Market Procedure, Annex 11](https://www.borsaistanbul.com/files/equity-market-procedure.pdf)

## Source anchors

[Source adapters](../../../src/harns/data/) · [storage](../../../src/harns/storage/)
· [reference and price contracts](../../../src/harns/domain/)
