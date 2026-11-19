# Issuer transcription import

## Intent and approach

Make the issuer-measurement API usable without a custom Python script, preparing a
source-linked input boundary for research integration. The selected approach is a
strict local JSON transcription plus explicitly selected local source bytes. Automatic
PDF extraction adds an unverified parser; direct historical joining lacks publication
and definition evidence. Both remain separate work. Implementation choices are delegated
by the user’s continuing autonomous execution instruction.

## Contract

`import-issuer-metrics --input FILE --source FILE [--source FILE] --artifacts DIR`
requires no database, provider or model. Input is UTF-8 JSON schema_version "1", with
exact top-level keys schema_version/sources/measures. sources contain url/digest; measures
contain all ReportedMeasure fields with all MeasureContext fields. Decimal values are
strings in base currency units; dates are ISO calendar dates or null where allowed.
Unknown/extra keys, duplicate JSON keys, malformed types and nonfinite values fail.
Source digests must match exactly the distinct selected file contents and referenced
observations. Source URLs are metadata, never fetched. No local file path enters artifacts.

The importer retains exact original transcription bytes, source bytes and the existing
issuer report. Output manifest schema_version "1" and status evidence_only contains
transcription ArtifactRef and the complete IssuerMetricsPublication. Matching bytes and
inputs reproduce identical references/counts, independent of file paths/source argument
order. Publication preserves all unverified-source and historical eligibility flags.

The interface bounds transcription reads to 2 MiB and each source to 32 MiB, rejects
empty files, and emits exit 2 with a fixed error/category without input contents or paths.
Exit 0 denotes successful evidence publication even when individual ratios are excluded.
Failures may leave unreferenced artifacts; no completed manifest is returned.

## Boundaries

No PDF parsing, financial formula changes, database schema, runtime dependencies,
shared configuration, model training or historical workflow changes. Authored test data
only; real source/transcription/generated files remain ignored local artifacts.
