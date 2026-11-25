"""Bounded local manifest inputs for the stored disclosure research command."""

import argparse
import json
import re
from datetime import datetime
from pathlib import Path
from uuid import uuid4

from harns.analytics.disclosure import DisclosureReactionConfig
from harns.application.disclosure_issuer import IssuerEvidenceBinding
from harns.application.disclosure_requests import BoundedDisclosureArtifacts
from harns.application.disclosure_research import (
    ReactionAssumptions,
    read_disclosure_evidence,
    require_disclosure_ticker,
    run_disclosure_reaction,
)
from harns.application.research import ResearchRepository, replay_run
from harns.application.snapshots import ArtifactRef, ArtifactStore
from harns.data.bist_calendar import bist_calendar


def read_manifest(path: Path) -> ArtifactRef:
    try:
        with path.open("rb") as stream:
            payload = stream.read(65537)
        if len(payload) > 65536:
            raise ValueError("manifest size limit")
        document = json.loads(payload)
        if document["schema_version"] not in {"2", "3"} or document["status"] != "evidence_only":
            raise ValueError("unsupported manifest")
        ref = ArtifactRef(**document["evidence"])
        if (
            not isinstance(ref.key, str)
            or re.fullmatch(r"[0-9a-f]{64}", ref.key) is None
            or ref.key != ref.digest
            or type(ref.size) is not int
            or ref.size < 0
        ):
            raise ValueError("invalid evidence reference")
        return ref
    except (ValueError, KeyError, TypeError, OSError) as error:
        raise ValueError("invalid local disclosure manifest") from error


def run_reaction(
    arguments: argparse.Namespace, artifacts: ArtifactStore, repository: ResearchRepository
) -> int:
    clocks = (arguments.publication_timezone, arguments.full_close, arguments.half_close)
    if (arguments.descriptive and not all(value is not None for value in clocks)) or (
        not arguments.descriptive and any(value is not None for value in clocks)
    ):
        raise ValueError("descriptive mode requires all three explicit time assumptions")
    assumptions = ReactionAssumptions(*clocks) if arguments.descriptive else None
    identities = (arguments.stock_snapshot, arguments.benchmark_snapshot, *arguments.peer_snapshot)
    selected = tuple(repository.get_snapshot(identity).symbol for identity in identities)
    config = DisclosureReactionConfig(
        selected[0], selected[1], selected[2:], arguments.as_of, tuple(arguments.horizons)
    )
    refs = tuple(read_manifest(path) for path in arguments.disclosure_manifest)
    bounded = BoundedDisclosureArtifacts(artifacts)
    for ref in refs:
        source, _ = read_disclosure_evidence(ref, bounded)
        require_disclosure_ticker(source, config.symbol)
    run = run_disclosure_reaction(
        arguments.attempt_id or uuid4(),
        identities,
        refs,
        config,
        artifacts,
        repository,
        calendar=bist_calendar(),
        assumptions=assumptions,
        descriptive=arguments.descriptive,
        issuer_evidence=tuple(read_issuer_binding(values) for values in arguments.issuer_evidence),
        compare_issuer_periods=arguments.compare_issuer_periods,
        include_summary=arguments.include_summary,
    )
    report = replay_run(run.run_id, artifacts, repository)
    print(json.dumps({"run_id": str(run.run_id), "report": report}))
    return 1 if report["analytical_state"] == "ANALYSIS_UNSAFE" else 0


def read_issuer_binding(values: list[str]) -> IssuerEvidenceBinding:
    identity, issuer_ref, available_at, path = values
    with Path(path).open("rb") as stream:
        payload = stream.read(65537)
    if len(payload) > 65536:
        raise ValueError("issuer manifest size limit")
    return IssuerEvidenceBinding(
        int(identity),
        issuer_ref,
        datetime.fromisoformat(available_at),
        payload,
    )
