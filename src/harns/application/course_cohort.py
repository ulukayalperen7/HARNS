"""Canonical publication and read-only replay of the fixed course study selection."""

from dataclasses import asdict
from datetime import date, datetime
from hashlib import sha256

from harns.application.snapshots import ArtifactRef, ArtifactStore, canonical_json
from harns.application.verification import (
    RetainedArtifacts,
    artifact_ref,
    read_json,
    require_fields,
    require_string,
    retain_verified,
)
from harns.domain.course_cohort import CourseCohort, course_cohort


def publish_course_cohort(cohort: CourseCohort, artifacts: ArtifactStore) -> ArtifactRef:
    """Retain study configuration without certifying its historical source semantics."""
    if type(cohort) is not CourseCohort:
        raise ValueError("course publication requires a CourseCohort")
    return retain_verified(canonical_json(cohort.to_dict()), artifacts)


def load_course_cohort(ref: ArtifactRef, artifacts: ArtifactStore) -> CourseCohort:
    """Reproduce the exact supported selection against existing retained artifacts."""
    if not isinstance(ref, ArtifactRef):
        raise ValueError("course loading requires an artifact reference")
    artifact_ref(asdict(ref))
    if ref.size > 65536:
        raise ValueError("course configuration exceeds 64 KiB")
    payload = artifacts.read(ref)
    if len(payload) != ref.size or sha256(payload).hexdigest() != ref.digest:
        raise ValueError("course artifact integrity mismatch")
    fields = require_fields(
        read_json(payload),
        {
            "schema_version",
            "source_reference",
            "selection_semantics",
            "start",
            "as_of",
            "frozen_at",
            "historical_membership_verified",
            "historical_classification_verified",
            "historical_aliases_verified",
            "point_in_time_eligible",
            "members",
        },
    )
    if type(fields["schema_version"]) is not int or fields["schema_version"] != 1:
        raise ValueError("unsupported course configuration schema")
    cohort = course_cohort(
        date.fromisoformat(require_string(fields["start"])),
        date.fromisoformat(require_string(fields["as_of"])),
        datetime.fromisoformat(require_string(fields["frozen_at"])),
    )
    reproduced = publish_course_cohort(cohort, RetainedArtifacts(artifacts))
    if reproduced != ref:
        raise ValueError("course artifact differs from reproduced configuration")
    return cohort
