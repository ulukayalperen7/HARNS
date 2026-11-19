"""Corrupt retained objects must not bypass caller read budgets."""

import io
from dataclasses import replace
from pathlib import Path

import pytest

from harns.storage.artifacts import ArtifactError, LocalArtifacts


def test_oversized_corrupt_object_is_rejected_without_unbounded_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = LocalArtifacts(tmp_path)
    ref = store.put(b"record")
    target = tmp_path / ref.key
    target.write_bytes(b"corrupt" * 10000)

    class ReadBudget(io.BufferedReader):
        def read(self, size: int | None = -1) -> bytes:
            if size is None or not 0 <= size <= ref.size + 1:
                raise AssertionError("artifact read exceeded declared byte budget")
            return super().read(size)

    def open_budgeted(path: Path, mode: str = "r", *args: object, **kwargs: object) -> ReadBudget:
        assert path == target and mode == "rb"
        return ReadBudget(io.FileIO(path, mode))

    monkeypatch.setattr(Path, "open", open_budgeted)
    with pytest.raises(ArtifactError, match="integrity"):
        store.read(ref)


@pytest.mark.parametrize("size", [-1, True, 1.5, "6", 10**100])
def test_invalid_artifact_size_is_a_controlled_failure(tmp_path: Path, size: object) -> None:
    store = LocalArtifacts(tmp_path)
    ref = store.put(b"record")
    with pytest.raises(ArtifactError):
        store.read(replace(ref, size=size))  # type: ignore[arg-type]
