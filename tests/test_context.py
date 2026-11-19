"""Synthetic authored context tests."""

from datetime import datetime
from decimal import Decimal, localcontext

import pytest

from harns.data.transcripts import parse_news, parse_webvtt
from harns.domain.context import ContextSource


def source(kind: str = "speech") -> ContextSource:
    return ContextSource("https://example.org/context", kind, "Synthetic")


@pytest.mark.parametrize(
    "url",
    [
        "http://example.org/a",
        "https://u:p@example.org/a",
        "https://localhost/a",
        "https://127.0.0.1/a",
        "https://[::1]/a",
        "https://example.org:99999/a",
        "https://example.org:bad/a",
        "https://example.org:0/a",
        "https://127.1/a",
        "https://example.org/a b",
        "https://example.org/\n",
        "file:///tmp/source",
    ],
)
def test_unsafe_url(url: str) -> None:
    with pytest.raises(ValueError):
        ContextSource(url, "news", "Title")


def test_unverified_source_and_naive_time() -> None:
    assert source().approval_status == "unverified"
    assert source().known_at is None
    assert not source().point_in_time_eligible
    with pytest.raises(ValueError):
        ContextSource("https://example.org/a", "news", "Title", datetime(2026, 1, 1))
    with pytest.raises(ValueError):
        source("disclosure")


def test_news_literal_claim() -> None:
    item = parse_news(b"\xef\xbb\xbfClaim: 123.45\nUnverified.", source("news"), "a" * 64)[0]
    assert item.text == "Claim: 123.45\nUnverified."
    assert item.raw_capture_ref == "a" * 64
    assert item.source == source("news")
    assert item.start_seconds is None


@pytest.mark.parametrize(
    "payload",
    [
        b"",
        b" \n",
        b"<html>claim</html>",
        b"<script>alert(1)</script>",
        b"#!/bin/sh\necho claim",
        b"javascript:alert(1)",
        b"a\x00b",
        b"a\x01b",
        "a\u0085b".encode(),
        b"\xff",
        b"x" * (2 * 1024 * 1024 + 1),
    ],
)
def test_news_invalid(payload: bytes) -> None:
    with pytest.raises(ValueError):
        parse_news(payload, source("news"), "a" * 64)


def test_vtt_ids_overlap_and_literal_labels() -> None:
    items = parse_webvtt(
        (
            b"\xef\xbb\xbfWEBVTT\n\nintro\n00:01.001 --> 00:03.002 align:start\n"
            b"<v Speaker>Claim &amp;</v>\n\n2\n00:02.000 --> 00:04.000\nSecond"
        ),
        source(),
        "a" * 64,
    )
    assert [i.ordinal for i in items] == [1, 2]
    assert [i.cue_id for i in items] == ["intro", "2"]
    assert items[0].text == "<v Speaker>Claim &amp;</v>"
    assert items[0].start_seconds == Decimal("1.001")
    assert items[1].end_seconds == Decimal("4.000")


def test_decimal_context_independence() -> None:
    with localcontext() as ctx:
        ctx.prec = 2
        item = parse_webvtt(b"WEBVTT\n\n01:02:03.456 --> 01:02:04.789\nClaim", source(), "a" * 64)[
            0
        ]
    assert item.start_seconds == Decimal("3723.456")


@pytest.mark.parametrize(
    "body",
    [
        "00:01.000 --> 00:01.000\nClaim",
        "00:02.000 --> 00:01.000\nClaim",
        "-00:01.000 --> 00:02.000\nClaim",
        "00:60.000 --> 01:02.000\nClaim",
        "00:01 --> 00:02\nClaim",
        "00:01.000 --> 00:02.000",
        "00:01.000 --> 00:02.000\n  ",
        "00:01.000 --> 00:02.000\nClaim\n\n00:01.000 --> 00:02.000\nClaim",
        "00:02.000 --> 00:03.000\nOne\n\n00:01.000 --> 00:02.000\nTwo",
        "NOTE unsupported",
        "00:01.000 --> 00:02.000\nA\x00B",
    ],
)
def test_vtt_invalid_cues(body: str) -> None:
    with pytest.raises(ValueError):
        parse_webvtt(("WEBVTT\n\n" + body).encode(), source(), "a" * 64)


@pytest.mark.parametrize("payload", [b"00:01.000 --> 00:02.000\nClaim", b"WEBVTT"])
def test_vtt_requires_header_and_cues(payload: bytes) -> None:
    with pytest.raises(ValueError):
        parse_webvtt(payload, source(), "a" * 64)


def test_zero_transport_timestamp_map_preserves_local_cue_timing() -> None:
    payload = (
        b"WEBVTT\nX-TIMESTAMP-MAP=LOCAL:00:00:00.000,MPEGTS:0\n\n"
        b"00:01.000 --> 00:02.000 align:middle\nAuthored claim"
    )
    result = parse_webvtt(payload, source(), "a" * 64)
    assert result[0].start_seconds == Decimal("1.000")
    assert result[0].end_seconds == Decimal("2.000")
    with pytest.raises(ValueError):
        parse_webvtt(payload.replace(b"MPEGTS:0", b"MPEGTS:90000"), source(), "a" * 64)


def test_final_cue_text_preserves_spaces_and_tabs() -> None:
    items = parse_webvtt(
        b"WEBVTT\n\n00:01.000 --> 00:02.000\nAuthored claim \t", source(), "a" * 64
    )
    assert items[0].text == "Authored claim \t"


def test_extra_blank_record_separators_do_not_become_cue_ids() -> None:
    items = parse_webvtt(
        b"WEBVTT\n\n\n00:01.000 --> 00:02.000\nFirst\n\n\n00:03.000 --> 00:04.000\nSecond\n",
        source(),
        "a" * 64,
    )
    assert [item.text for item in items] == ["First", "Second"]
