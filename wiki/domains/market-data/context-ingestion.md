# Local news and speech source claims

`ContextSource` records intended public HTTPS origin, kind news/speech, title, optional
aware declared publication, speaker/channel and declared media duration. It never grants
instructor approval, known_at, source authenticity or historical eligibility. The [course source selection](#course-source-selection) names the two project-selected items. Claims are literal untrusted source content,
not deterministic financial facts or instructions to execute.

`parse_news` accepts bounded UTF-8 plain text and rejects markup/script documents.
`parse_webvtt` accepts cue-only WebVTT with source-relative times, optional cue IDs and
positioning settings. UTF-8 BOM/line endings are handled; final cue spaces/tabs and
extra blank record separators are preserved/handled without treating separators as IDs. Overlaps are permitted with
nondecreasing starts; malformed/duplicate/backward cues fail. NOTE/STYLE/REGION and
nonzero transport mappings are unsupported. An explicit zero LOCAL/MPEGTS timestamp map
is admitted without shifting cues. Labels/tags/entities remain literal; interfaces must
escape them when rendering. Inputs are bounded to 2 MiB.

`import_context(payload, metadata, retrieved_at, artifacts)` validates before publication,
retains exact bytes and a source-linked version-1 report, and returns a saved manifest
through to_dict. Common source metadata is stored once; cue rows link it with
source_ref `#/source`, avoiding multiplicative report growth. Retrieval is normalized to UTC; declared publication after retrieval
fails. Matching inputs/instants reproduce identical references. Speech reports preserve
cue ends beyond declared media duration and flag alignment unverified; they do not shift
or truncate source cues. Duration declarations are not independent audio verification.

```shell
uv run --locked harns import-context --input /private/references/news.txt \
  --kind news --source-url https://example.invalid/source --title 'Selected source' \
  --published-at 2026-09-10T12:00:00+03:00 \
  --retrieved-at 2026-11-19T12:00:00Z --artifacts /private/references/context-artifacts

uv run --locked harns import-context --input /private/references/speech.vtt \
  --kind speech --source-url https://example.invalid/video --title 'Selected speech' \
  --speaker 'Declared speaker' --channel 'Declared channel' \
  --media-duration-seconds 120 --artifacts /private/references/context-artifacts
```

These commands do not fetch data or invoke ASR/models/databases. Source files and dates
are supplied explicitly; output includes schema/status/source refs/item count with fixed
unverified approval and false eligibility. Errors are sanitized and expose no file path
or source text. Save manifest/artifacts privately, outside Git.

## Genuine retained-source proof

The official [September 2024 FOMC page](https://www.federalreserve.gov/monetarypolicy/fomcpresconf20240918.htm)
embeds a public Brightcove video. Its playback metadata links genuine English WebVTT
captions, retained privately with1,149 cues. Seventeen source cues end beyond the declared
video duration; the importer preserves them and records the discrepancy. Video publication/
update metadata does not establish caption publication or historical caption vintage.
Caption publication remains unknown; no fictional timing or approval is introduced.

The official [FOMC written statement](https://www.federalreserve.gov/newsevents/pressreleases/monetary20240918a.htm)
supplies a dated release with an explicit EDT time. A private plain-text extraction is
imported as news, retaining its intended source URL and unverified declaration. The
original HTML remains private; this local text adapter does not certify extraction.
Both genuine sources reproduce identical API/CLI manifests with matching inputs.
The [Board reuse notice](https://www.federalreserve.gov/disclaimer.htm) identifies public-domain
Board information and possible third-party exceptions. No downloaded source/financial
text/captions are committed. Strict historical evidence admission and numeric-claim corroboration remain unavailable.

## Read-only reproduction and observed selection

`load_context(manifest, artifacts)` reparses the retained capture and reproduces the exact
import metadata/report through read-only artifact access. Forged approval, item counts,
source metadata, text or cue timing fails. Manifest/capture/report sizes are checked before
reading. This establishes consistency of retained bytes, not source truth or approval.

`application.context_selection` uses a bounded index with schema_version="1" and sources.
Each entry contains manifest_ref (key/digest/size) and optional assumed_available_at. At
most32 distinct source URLs/report vintages may be selected; ambiguous revisions are
rejected rather than automatically substituted. Every source is reproduced before use.

Strict mode exposes no claim text. Explicit descriptive-observed mode requires an aware
availability assumption not after cutoff/retrieval or before declared publication. Unknown
availability stays excluded. No timestamp is derived from video publication plus relative
cue time. Metadata of excluded sources is withheld from the selection view; original
metadata remains reachable through retained refs.

Selection matches any casefolded literal term, visits source digests/ordinals in fixed order
and respects required item/UTF-8 byte budgets. Whole items are skipped with counts when they
do not fit; quotation text is never silently clipped. Cues exceeding declared media duration
are excluded. Source metadata appears once; arbitrary cue IDs remain in original reports
and are addressed by cue_id_locator plus source_report_ref. Selection reports are bounded
before publication as well as before replay loading.

```shell
uv run --locked harns select-context --index /private/references/context-index.json \
  --as-of 2026-09-10T18:10:00+03:00 --term inflation --term rates \
  --max-items 20 --max-text-bytes 8192 --descriptive-observed \
  --artifacts /private/references/context-artifacts
```

CLI output contains counts/refs/limits, not source text or histories. Full selected claims
remain immutable artifacts with source/capture refs, ordinal and cue timings. Per-source
exclusion counts avoid multiplying every rejected cue into another report. Input/source or
term order does not change selected items. `load_context_selection` reproduces the selection
and source chain read-only, rejecting changed text or policy.

The envelope always marks selected text untrusted source claims, committed_evidence=[] and
strategy_e_eligible=False. Literal prompt-injection-like content cannot approve its source
or modify selection policy. The selector supplies observed context only. The delivery selection applies at the project level. Historical vintage evidence, claim corroboration and controlled evidence commitment remain prerequisites for historical E trades.

The fixed [context admission audit](../harness/workflow-control.md#context-admission-audit) reproduces
this chain under controlled tool order and records those missing requirements as a
blocked gate. Integrity success does not bypass admission or commit source claims.

## Read-only context readiness

```shell
uv run --locked harns context-readiness \
  --selection-ref /private/references/selection.ref.json \
  --artifacts /private/references/context-artifacts
```

The reference contains exactly key/digest/size for a retained context selection. The
command bounds reference input to 4 KiB and reproduces the selection and every source
before returning per-source item/match/selection counts, exclusion reasons, unknown versus
assumed availability and pending admission requirements. It prints references and diagnostic
codes, never claim text, titles, URLs or declared speakers. It writes no report or source
artifact. A corrupted source or forged selection returns a sanitized failure (exit 2).
A valid diagnostic returns exit 1 because strict admission remains blocked, including when
an observed source is selectable. `observed_selectable_source_count` describes selection
under explicit assumptions, not instructor approval or historical eligibility.

This inspection is separate from `audit-context`, which publishes a controlled two-step
admission transcript. Neither command grants approval, fills unknown clocks, commits claims
or corroborates financial assertions. Source capture/selection reports remain unchanged.

Read-only execution against the retained Fed statement/captions reproduces two sources:
strict selection has zero excerpts, observed selection has one statement, and both
readiness views identify one unknown-availability source. The caption count remains
1,149 and strict readiness remains `ANALYSIS_UNSAFE`; no source reports are republished.

## Course source selection

The [project decision](../../project/course/data-readiness.md#project-decision-for-the-course-delivery)
selects the Board's written statement and press conference from 18 September 2024.
The readiness diagnostic assigns each exact manifest digest its project use. Each digest
binds the capture, import clock and official URL. The acceptance runner reproduces both
manifests and selection reports and requires the exact pair. A substituted item fails
even if it comes from the same publisher. The retained strict report keeps zero
excerpts. Descriptive selection keeps one written statement. Neither report
admits a historical Strategy E trade. New selections bind the delivery decision and retain the provenance-only caption exclusion
even if an operator supplies an assumed availability. Stored selections reproduce at their
recorded workflow version. The fixed source pair and read-only replay
apply to the delivery demonstration; imported manifests retain their acquisition facts.

```sh
uv run --locked python experiments/acceptance/context.py PRIVATE_INDEX_JSON PRIVATE_ARTIFACTS
```
