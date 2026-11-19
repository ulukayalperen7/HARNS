"""Bounded local source text composition; approval and facts remain unverified."""

import argparse
import json
from datetime import UTC, datetime

from harns.application.context import import_context
from harns.data.transcripts import MAX_CONTEXT_BYTES
from harns.domain.context import ContextSource
from harns.storage.artifacts import LocalArtifacts


def run_import(arguments: argparse.Namespace) -> int:
    try:
        with arguments.input.open("rb") as source:
            payload = source.read(MAX_CONTEXT_BYTES + 1)
        metadata = ContextSource(
            arguments.source_url,
            arguments.kind,
            arguments.title,
            arguments.published_at,
            arguments.speaker,
            arguments.channel,
            arguments.media_duration_seconds,
        )
        result = import_context(
            payload,
            metadata,
            arguments.retrieved_at or datetime.now(UTC),
            LocalArtifacts(arguments.artifacts),
        )
        print(json.dumps(result.to_dict()))
        return 0
    except (ValueError, OSError) as error:
        print(json.dumps({"error": "context_import_failed", "category": type(error).__name__}))
        return 2
