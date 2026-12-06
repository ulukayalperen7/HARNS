"""Strict retained-evidence boundaries and read-only publication verification."""

import json
import re
from decimal import Decimal, DecimalException
from hashlib import sha256

from harns.application.snapshots import ArtifactRef, ArtifactStore


def require_fields(value: object, keys: set[str]) -> dict[str, object]:
    if not isinstance(value, dict) or set(value) != keys:
        raise ValueError("evidence fields differ from the supported schema")
    return {key: value[key] for key in keys}


def require_string(value: object) -> str:
    if not isinstance(value, str):
        raise ValueError("evidence requires a string")
    return value


def require_decimal(value: object) -> Decimal:
    try:
        result = Decimal(require_string(value))
    except DecimalException as error:
        raise ValueError("evidence requires a finite decimal string") from error
    if not result.is_finite():
        raise ValueError("evidence requires a finite decimal string")
    return result


def retain_verified(payload: bytes, artifacts: ArtifactStore) -> ArtifactRef:
    """Validate a storage port's reference and exact persisted bytes."""
    ref = artifacts.put(payload)
    digest = sha256(payload).hexdigest()
    if (
        ref.key != digest
        or ref.digest != digest
        or type(ref.size) is not int
        or ref.size != len(payload)
        or artifacts.read(ref) != payload
    ):
        raise ValueError("artifact integrity mismatch")
    return ref


def _unique(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def _constant(value: str) -> object:
    raise ValueError("nonstandard JSON constant")


def artifact_ref(value: object, *, allow_empty: bool = False) -> ArtifactRef:
    fields = require_fields(value, {"key", "digest", "size"})
    key = require_string(fields["key"])
    size = fields["size"]
    if (
        re.fullmatch(r"[0-9a-f]{64}", key) is None
        or fields["digest"] != key
        or type(size) is not int
        or size < (0 if allow_empty else 1)
    ):
        raise ValueError("invalid artifact reference")
    return ArtifactRef(key, key, size)


class RetainedArtifacts:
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


def read_json(payload: bytes, *, exact_numbers: bool = False) -> object:
    try:
        return json.loads(
            payload.decode("utf-8"),
            object_pairs_hook=_unique,
            parse_constant=_constant,
            parse_float=Decimal if exact_numbers else None,
        )
    except RecursionError as error:
        raise ValueError("evidence JSON nesting limit") from error
    except DecimalException as error:
        raise ValueError("invalid exact JSON number") from error
