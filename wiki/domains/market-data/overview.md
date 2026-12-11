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

## Source anchors

[Source adapters](../../../src/harns/data/) · [storage](../../../src/harns/storage/)
· [reference and price contracts](../../../src/harns/domain/)
