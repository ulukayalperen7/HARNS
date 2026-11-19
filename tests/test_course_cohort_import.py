"""Retained course configuration reproduces exactly, without asserting historical truth."""

import json
from dataclasses import replace
from datetime import UTC, date, datetime
from pathlib import Path

import pytest

from harns.application.snapshots import ArtifactRef, canonical_json
from harns.domain.course_cohort import course_cohort
from harns.storage.artifacts import ArtifactError, LocalArtifacts


def test_domain_digest_matches_shared_canonical_publication(tmp_path: Path) -> None:
    cohort = course_cohort(date(2020, 1, 1), date(2020, 12, 31), datetime(2026, 11, 19, tzinfo=UTC))
    ref = LocalArtifacts(tmp_path).put(canonical_json(cohort.to_dict()))
    assert ref.digest == cohort.digest


def test_publication_roundtrip_is_read_only_and_preserves_selection_limits(tmp_path: Path) -> None:
    from harns.application.course_cohort import load_course_cohort, publish_course_cohort

    cohort = course_cohort(date(2020, 1, 1), date(2020, 12, 31), datetime(2026, 11, 19, tzinfo=UTC))
    store = LocalArtifacts(tmp_path)
    ref = publish_course_cohort(cohort, store)
    assert ref.digest == cohort.digest
    assert store.read(ref) == canonical_json(cohort.to_dict())
    assert publish_course_cohort(cohort, store) == ref

    class ReadOnly:
        def put(self, payload: bytes) -> ArtifactRef:
            raise AssertionError("replay must not write")

        def read(self, reference: ArtifactRef) -> bytes:
            return store.read(reference)

    loaded = load_course_cohort(ref, ReadOnly())
    assert loaded == cohort
    assert loaded.to_dict() == cohort.to_dict()
    assert loaded.peer_codes("EREGL") == ("KRDMD",)
    assert loaded.point_in_time_eligible is False


@pytest.mark.parametrize(
    "case",
    [
        "sector",
        "member",
        "extra",
        "flag",
        "source",
        "semantics",
        "schema",
        "bool_schema",
        "date",
        "time",
        "naive",
        "missing",
        "duplicate",
        "nonstandard",
        "noncanonical",
    ],
)
def test_forged_or_noncanonical_documents_are_rejected(tmp_path: Path, case: str) -> None:
    from harns.application.course_cohort import load_course_cohort, publish_course_cohort

    cohort = course_cohort(date(2020, 1, 1), date(2020, 12, 31), datetime(2026, 11, 19, tzinfo=UTC))
    store = LocalArtifacts(tmp_path)
    publish_course_cohort(cohort, store)
    document = cohort.to_dict()
    if case in {"sector", "member"}:
        members = json.loads(json.dumps(document["members"]))
        members[0]["sector_label" if case == "sector" else "symbol"] = "forged"
        document["members"] = members
    elif case == "extra":
        document["known_at"] = "2020-01-01T00:00:00Z"
    elif case == "flag":
        document["point_in_time_eligible"] = True
    elif case == "source":
        document["source_reference"] = "invented"
    elif case == "semantics":
        document["selection_semantics"] = "historical_BIST100"
    elif case == "schema":
        document["schema_version"] = 2
    elif case == "bool_schema":
        document["schema_version"] = True
    elif case == "date":
        document["start"] = 20200101
    elif case == "time":
        document["frozen_at"] = False
    elif case == "naive":
        document["frozen_at"] = "2026-11-19T00:00:00"
    elif case == "missing":
        del document["historical_aliases_verified"]
    payload = canonical_json(document)
    if case == "duplicate":
        payload = payload[:-1] + b',"schema_version":1}'
    elif case == "nonstandard":
        payload = payload.replace(b'"schema_version":1', b'"schema_version":NaN')
    elif case == "noncanonical":
        payload = json.dumps(document, ensure_ascii=False, indent=2).encode()
    ref = store.put(payload)
    with pytest.raises((ValueError, ArtifactError)):
        load_course_cohort(ref, store)


@pytest.mark.parametrize("case", ["size", "digest", "key", "missing", "corrupt", "oversize"])
def test_missing_corrupt_or_invalid_references_fail(tmp_path: Path, case: str) -> None:
    from harns.application.course_cohort import load_course_cohort, publish_course_cohort

    cohort = course_cohort(date(2020, 1, 1), date(2020, 12, 31), datetime(2026, 11, 19, tzinfo=UTC))
    store = LocalArtifacts(tmp_path)
    ref = publish_course_cohort(cohort, store)
    if case == "size":
        ref = replace(ref, size=True)
    elif case == "digest":
        ref = replace(ref, digest="0" * 64)
    elif case == "key":
        ref = replace(ref, key="../outside")
    elif case == "missing":
        (tmp_path / ref.key).unlink()
    elif case == "corrupt":
        (tmp_path / ref.key).write_bytes(b"{}")
    else:
        ref = store.put(b" " * (65536 + 1))
    with pytest.raises((ValueError, ArtifactError)):
        load_course_cohort(ref, store)


def test_oversized_reference_fails_before_reading() -> None:
    from harns.application.course_cohort import load_course_cohort

    class Unreadable:
        def put(self, payload: bytes) -> ArtifactRef:
            raise AssertionError("must not write")

        def read(self, ref: ArtifactRef) -> bytes:
            raise AssertionError("must reject size before reading")

    with pytest.raises(ValueError):
        load_course_cohort(ArtifactRef("a" * 64, "a" * 64, 65537), Unreadable())


def test_publication_rejects_untyped_input_and_unverified_storage(tmp_path: Path) -> None:
    from harns.application.course_cohort import publish_course_cohort

    with pytest.raises(ValueError):
        publish_course_cohort({}, LocalArtifacts(tmp_path))  # type: ignore[arg-type]

    class CorruptStore:
        def put(self, payload: bytes) -> ArtifactRef:
            return ArtifactRef("a" * 64, "a" * 64, len(payload))

        def read(self, ref: ArtifactRef) -> bytes:
            return b"{}"

    cohort = course_cohort(date(2020, 1, 1), date(2020, 12, 31), datetime(2026, 11, 19, tzinfo=UTC))
    with pytest.raises(ValueError):
        publish_course_cohort(cohort, CorruptStore())
