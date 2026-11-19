"""Strict local transcription import; no source extraction or eligibility inference."""

import json
import re
from dataclasses import asdict, dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from hashlib import sha256
from typing import Any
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


def _artifact(value: object) -> ArtifactRef:
    fields = _fields(value, {"key", "digest", "size"})
    key = _string(fields["key"])
    size = fields["size"]
    if (
        re.fullmatch(r"[0-9a-f]{64}", key) is None
        or fields["digest"] != key
        or type(size) is not int
        or size <= 0
    ):
        raise ValueError("invalid artifact reference")
    return ArtifactRef(key, key, size)


class _RetainedArtifacts:
    """Replay publications against existing objects, without writing new objects."""

    def __init__(self, artifacts: ArtifactStore) -> None:
        self.artifacts = artifacts

    def read(self, ref: ArtifactRef) -> bytes:
        return self.artifacts.read(ref)

    def put(self, payload: bytes) -> ArtifactRef:
        digest = sha256(payload).hexdigest()
        ref = ArtifactRef(digest, digest, len(payload))
        self.artifacts.read(ref)
        return ref


def _json_document(payload: bytes) -> object:
    try:
        return json.loads(
            payload.decode("utf-8"),
            object_pairs_hook=_unique,
            parse_constant=_constant,
        )
    except RecursionError as error:
        raise ValueError("issuer evidence JSON nesting limit") from error


def load_issuer_transcription(
    manifest: bytes,
    artifacts: ArtifactStore,
) -> tuple[IssuerTranscriptionImport, dict[str, Any]]:
    document = _fields(
        _json_document(manifest),
        {"schema_version", "status", "transcription", "publication"},
    )
    if document["schema_version"] != "1" or document["status"] != "evidence_only":
        raise ValueError("unsupported issuer import manifest")
    count_names = (
        "source_count",
        "measure_count",
        "computed_count",
        "excluded_count",
        "reported_ratio_count",
    )
    fields = _fields(document["publication"], {"report", *count_names})
    counts = []
    for name in count_names:
        count = fields[name]
        if type(count) is not int or count < 0:
            raise ValueError("invalid publication count")
        counts.append(count)
    imported = IssuerTranscriptionImport(
        _artifact(document["transcription"]),
        IssuerMetricsPublication(_artifact(fields["report"]), *counts),
    )
    packet = _json_document(artifacts.read(imported.publication.report))
    if not isinstance(packet, dict) or not isinstance(packet.get("sources"), list):
        raise ValueError("invalid issuer report")
    source_refs = tuple(
        _artifact(_fields(source, {"url", "artifact"})["artifact"]) for source in packet["sources"]
    )
    reproduced = import_issuer_transcription(
        artifacts.read(imported.transcription),
        tuple(artifacts.read(ref) for ref in source_refs),
        _RetainedArtifacts(artifacts),
    )
    if reproduced.to_dict() != imported.to_dict():
        raise ValueError("issuer manifest differs from reproduced publication")
    return imported, packet
