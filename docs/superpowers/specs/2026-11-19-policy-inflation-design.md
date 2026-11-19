# Policy and Inflation Evidence

Continue the authorized deterministic course scope using existing Python, immutable
artifacts and thin CLI adapters. Model work follows deterministic workflows.

Policy imports retain CBRT repo effective levels and Fed target ranges. A retained
manifest is reproduced read-only before selection. Strict selection exposes no levels
without historical availability evidence. Explicit descriptive selection requires an
assumed local effective clock: Europe/Istanbul for CBRT, America/New_York for Fed.
This clock is an assumption, never an announcement time or verified known_at.

Keep one chosen source vintage per policy series. Select the latest effective state
before the requested start as a seed, in-window effective changes, and the active state
at the cutoff; exclude future assumptions and reject ambiguous/nonexistent wall times.
Rate persistence is an effective-state interpretation, not interpolation of observations.
Do not infer unchanged meetings, announcement surprises, causal effects or advice.

CPI imports use the official CBRT republication identifying TURKSTAT as origin. Preserve
monthly/yearly percentage changes and both conflicting source basis labels; do not
construct index levels or infer release timestamps from observation months. CPI time
selection requires independently evidenced availability and is outside this adapter.

No dependencies, database schema, model files or source values enter the changes. Local
actual-source proof remains ignored; authored tests cover parsing, corruption and time gates.
