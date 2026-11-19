"""Bounded local text and WebVTT parsing; source content is never executed."""

import re
from decimal import Decimal

from harns.domain.context import ContextItem, ContextSource

MAX_CONTEXT_BYTES = 2 * 1024 * 1024
PARSER_VERSION = "1"
_TIME = r"(?:[0-9]{2,}:)?[0-9]{2}:[0-9]{2}\.[0-9]{3}"
_TIMING = re.compile(rf"({_TIME})[ \t]+-->[ \t]+({_TIME})(?:[ \t]+[^\r\n]+)?")


def _decode(payload: bytes) -> str:
    if not isinstance(payload, bytes) or not payload or len(payload) > MAX_CONTEXT_BYTES:
        raise ValueError("context requires 1 to 2 MiB of UTF-8 bytes")
    value = payload.decode("utf-8-sig")
    if any(ord(c) < 32 and c not in "\t\r\n" or 127 <= ord(c) <= 159 for c in value):
        raise ValueError("context contains control characters")
    return value.replace("\r\n", "\n").replace("\r", "\n")


def parse_news(
    payload: bytes, source: ContextSource, raw_capture_ref: str
) -> tuple[ContextItem, ...]:
    """Accept authored plain text, without scraping or converting HTML/script documents."""
    if source.kind != "news":
        raise ValueError("news parser requires news metadata")
    value = _decode(payload)
    if re.search(r"<[/!?]?[A-Za-z][^<>]*>", value) or value.lstrip().lower().startswith(
        ("#!", "javascript:")
    ):
        raise ValueError("news input must be plain text, not markup or a script document")
    return (ContextItem(source, raw_capture_ref, 1, value),)


def _seconds(value: str) -> Decimal:
    components = value.split(":")
    minutes, seconds = components[-2:]
    integer_seconds, milliseconds = seconds.split(".")
    if int(minutes) > 59 or int(integer_seconds) > 59:
        raise ValueError("invalid WebVTT minutes or seconds")
    hours = int(components[0]) if len(components) == 3 else 0
    whole = hours * 3600 + int(minutes) * 60 + int(integer_seconds)
    # Construct directly from decimal text so caller precision cannot round cue positions.
    return Decimal(f"{whole}.{milliseconds}")


def parse_webvtt(
    payload: bytes, source: ContextSource, raw_capture_ref: str
) -> tuple[ContextItem, ...]:
    """Parse cue-only WebVTT; overlaps allowed, starts ordered, duplicates rejected.

    NOTE/STYLE/REGION blocks are outside this bounded adapter. Cue labels and markup
    remain literal untrusted text; consumers must escape them when rendering HTML.
    """
    if source.kind != "speech":
        raise ValueError("WebVTT parser requires speech metadata")
    value = _decode(payload)
    blocks = re.split(r"\n[ \t]*\n(?:[ \t]*\n)*", value)
    if blocks and not blocks[-1].strip(" \t\n"):
        blocks.pop()
    if not blocks:
        raise ValueError("WebVTT header required")
    headers = blocks[0].split("\n")
    if not re.fullmatch(r"WEBVTT(?:[ \t][^\n]*)?", headers[0]):
        raise ValueError("WebVTT header required")
    if headers[1:] not in ([], ["X-TIMESTAMP-MAP=LOCAL:00:00:00.000,MPEGTS:0"]):
        raise ValueError("unsupported WebVTT header or nonzero transport time mapping")
    result: list[ContextItem] = []
    seen: set[tuple[Decimal | None, Decimal | None, str]] = set()
    cue_ids: set[str] = set()
    for block in blocks[1:]:
        lines = block.removesuffix("\n").split("\n")
        cue_id = None
        if "-->" not in lines[0]:
            cue_id = lines.pop(0)
        if not lines or (timing := _TIMING.fullmatch(lines[0])) is None:
            raise ValueError("malformed or unsupported WebVTT cue")
        item = ContextItem(
            source,
            raw_capture_ref,
            len(result) + 1,
            "\n".join(lines[1:]),
            cue_id,
            _seconds(timing[1]),
            _seconds(timing[2]),
        )
        key = (item.start_seconds, item.end_seconds, item.text)
        if key in seen or cue_id is not None and cue_id in cue_ids:
            raise ValueError("duplicate WebVTT cue")
        if result:
            assert item.start_seconds is not None and result[-1].start_seconds is not None
            if item.start_seconds < result[-1].start_seconds:
                raise ValueError("WebVTT cue starts must not go backward")
        seen.add(key)
        if cue_id is not None:
            cue_ids.add(cue_id)
        result.append(item)
    if not result:
        raise ValueError("WebVTT requires nonempty cues")
    return tuple(result)
