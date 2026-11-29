"""Build a private Kaggle notebook embedding a validated routing corpus and its configuration.

Run `routing_report.py` first; the builder refuses a corpus with reported problems.
"""

import argparse
import base64
import hashlib
import json
import subprocess
import sys
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
CONFIG = {
    "seed": 481,
    "rank": 16,
    "alpha": 32,
    "learning_rate": 1e-4,
    "epochs": 2,
    "accumulate": 4,
    "max_tokens": 6144,
    "attention": "sdpa",
    "probe_steps": 3,
}


def rows(corpus, split):
    return [
        json.loads(line)
        for kind in ("routing", "interpretation")
        for line in (corpus / f"{kind}-{split}.jsonl").open(encoding="utf8")
    ]


def build(corpus, directory, owner, mode):
    check = subprocess.run(
        [sys.executable, str(HERE / "routing_report.py"), str(corpus)],
        capture_output=True,
        text=True,
    )
    if check.returncode != 0:
        raise SystemExit("Corpus validation failed:\n" + check.stdout[-2000:])
    manifest = (corpus / "manifest.json").read_bytes()
    provenance = {
        "corpus_manifest_sha256": hashlib.sha256(manifest).hexdigest(),
        **json.loads(manifest),
    }
    train = [{"messages": r["messages"]} for r in rows(corpus, "train")]
    valid = [{"messages": r["messages"]} for r in rows(corpus, "valid")]
    raw = json.dumps(
        dict(train=train, valid=valid, config=CONFIG, provenance=provenance, mode=mode)
    ).encode()
    blob = base64.b64encode(zlib.compress(raw)).decode()
    launch = (
        "import base64, hashlib, zlib\n"
        f"payload=zlib.decompress(base64.b64decode({blob!r}))\n"
        f"assert hashlib.sha256(payload).hexdigest()=={hashlib.sha256(raw).hexdigest()!r}\n"
        "run(**json.loads(payload))"
    )
    cells = [
        "%pip install -q transformers==5.5.4 peft==0.19.1 bitsandbytes==0.49.2",
        (HERE / "routing_trainer.py").read_text(),
        launch,
    ]
    notebook = dict(
        nbformat=4,
        nbformat_minor=5,
        metadata={
            "kernelspec": {"name": "python3", "display_name": "Python 3", "language": "python"}
        },
        cells=[
            dict(
                cell_type="code",
                id=f"routing-{i}",
                execution_count=None,
                metadata={},
                outputs=[],
                source=c.splitlines(True),
            )
            for i, c in enumerate(cells)
        ],
    )
    directory.mkdir(parents=True, exist_ok=False)
    (directory / "routing.ipynb").write_text(json.dumps(notebook))
    (directory / "kernel-metadata.json").write_text(
        json.dumps(
            dict(
                id=f"{owner}/harns-routing-qlora-{mode}",
                title=f"HARNS routing QLoRA {mode}",
                code_file="routing.ipynb",
                language="python",
                kernel_type="notebook",
                is_private=True,
                enable_gpu=True,
                enable_internet=True,
                dataset_sources=[],
                kernel_sources=[],
                competition_sources=[],
            )
        )
    )
    (directory / "payload.sha256").write_text(hashlib.sha256(raw).hexdigest() + "\n")
    print(f"{mode}: {len(train)} train / {len(valid)} valid examples -> {directory}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("corpus", type=Path)
    parser.add_argument("directory", type=Path)
    parser.add_argument("owner")
    parser.add_argument("--mode", choices=("feasibility", "train"), default="feasibility")
    args = parser.parse_args()
    build(args.corpus, args.directory, args.owner, args.mode)
