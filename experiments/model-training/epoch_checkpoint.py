"""Durable, bounded single-writer checkpoints at optimizer boundaries."""

import hashlib
import json
import os
import random
import shutil
from pathlib import Path
from tempfile import TemporaryFile

MAX_BYTES = 96 * 1024 * 1024


def atomic_file(path, writer):
    pending = path.with_suffix(path.suffix + ".pending")
    with pending.open("wb") as stream:
        writer(stream)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(pending, path)


class EpochCheckpoint:
    def __init__(self, root, identity, commit, *, resume):
        self.root = Path(root)
        self.identity = identity
        self.commit = commit
        self.root.mkdir(parents=True, exist_ok=True)
        paths = sorted(self.root.glob("state-*.bin"))
        if bool(paths) != resume:
            raise ValueError("Use a fresh checkpoint directory or request explicit resume")
        self.path = max(paths, key=lambda p: self.header(p)["step"]) if paths else None
        self.step = self.header(self.path)["step"] if self.path else -1

    def header(self, path):
        if path.stat().st_size > MAX_BYTES + 4096:
            raise ValueError("Checkpoint exceeds the storage limit")
        with path.open("rb") as stream:
            header = json.loads(stream.readline(4096))
        if (
            set(header) != {"identity", "step", "sha256"}
            or header["identity"] != self.identity
            or type(header["step"]) is not int
            or header["step"] < 0
            or path.name != f"state-{header['step'] % 2}.bin"
        ):
            raise ValueError("Checkpoint identity, step or slot does not match")
        return header

    def load(self, torch):
        if self.path is None:
            return None
        with self.path.open("rb") as stream, TemporaryFile() as payload:
            header = json.loads(stream.readline(4096))
            shutil.copyfileobj(stream, payload)
            payload.seek(0)
            if hashlib.file_digest(payload, "sha256").hexdigest() != header["sha256"]:
                raise ValueError("Checkpoint payload hash differs")
            payload.seek(0)
            state = torch.load(payload, map_location="cpu", weights_only=True)
        if state["step"] != self.step or len(state["progress"]) != self.step:
            raise ValueError("Checkpoint step and progress disagree")
        return state

    def save(self, torch, state):
        step = state["step"]
        if step != self.step + 1 or len(state["progress"]) != step:
            raise ValueError("Checkpoint must advance exactly one optimizer boundary")
        target = self.root / f"state-{step % 2}.bin"
        with TemporaryFile() as payload:
            torch.save(state, payload)
            if payload.tell() > MAX_BYTES:
                raise ValueError("Checkpoint exceeds the storage limit")
            payload.seek(0)
            digest = hashlib.file_digest(payload, "sha256").hexdigest()
            payload.seek(0)
            header = json.dumps({"identity": self.identity, "step": step, "sha256": digest})

            def write(stream):
                stream.write(header.encode() + b"\n")
                shutil.copyfileobj(payload, stream)

            atomic_file(target, write)
        progress = "".join(json.dumps(row, allow_nan=False) + "\n" for row in state["progress"])
        atomic_file(self.root / "progress.jsonl", lambda stream: stream.write(progress.encode()))
        self.commit()
        self.step, self.path = step, target


def rng_state(torch):
    return {
        "python": random.getstate(),
        "cpu": torch.get_rng_state(),
        "cuda": torch.cuda.get_rng_state_all() if torch.cuda.is_available() else [],
    }


def restore_rng(torch, state):
    random.setstate(state["python"])
    torch.set_rng_state(state["cpu"])
    if state["cuda"]:
        torch.cuda.set_rng_state_all(state["cuda"])


def restore_epoch(torch, checkpoint, model, optimizer, scheduler, load_adapter, count, accumulate):
    state = checkpoint.load(torch)
    if state is None:
        return None
    if (
        state["cursor"] != min(state["step"] * accumulate, count)
        or state["step"] > (count + accumulate - 1) // accumulate
        or sorted(state["order"]) != list(range(count))
    ):
        raise ValueError("Checkpoint cursor or sample permutation differs from this epoch")
    load_adapter(model, state["adapter"])
    optimizer.load_state_dict(state["optimizer"])
    scheduler.load_state_dict(state["scheduler"])
    restore_rng(torch, state["rng"])
    return state


def save_epoch(
    torch,
    checkpoint,
    model,
    optimizer,
    scheduler,
    adapter_state,
    *,
    step,
    cursor,
    order,
    progress,
    baseline,
):
    checkpoint.save(
        torch,
        {
            "step": step,
            "cursor": cursor,
            "order": order,
            "progress": progress,
            "baseline": baseline,
            "adapter": adapter_state(model),
            "optimizer": optimizer.state_dict(),
            "scheduler": scheduler.state_dict(),
            "rng": rng_state(torch),
        },
    )
