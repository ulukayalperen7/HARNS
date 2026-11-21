"""Atomic content-addressed storage for local tests and offline research artifacts."""

import os
import re
import tempfile
from contextlib import suppress
from hashlib import sha256
from pathlib import Path

from harns.application.snapshots import ArtifactRef


class ArtifactError(ValueError):
    """An artifact is missing, unsafe or inconsistent with its pinned identity."""


class LocalArtifacts:
    def __init__(self, root: Path, *, create: bool = True) -> None:
        self.root = root.resolve()
        if create:
            self.root.mkdir(parents=True, exist_ok=True)
        elif not self.root.is_dir():
            raise ArtifactError("artifact directory unavailable")

    def read(self, ref: ArtifactRef) -> bytes:
        if re.fullmatch(r"[0-9a-f]{64}", ref.key) is None or ref.key != ref.digest:
            raise ArtifactError("invalid artifact key")
        if type(ref.size) is not int or ref.size < 0:
            raise ArtifactError("invalid artifact size")
        path = self.root / ref.key
        try:
            if path.is_symlink():
                raise ArtifactError("artifact must not be a symlink")
            with path.open("rb") as stream:
                if os.fstat(stream.fileno()).st_size != ref.size:
                    raise ArtifactError("artifact integrity mismatch")
                payload = stream.read(ref.size + 1)
        except OSError as error:
            raise ArtifactError("artifact unavailable") from error
        if len(payload) != ref.size or sha256(payload).hexdigest() != ref.digest:
            raise ArtifactError("artifact integrity mismatch")
        return payload

    def put(self, payload: bytes) -> ArtifactRef:
        digest = sha256(payload).hexdigest()
        ref = ArtifactRef(digest, digest, len(payload))
        descriptor, temporary = tempfile.mkstemp(prefix=".upload-", dir=self.root)
        try:
            with os.fdopen(descriptor, "wb") as stream:
                stream.write(payload)
                stream.flush()
                os.fsync(stream.fileno())
            with suppress(FileExistsError):
                os.link(temporary, self.root / digest)
            if os.name == "posix":
                directory = os.open(self.root, os.O_RDONLY)
                try:
                    os.fsync(directory)
                finally:
                    os.close(directory)
            self.read(ref)
        finally:
            os.unlink(temporary)
        return ref
