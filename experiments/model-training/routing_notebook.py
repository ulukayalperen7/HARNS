"""Build a private Kaggle notebook from validated routing and interpretation corpora."""

import argparse
import base64
import hashlib
import json
import os
import subprocess
import sys
import zlib
from pathlib import Path

from routing_trainer import serialize_target

from harns.application.grounded_answer import MAX_TOKENS as FINAL_BUDGET
from harns.application.model_routing import SETTINGS
from harns.application.study_interpretation import INTERPRETATION_POLICIES
from harns.application.windows_study_runtime import BASE_FILES, MODEL, REVISION

HERE = Path(__file__).resolve().parent
INTERPRETATION_BUDGETS = {
    policy.conclusion: policy.settings["max_tokens"] for policy in INTERPRETATION_POLICIES.values()
}
TOKENIZER_CONTRACT = {
    "base": MODEL,
    "revision": REVISION,
    "files": {
        asset.filename: asset.digest
        for asset in BASE_FILES
        if asset.filename in {"chat_template.jinja", "tokenizer.json", "tokenizer_config.json"}
    },
}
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
    "label_weight": 1.0,
}


CONTINUATION_CONFIG = {
    **{k: v for k, v in CONFIG.items() if k not in {"rank", "alpha"}},
    "initial_adapter": {
        "repo": "efekurucay/HARNS-Qwen3.5-4B-LoRA",
        "revision": "f9e08930e45d949da685aa1d0283d23f538b4b1b",
        "sha256": "b8535453a9028d161ab8c32f7e24358fd2e00bfe4c8d532f89f47df215b3d36e",
    },
    "learning_rate": 2e-5,
    "epochs": 2,
    "label_weight": 32.0,
}


def validated_manifest(corpus):
    manifest = (corpus / "manifest.json").read_bytes()
    data = json.loads(manifest)
    paired = data.get("corpus") == "interpretation_pairs"
    report = "interpretation_report.py" if paired else "routing_report.py"
    check = subprocess.run(
        [sys.executable, str(HERE / report), str(corpus)],
        capture_output=True,
        encoding="utf-8",
        env=os.environ | {"PYTHONUTF8": "1"},
    )
    if check.returncode != 0:
        raise SystemExit(f"{report} failed for {corpus}:\n" + (check.stdout + check.stderr)[-2000:])
    return data | {"corpus_manifest_sha256": hashlib.sha256(manifest).hexdigest()}


def build(
    corpus,
    directory,
    owner,
    mode,
    overrides=None,
    *,
    interpretation_corpus=None,
    routing_continuation=False,
    course_pilot_continuation=False,
    validation_report=None,
):
    provenance = validated_manifest(corpus)
    paired = provenance.get("corpus") == "interpretation_pairs"
    continuing = course_pilot_continuation or routing_continuation
    if interpretation_corpus is not None:
        if paired or provenance.get("questions") not in {"bank", "enrolled"}:
            raise SystemExit(
                "A combined run requires a routing corpus recorded from the bank "
                "or an enrolled plan"
            )
        pairs = validated_manifest(interpretation_corpus)
        if pairs.get("corpus") != "interpretation_pairs":
            raise SystemExit("Expected an interpretation pairs corpus")
        sources = {
            "routing": (corpus, provenance),
            "interpretation": (interpretation_corpus, pairs),
        }
        provenance = {"routing": provenance, "interpretation": pairs}
        name = "combined"
    elif paired:
        sources = {"interpretation": (corpus, provenance)}
        name = "interpretation"
    elif routing_continuation:
        # Ablation arm: only routing turns, continued from the pinned course-pilot adapter.
        if provenance.get("questions") != "bank":
            raise SystemExit(
                "A routing continuation requires a corpus recorded with --questions bank"
            )
        sources = {"routing": (corpus, provenance)}
        name = "routing-continuation"
    else:
        sources = {"routing": (corpus, provenance)}
        name = "routing"
    config = (CONTINUATION_CONFIG if continuing else CONFIG) | (overrides or {})
    if not continuing and config.get("initial_adapter") is not None:
        raise SystemExit("The clean run requires a fresh adapter. Select continuation explicitly.")
    result = {}
    tokenizer_contract = TOKENIZER_CONTRACT
    if validation_report is not None:
        result = json.loads(validation_report)
        tokenizer_contract = result.get("tokenizer_contract", TOKENIZER_CONTRACT)
        if (tokenizer_contract["base"], tokenizer_contract["revision"]) != (
            config.get("base", TOKENIZER_CONTRACT["base"]),
            config.get("revision", TOKENIZER_CONTRACT["revision"]),
        ):
            raise SystemExit("Corpus tokenizer contract differs from the requested model")
        if (
            result.get("schema") != "harns.production-corpus-validation/1"
            or result.get("tokenizer_verified") is not True
            or (mode == "train" and result.get("missing_training_labels") != {})
            or any(
                result.get("corpus_manifest_sha256", {}).get(kind)
                != manifest["corpus_manifest_sha256"]
                for kind, (_, manifest) in sources.items()
            )
        ):
            raise SystemExit("Corpus verification or required training label coverage differs")
        provenance = provenance | {
            "validation_report_sha256": hashlib.sha256(validation_report).hexdigest()
        }
    if "routing" in sources and not routing_continuation:
        source, manifest = sources["routing"]
        for kind in ("reference", "final"):
            names = {f"{kind}-{split}.jsonl" for split in ("train", "valid")}
            if names & manifest["files"].keys():
                if not names <= manifest["files"].keys() or not all(
                    result.get("supplemental_counts", {}).get(f"{split}:{kind}", 0)
                    for split in ("train", "valid")
                ):
                    raise SystemExit("Grounded supervision requires two verified splits")
                sources[kind] = (source, manifest)
    if not continuing:
        name = "clean-" + name
    splits = {}
    for split in ("train", "valid"):
        examples = []
        for kind, (source, manifest) in sources.items():
            filename = f"{kind}-{split}.jsonl"
            data = (source / filename).read_bytes()
            if hashlib.sha256(data).hexdigest() != manifest.get("files", {}).get(filename):
                raise SystemExit(f"{source / filename}: file digest differs from manifest")
            rows = []
            for line in data.splitlines():
                row = json.loads(line)
                if row["kind"] != kind or row["split"] != split:
                    raise SystemExit(f"{filename}: row kind or split differs")
                if kind == "interpretation" and manifest.get("corpus") != "interpretation_pairs":
                    raise SystemExit(
                        f"{filename}: interpretation requires a validated pairs manifest"
                    )
                messages = row["messages"]
                answer = json.loads(messages[-1]["content"])
                if kind == "routing":
                    if answer.keys() == {"name", "arguments"}:
                        messages[-1]["content"] = serialize_target(answer)
                    budget = SETTINGS["max_tokens"]
                elif kind == "reference":
                    budget = 80
                elif kind == "final":
                    budget = FINAL_BUDGET
                else:
                    (conclusion,) = answer.keys() - {"measurements", "caveats"}
                    budget = INTERPRETATION_BUDGETS[conclusion]
                rows.append({"messages": messages, "max_new_tokens": budget})
            if not rows:
                raise SystemExit(f"Empty {kind} {split} split in {source}")
            print(f"{split} {kind} examples: {len(rows)}")
            examples.extend(rows)
        splits[split] = examples
    supervision = {
        split: b"".join(
            json.dumps({"messages": row["messages"]}, ensure_ascii=False).encode("utf-8") + b"\n"
            for row in examples
        )
        for split, examples in splits.items()
    }
    trainer_source = (HERE / "routing_trainer.py").read_text(encoding="utf-8")
    provenance = provenance | {
        "trainer_sha256": hashlib.sha256(trainer_source.encode()).hexdigest(),
        "tokenizer_contract": tokenizer_contract,
        "supervision_sha256": {
            split: hashlib.sha256(data).hexdigest() for split, data in supervision.items()
        },
    }
    raw = json.dumps(dict(**splits, config=config, provenance=provenance, mode=mode)).encode()
    blob = base64.b64encode(zlib.compress(raw)).decode()
    launch = (
        "import base64, hashlib, zlib\n"
        f"payload=zlib.decompress(base64.b64decode({blob!r}))\n"
        f"assert hashlib.sha256(payload).hexdigest()=={hashlib.sha256(raw).hexdigest()!r}\n"
        "run(**json.loads(payload))"
    )
    cells = [
        (
            "%pip install -q transformers==5.17.0 peft==0.19.1 accelerate==1.15.0"
            if config.get("precision") == "bf16"
            else "%pip install -q transformers==5.5.4 peft==0.19.1 bitsandbytes==0.49.2"
        ),
        trainer_source,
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
    for split, data in supervision.items():
        (directory / f"supervision-{split}.jsonl").write_bytes(data)
    (directory / f"{name}.ipynb").write_text(json.dumps(notebook))
    (directory / "kernel-metadata.json").write_text(
        json.dumps(
            dict(
                id=f"{owner}/harns-{name}-qlora-{mode}",
                title=f"HARNS {name} QLoRA {mode}",
                code_file=f"{name}.ipynb",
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
    print(f"{mode} notebook: {directory}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("corpus", type=Path)
    parser.add_argument("directory", type=Path)
    parser.add_argument("owner")
    parser.add_argument(
        "--interpretation-corpus",
        type=Path,
        help="combine this pairs corpus with routing turns from the bank corpus",
    )
    parser.add_argument(
        "--routing-continuation",
        action="store_true",
        help="train only the bank corpus routing turns from the course-pilot adapter",
    )
    parser.add_argument(
        "--course-pilot-continuation",
        action="store_true",
        help="explicitly initialize from the historical course-pilot adapter",
    )
    parser.add_argument("--mode", choices=("feasibility", "train"), default="feasibility")
    parser.add_argument(
        "--config", type=Path, help="JSON overrides for the selected training profile"
    )
    parser.add_argument("--validation-report", type=Path)
    args = parser.parse_args()
    if (
        args.mode == "train"
        and not (args.course_pilot_continuation or args.routing_continuation)
        and args.validation_report is None
    ):
        parser.error(
            "Clean training requires --validation-report from validate_production_corpus.py"
        )
    build(
        args.corpus,
        args.directory,
        args.owner,
        args.mode,
        json.loads(args.config.read_bytes()) if args.config else None,
        interpretation_corpus=args.interpretation_corpus,
        routing_continuation=args.routing_continuation,
        course_pilot_continuation=args.course_pilot_continuation,
        validation_report=args.validation_report.read_bytes() if args.validation_report else None,
    )
