"""Unverified source claims, separate from deterministic financial facts."""

import ipaddress
import re
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from urllib.parse import urlsplit

from harns.domain.reference import instant, text


@dataclass(frozen=True)
class ContextSource:
    source_url: str
    kind: str
    title: str
    declared_publication_at: datetime | None = None
    speaker: str | None = None
    channel: str | None = None
    media_duration_seconds: Decimal | None = None

    def __post_init__(self) -> None:
        text(self.source_url, "source_url")
        if any(character.isspace() for character in self.source_url):
            raise ValueError("source URL must not contain whitespace")
        parsed = urlsplit(self.source_url)
        _ = parsed.port
        host = parsed.hostname or ""
        if (
            parsed.scheme != "https"
            or parsed.port == 0
            or not host
            or parsed.username is not None
            or parsed.password is not None
            or "\\" in self.source_url
        ):
            raise ValueError("source requires public HTTPS URL metadata without credentials")
        try:
            address = ipaddress.ip_address(host)
        except ValueError:
            if (
                "." not in host
                or host.replace(".", "").isdigit()
                or host.endswith((".localhost", ".local", ".internal"))
                or re.fullmatch(r"[A-Za-z0-9.-]+", host) is None
                or any(
                    not label or label.startswith("-") or label.endswith("-")
                    for label in host.split(".")
                )
            ):
                raise ValueError("source requires public host metadata") from None
        else:
            if not address.is_global:
                raise ValueError("source requires public address metadata")
        if self.kind not in {"news", "speech"}:
            raise ValueError("context kind must be news or speech")
        text(self.title, "title")
        for label, value in (("speaker", self.speaker), ("channel", self.channel)):
            if value is not None:
                text(value, label)
        if self.declared_publication_at is not None:
            instant(self.declared_publication_at)
        if self.media_duration_seconds is not None and (
            self.kind != "speech"
            or not isinstance(self.media_duration_seconds, Decimal)
            or not self.media_duration_seconds.is_finite()
            or self.media_duration_seconds <= 0
        ):
            raise ValueError("declared media duration requires positive finite speech seconds")

    @property
    def approval_status(self) -> str:
        return "unverified"

    @property
    def known_at(self) -> None:
        return None

    @property
    def point_in_time_eligible(self) -> bool:
        return False


@dataclass(frozen=True)
class ContextItem:
    source: ContextSource
    raw_capture_ref: str
    ordinal: int
    text: str
    cue_id: str | None = None
    start_seconds: Decimal | None = None
    end_seconds: Decimal | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.source, ContextSource):
            raise ValueError("context source metadata required")
        if re.fullmatch(r"[0-9a-f]{64}", self.raw_capture_ref) is None:
            raise ValueError("raw capture requires a content digest")
        if type(self.ordinal) is not int or self.ordinal < 1:
            raise ValueError("context ordinal must be positive")
        if not isinstance(self.text, str) or not self.text.strip():
            raise ValueError("context text must not be empty")
        if any(ord(c) < 32 and c not in "\t\r\n" or 127 <= ord(c) <= 159 for c in self.text):
            raise ValueError("context text contains control characters")
        if self.cue_id is not None:
            text(self.cue_id, "cue_id")
        if self.source.kind == "news":
            if any(v is not None for v in (self.cue_id, self.start_seconds, self.end_seconds)):
                raise ValueError("news has no cue timing")
        else:
            for value in (self.start_seconds, self.end_seconds):
                if not isinstance(value, Decimal) or not value.is_finite() or value < 0:
                    raise ValueError("cue timing requires finite nonnegative Decimal seconds")
            assert self.start_seconds is not None and self.end_seconds is not None
            if self.end_seconds <= self.start_seconds:
                raise ValueError("cue end must follow start")
