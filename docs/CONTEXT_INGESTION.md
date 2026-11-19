# Local news and speech source claims

`ContextSource` records intended public HTTPS origin, kind news/speech, title, optional
aware declared publication, speaker/channel and declared media duration. It never grants
instructor approval, known_at, source authenticity or historical eligibility. The user
supplied no separate approved-channel list. Claims are literal untrusted source content,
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
text/captions are committed. Source approval, temporal retrieval/harness commitment and
numeric-claim corroboration remain queued; no ASR execution is claimed.
