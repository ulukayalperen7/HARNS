# Disclosure issuer-evidence attachment

## Intent and approach

Compose existing issuer evidence into the stored disclosure reaction pilot. The user
has delegated incremental deterministic implementation, review and integration.
An optional explicitly bound evidence attachment is selected: direct automatic joining
would invent source/issuer/time certainty; a separate report would leave the workflow
unusable. This bounded composition does not assess fundamental changes or causal effects.

## Contract

An IssuerEvidenceBinding has positive disclosure_id, explicit issuer_ref, aware
assumed_available_at and bytes of the saved version-1 issuer import manifest. Each
binding selects an existing disclosure in the run; duplicate disclosure bindings and
cross-issuer observations fail. A manifest is strictly parsed and hash/size references
are verified. Its exact retained transcription is replayed through the importer using
a read-only existing-artifact adapter: any missing/corrupt source/transcription/report,
modified result/flags or manifest counts fails without writing artifacts.

The CLI repeats `--issuer-evidence DISCLOSURE_ID ISSUER_REF ASSUMED_AVAILABLE_AT MANIFEST`.
Manifest reads are bounded to 64 KiB. Explicit assumed availability never establishes
published_at/known_at or historical eligibility. No filename enters reports.

With bindings, workflow version 2 includes issuer_evidence and an ordered evidence-check
stage. Without bindings, version 1 report bytes remain unchanged. Attachments carry
verified source/transcription/report refs and user-declared unverified bindings. Strict
mode retains only refs and exclusions, never issuer values; it remains unsafe.
Descriptive mode includes values only when assumed availability is <= cutoff and >=
the assumed disclosure time, and all observation period-end/price-level dates are <=
the assumed source availability date. Any unavailable/future observation excludes the
entire attachment, without suppressing the independent price-only event study. No
comparability, point-in-time eligibility, candidate label or causal claim is granted.

## Boundaries and verification

No SQL/KAP schema, dependency, price calculation, model, provider or automatic PDF change.
Reference-only exclusions contain no source financial values. Retry conflict/replay
protocol remains unchanged; included evidence affects run identity and replay is offline.
Test source forgery, source loss, future and strict exclusions, mixed issuer claims,
changed binding retries, baseline report invariance and actual CLI composition. Real
sources and values remain private ignored artifacts. Native TDD plus one fresh review.
