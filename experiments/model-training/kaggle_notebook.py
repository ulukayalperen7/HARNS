"""Build a private Kaggle notebook using only frozen synthetic inputs."""

import argparse
import base64
import hashlib
import json
import sys
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "dataset-baseline"))
from audit import load_rows  # noqa: E402
from supervision import examples, export  # noqa: E402


def build(pilot, directory, owner):
    export(pilot / "dataset", pilot / "supervision")
    cases = []
    for row in load_rows(pilot / "dataset/test.jsonl"):
        turns = list(examples(row))
        cases.append(
            dict(
                id=row["id"],
                call=row["call"],
                route=turns[0]["messages"][:-1],
                answer=turns[1]["messages"][:-1] if len(turns) > 1 else None,
            )
        )
    raw = json.dumps(
        dict(
            train=load_rows(pilot / "supervision/train.jsonl"),
            valid=load_rows(pilot / "supervision/valid.jsonl"),
            cases=cases,
        )
    ).encode()
    blob = base64.b64encode(zlib.compress(raw)).decode()
    source = Path(__file__).with_name("kaggle_pilot.py").read_text()
    launch = (
        "import base64, hashlib, zlib\n"
        f"payload=zlib.decompress(base64.b64decode({blob!r}))\n"
        f"assert hashlib.sha256(payload).hexdigest()=={hashlib.sha256(raw).hexdigest()!r}\n"
        "run(**json.loads(payload))"
    )
    cells = [
        "%pip install -q transformers==5.5.4 peft==0.19.1 bitsandbytes==0.49.2",
        source,
        launch,
    ]
    nb = dict(
        nbformat=4,
        nbformat_minor=5,
        metadata={
            "kernelspec": {"name": "python3", "display_name": "Python 3", "language": "python"}
        },
        cells=[
            dict(
                cell_type="code",
                id=f"pilot-{i}",
                execution_count=None,
                metadata={},
                outputs=[],
                source=c.splitlines(True),
            )
            for i, c in enumerate(cells)
        ],
    )
    directory.mkdir(parents=True, exist_ok=False)
    (directory / "pilot.ipynb").write_text(json.dumps(nb))
    (directory / "kernel-metadata.json").write_text(
        json.dumps(
            dict(
                id=f"{owner}/harns-t14-qlora-pilot",
                title="HARNS T14 QLoRA Pilot",
                code_file="pilot.ipynb",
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


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("pilot", type=Path)
    parser.add_argument("directory", type=Path)
    parser.add_argument("owner")
    args = parser.parse_args()
    build(args.pilot, args.directory, args.owner)
