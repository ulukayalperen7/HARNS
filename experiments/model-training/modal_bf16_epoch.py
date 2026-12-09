"""Run the frozen one-epoch BF16 recipe with a private Modal Volume."""

import json
import os
import re
import sys
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic

import modal

HERE = Path(__file__).resolve().parent
NAME = "harns-bf16-epoch-984eedb-01"
ROOT = Path("/harns-epoch")
TIMEOUT = 9000
VOLUME = modal.Volume.from_name(NAME)
app = modal.App(NAME)
image = modal.Image.debian_slim(python_version="3.13").pip_install(
    "torch==2.13.0",
    "transformers==5.17.0",
    "peft==0.19.1",
    "accelerate==1.15.0",
    "jinja2",
)
if modal.is_local():
    for name in ("routing_trainer.py", "epoch_checkpoint.py", "modal_bf16_epoch.py"):
        image = image.add_local_file(str(HERE / name), f"/root/{name}")


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


@app.function(cpu=1, timeout=75, retries=0, volumes={str(ROOT): VOLUME})
def probe_volume():
    """Exercise a representative checkpoint write and commit on CPU only."""
    path = ROOT / "checkpoint-probe.bin"
    times = []
    for _ in range(5):
        payload = os.urandom(28 * 1024 * 1024)
        start = monotonic()
        draft = path.with_suffix(".pending")
        with draft.open("wb") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(draft, path)
        VOLUME.commit()
        times.append(monotonic() - start)
    expected = sha256(payload).hexdigest()
    VOLUME.reload()
    if digest(path) != expected:
        raise ValueError("Committed Modal Volume probe bytes differ after reload")
    path.unlink()
    VOLUME.commit()
    print(json.dumps({"checkpoint_commit_seconds": times, "verified_sha256": expected}), flush=True)


def prepare(corpus_root, pilot, preview):
    release = corpus_root / "release-final"
    manifest = json.loads((release / "manifest.json").read_bytes())
    successful = json.loads((pilot / "gpu-result.json").read_bytes())
    config = successful["config"]
    if not successful["complete_epoch"] or successful["peft_reload"] != "exact_logits":
        raise ValueError("A verified one-epoch pilot is required")
    if config["epochs"] != 1 or config["precision"] != "bf16" or config.get("initial_adapter"):
        raise ValueError("Only the pinned fresh single BF16 epoch is authorized")
    if manifest["counts_by_source_tier"] != {
        "train:synthetic": 6128,
        "train:no_evidence": 150,
        "train:synthetic_with_attributed_real_context": 4,
        "valid:synthetic": 1974,
        "valid:no_evidence": 54,
    }:
        raise ValueError("Source tiers differ from the cleared release")
    contract = json.loads((HERE / "qwen35_9b_tokenizer.json").read_bytes())
    if contract != manifest["tokenizer_contract"] or (config["base"], config["revision"]) != (
        contract["base"],
        contract["revision"],
    ):
        raise ValueError("Tokenizer and model pin differ from the validated production release")
    real_ids = set()
    for part in manifest["partitions"]:
        controls = Path(part["corpus"]).parent / "independent-inputs.json"
        for ident, spec in json.loads(controls.read_bytes()).items():
            if spec.get("real_context"):
                if spec.get("context_title") != "Federal Reserve Board":
                    raise ValueError("Unexpected real context")
                real_ids.add(ident)
    source = json.loads((corpus_root.parent / "final-context-evidence.json").read_bytes())[
        "official_press_context"
    ]["source"]
    if not any(
        isinstance(value, str)
        and re.fullmatch(
            r"https://www\.federalreserve\.gov/newsevents/pressreleases/[^/]+\.htm", value
        )
        for value in source.values()
    ):
        raise ValueError(
            "Attributed context must be a directly published Federal Reserve Board press release"
        )
    files = {}
    with TemporaryDirectory(prefix="harns-cleared-epoch-") as scratch:
        scratch = Path(scratch)
        for name, split, expected in [
            ("train.jsonl", "train", 6282),
            ("validation.jsonl", "valid", 2028),
        ]:
            original = release / name
            if digest(original) != manifest["files"][name]:
                raise ValueError("Released input digest changed")
            counts = [0, 0]
            with original.open(encoding="utf-8") as stream, (scratch / name).open("wb") as target:
                for line in stream:
                    row = json.loads(line)
                    if row["split"] != split or row["evidence_kind"] not in {
                        "synthetic",
                        "no_evidence",
                    }:
                        raise ValueError("Uncleared row or misplaced split")
                    counts[0] += 1
                    counts[1] += int(row["id"] in real_ids)
                    passed = {key: row[key] for key in ("messages", "max_new_tokens")}
                    target.write(json.dumps(passed, ensure_ascii=False).encode() + b"\n")
            if counts != [expected, 4 if split == "train" else 0]:
                raise ValueError("Release coverage differs")
            files[name] = digest(scratch / name)
        provenance = {
            "release_sha256": manifest["files"],
            "projected_sha256": files,
            "tokenizer_contract": contract,
            "config": config,
            "git_revision": "984eedb74a5abc4464a16b7e91ddf36dab51ebb5",
            "code_sha256": {
                n: digest(HERE / n)
                for n in ("routing_trainer.py", "epoch_checkpoint.py", "modal_bf16_epoch.py")
            },
            "source_scope": "HARNS-owned simulation and policy, plus four turns with "
            "attributed public-domain Federal Reserve Board context",
        }
        path = scratch / "input.json"
        path.write_text(json.dumps(provenance, indent=2), encoding="utf-8")
        if not preview:
            with VOLUME.batch_upload() as batch:
                for name in (*files, "input.json"):
                    batch.put_file(scratch / name, f"/input/{name}")
        print(
            json.dumps(
                {"manifest_sha256": digest(path), "provenance": provenance, "preview_only": preview}
            ),
            flush=True,
        )


@app.function(
    gpu="H100!",
    cpu=2,
    memory=16384,
    timeout=TIMEOUT,
    retries=0,
    max_containers=1,
    image=image,
    volumes={str(ROOT): VOLUME},
)
def train(manifest_sha256: str, invocation: str, resume: bool = False):
    sys.path.insert(0, "/root")
    import routing_trainer
    from epoch_checkpoint import EpochCheckpoint, atomic_file

    started = monotonic()
    os.environ["HF_HUB_DISABLE_IMPLICIT_TOKEN"] = "1"
    manifest = ROOT / "input/input.json"
    if digest(manifest) != manifest_sha256:
        raise ValueError("Cloud input manifest digest differs")
    provenance = json.loads(manifest.read_bytes())
    for name in ("routing_trainer.py", "epoch_checkpoint.py", "modal_bf16_epoch.py"):
        path = Path("/root") / name
        if digest(path) != provenance["code_sha256"][name]:
            raise ValueError(f"Cloud source hash differs for {name}")
    if (ROOT / "run/training.json").exists():
        raise ValueError("The final epoch already completed")
    checkpoint = EpochCheckpoint(ROOT / "run", manifest_sha256, VOLUME.commit, resume=resume)
    # A provider replay of the same initial request must fail before it can load model weights.
    latch = ROOT / "run/invocation.json"
    if not re.fullmatch(r"[a-f0-9]{32}", invocation) or (
        latch.exists() and (not resume or json.loads(latch.read_bytes())["id"] == invocation)
    ):
        raise ValueError("Duplicate invocation or invalid new launch identifier")
    record = json.dumps({"id": invocation, "resume": resume, "step": checkpoint.step}).encode()
    atomic_file(latch, lambda stream: stream.write(record))
    VOLUME.commit()
    batches = []
    for name, count in [("train.jsonl", 6282), ("validation.jsonl", 2028)]:
        path = ROOT / "input" / name
        if digest(path) != provenance["projected_sha256"][name]:
            raise ValueError(f"Cloud input bytes differ for {name}")
        examples = [json.loads(row) for row in path.read_bytes().splitlines()]
        if len(examples) != count:
            raise ValueError("Incorrect dataset count")
        batches.append(examples)
    # Keep the last committed checkpoint if the epoch cannot finish before the timeout.
    checkpoint.deadline = started + TIMEOUT - 50
    result = routing_trainer.run(*batches, provenance["config"], provenance, checkpoint=checkpoint)
    return json.dumps({"updates": result["updates"], "adapter_sha256": result["adapter_sha256"]})


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("corpus", type=Path)
    parser.add_argument("pilot", type=Path)
    parser.add_argument("--upload", action="store_true")
    args = parser.parse_args()
    prepare(args.corpus, args.pilot, not args.upload)
