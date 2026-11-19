"""Strict local transcription import; no source extraction or eligibility inference."""

import json
import re
from dataclasses import asdict, dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from hashlib import sha256
from urllib.parse import urlsplit

from harns.application.issuer_metrics import IssuerMetricsPublication, publish_issuer_metrics
from harns.application.snapshots import ArtifactRef, ArtifactStore
from harns.domain.issuer_metrics import MeasureContext, ReportedMeasure
from harns.domain.reference import text


@dataclass(frozen=True)
class IssuerTranscriptionImport:
    transcription: ArtifactRef
    publication: IssuerMetricsPublication

    def to_dict(self) -> dict[str, object]:
        return asdict(self) | {"schema_version": "1", "status": "evidence_only"}


def _fields(value: object, keys: set[str]) -> dict[str, object]:
    if not isinstance(value, dict) or set(value) != keys:
        raise ValueError("transcription fields differ from the supported schema")
    return {key: value[key] for key in keys}


def _string(value: object) -> str:
    if not isinstance(value, str):
        raise ValueError("transcription requires a string")
    return value


def _optional(value: object) -> str | None:
    return None if value is None else _string(value)


def _date(value: object) -> date:
    text = _string(value)
    result = date.fromisoformat(text)
    if result.isoformat() != text:
        raise ValueError("transcription dates must use ISO calendar notation")
    return result


def _unique(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def _constant(value: str) -> object:
    raise ValueError("nonstandard JSON constant")


def _measure(value: object) -> ReportedMeasure:
    item = _fields(
        value,
        {
            "name",
            "value",
            "unit",
            "source_ref",
            "page",
            "context",
            "definition_ref",
        },
    )
    context = _fields(
        item["context"],
        {
            "issuer_ref",
            "scope",
            "currency",
            "period_start",
            "period_end",
            "period_basis",
            "accounting_basis",
            "measurement_basis",
            "price_level_date",
        },
    )
    if type(item["page"]) is not int:
        raise ValueError("page must be an integer")
    decimal_text = _string(item["value"])
    if (
        re.fullmatch(r"[+-]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?", decimal_text)
        is None
    ):
        raise ValueError("values require ASCII decimal notation without whitespace or separators")
    try:
        number = Decimal(decimal_text)
    except InvalidOperation as error:
        raise ValueError("invalid decimal transcription") from error
    return ReportedMeasure(
        _string(item["name"]),
        number,
        _string(item["unit"]),
        _string(item["source_ref"]),
        item["page"],
        MeasureContext(
            _string(context["issuer_ref"]),
            _string(context["scope"]),
            _string(context["currency"]),
            None if context["period_start"] is None else _date(context["period_start"]),
            _date(context["period_end"]),
            _string(context["period_basis"]),
            _optional(context["accounting_basis"]),
            _optional(context["measurement_basis"]),
            None if context["price_level_date"] is None else _date(context["price_level_date"]),
        ),
        _optional(item["definition_ref"]),
    )


def import_issuer_transcription(
    payload: bytes,
    sources: tuple[bytes, ...],
    artifacts: ArtifactStore,
) -> IssuerTranscriptionImport:
    document = _fields(
        json.loads(payload.decode("utf-8"), object_pairs_hook=_unique, parse_constant=_constant),
        {"schema_version", "sources", "measures"},
    )
    if document["schema_version"] != "1":
        raise ValueError("unsupported transcription schema")
    raw_sources, raw_measures = document["sources"], document["measures"]
    if not isinstance(raw_sources, list) or not isinstance(raw_measures, list) or not raw_measures:
        raise ValueError("sources and nonempty measures must be arrays")
    data = tuple(_measure(item) for item in raw_measures)
    declared: dict[str, str] = {}
    for raw in raw_sources:
        item = _fields(raw, {"url", "digest"})
        url, digest = _string(item["url"]), _string(item["digest"])
        text(url, "source_url")
        parsed = urlsplit(url)
        # urlsplit defers malformed and out-of-range port validation until access.
        _ = parsed.port
        if (
            parsed.scheme != "https"
            or not parsed.hostname
            or parsed.username
            or parsed.password
            or url in declared
            or digest in declared.values()
        ):
            raise ValueError("source URLs and digests must be distinct public HTTPS metadata")
        declared[url] = digest
    selected = {sha256(source).hexdigest(): source for source in sources if source}
    if (
        not sources
        or len(selected) != len(sources)
        or set(selected) != set(declared.values())
        or set(selected) != {item.source_ref for item in data}
    ):
        raise ValueError("select exactly the distinct referenced source bytes")
    refs = {url: artifacts.put(selected[digest]) for url, digest in declared.items()}
    publication = publish_issuer_metrics(data, refs, artifacts)
    transcription = artifacts.put(payload)
    artifacts.read(transcription)
    return IssuerTranscriptionImport(transcription, publication)
