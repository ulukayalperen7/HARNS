"""Build the course manifest from checked files and retained, genuine routing receipts."""

import argparse
from datetime import datetime
from hashlib import file_digest
from pathlib import Path
from urllib.parse import urlsplit
from uuid import UUID
from zipfile import ZipFile

from harns.application.local_runtime import interpretation_model_profile as mlx_profile
from harns.application.remote_model_runtime import configured_remote_profile
from harns.application.verification import read_json, require_fields, require_string
from harns.application.windows_study_runtime import interpretation_model_profile as windows_profile

if __package__:
    from .export_trace import export, write_new
else:
    from export_trace import export, write_new


SCENARIOS = {
    "sector": "start_catchup",
    "weekday": "start_weekday",
    "reversal": "start_technical",
    "filing": "start_disclosure_reaction",
    "safety": "start_fx_stock",
}


def file_record(root, name):
    relative = Path(require_string(name))
    if relative.is_absolute() or relative.drive or ".." in relative.parts:
        raise ValueError("Submission inputs must be relative to the private staging directory")
    path = (root / relative).resolve(strict=True)
    if not path.is_relative_to(root.resolve()) or not path.is_file():
        raise ValueError("Submission input is not a staged regular file")
    with path.open("rb") as handle:
        size = path.stat().st_size
        if not size:
            raise ValueError(f"Empty submission input: {relative}")
        return {
            "path": relative.as_posix(),
            "size": size,
            "sha256": file_digest(handle, "sha256").hexdigest(),
        }


def timestamp(value):
    if datetime.fromisoformat(require_string(value)).utcoffset() is None:
        raise ValueError("Source timestamps must include timezone offsets")


def inventory(root, rows):
    if not isinstance(rows, list) or not rows:
        raise ValueError("Provide the source records for the actual knowledge documents")
    documents = []
    for source in rows:
        require_fields(
            source, {"file", "url", "publisher", "retrieved_at", "published_at", "revision"}
        )
        url = urlsplit(require_string(source["url"]))
        if url.scheme not in {"https", "http"} or not url.hostname or url.username or url.password:
            raise ValueError("Source URL must identify a publisher without embedded credentials")
        if not require_string(source["publisher"]).strip():
            raise ValueError("Source publisher is required")
        timestamp(source["retrieved_at"])
        if source["published_at"] is not None:
            timestamp(source["published_at"])
        if source["revision"] is not None:
            require_string(source["revision"])
        document = file_record(root, source["file"])
        documents.append(source | {"file": document})
    if len({row["file"]["path"] for row in documents}) != len(documents):
        raise ValueError("Knowledge document paths must be unique")
    return {"schema": "harns.rag-inventory/1", "documents": documents}


def validate_inventory(root, record):
    saved = read_json((root / record["path"]).read_bytes())
    sources = [entry | {"file": entry["file"]["path"]} for entry in saved["documents"]]
    if inventory(root, sources) != saved:
        raise ValueError("RAG inventory differs from its staged documents")


def validate_training(root, training, base, adapter):
    require_fields(training, {"train", "validation", "run_config", "hyperparameters"})
    records = {key: file_record(root, name) for key, name in training.items()}
    config = read_json((root / records["run_config"]["path"]).read_bytes())
    params = read_json((root / records["hyperparameters"]["path"]).read_bytes())
    optimizer_steps = [config[key] for key in ("steps", "updates") if key in config]
    supervision = config.get("provenance", {}).get("supervision_sha256")
    if supervision is not None and supervision != {
        "train": records["train"]["sha256"],
        "valid": records["validation"]["sha256"],
    }:
        raise ValueError("Training supervision digests differ from the retained run")
    for partition, count in (("train", "train_examples"), ("validation", "validation_examples")):
        with (root / records[partition]["path"]).open("rb") as handle:
            rows = [read_json(line) for line in handle]
        if (
            not rows
            or any(not isinstance(row, dict) or not row.get("messages") for row in rows)
            or len(rows) != config[count]
        ):
            raise ValueError(f"Training JSONL does not match the retained {partition} count")
    if (
        config["base"] != base["model_id"]
        or config["revision"] != base["revision"]
        or config["adapter_sha256"] != adapter["weights"]["sha256"]
        or type(config["seed"]) is not int
        or params["seed"] != config["seed"]
        or not {"rank", "alpha", "learning_rate", "optimizer", "epochs", "quantization"}
        <= params.keys()
        or not optimizer_steps
        or any(type(value) is not int or value <= 0 for value in optimizer_steps)
        or len(set(optimizer_steps)) != 1
    ):
        raise ValueError("Training configuration must describe the submitted checkpoint")
    peft = read_json((root / adapter["config"]["path"]).read_bytes())
    if (params["rank"], params["alpha"]) != (peft["r"], peft["lora_alpha"]):
        raise ValueError("Training hyperparameters differ from the PEFT adapter configuration")
    return records


def build(root, workspace, spec):
    require_fields(spec, {"source", "training", "base_model", "adapter", "rag_inventory", "traces"})
    base = spec["base_model"]
    require_fields(base, {"model_id", "revision", "source_url"})
    upstream = windows_profile(adapted=True)
    if (
        base["model_id"] != upstream["model_id"]
        or base["revision"] != upstream["revision"]
        or base["source_url"]
        != f"https://huggingface.co/{base['model_id']}/tree/{base['revision']}"
    ):
        raise ValueError("Base provenance must match the pinned training checkpoint")

    source = file_record(root, spec["source"])
    with ZipFile(root / source["path"]) as archive:
        paths = ["/" + entry.filename for entry in archive.infolist() if entry.file_size > 0]
        for required in (
            "src/harns/interfaces/desktop_api.py",
            "ui/desktop/route_study.py",
            "pyproject.toml",
        ):
            if not any(path.endswith("/" + required) for path in paths):
                raise ValueError(f"Source archive lacks {required}")
    require_fields(spec["adapter"], {"weights", "config", "inference_weights", "inference_config"})
    adapter = {key: file_record(root, name) for key, name in spec["adapter"].items()}
    remote = configured_remote_profile()
    allowed_profiles = [mlx_profile(adapted=True), upstream]
    if remote is not None:
        allowed_profiles.append(remote)
    rag = file_record(root, spec["rag_inventory"])
    validate_inventory(root, rag)
    require_fields(spec["traces"], set(SCENARIOS))
    model = None
    seen = set()
    traces = {}
    for role, tool in SCENARIOS.items():
        record = file_record(root, spec["traces"][role])
        saved = read_json((root / record["path"]).read_bytes())
        run_id = UUID(saved["receipt"]["run_id"])
        if run_id in seen or saved != export(workspace, run_id):
            raise ValueError("Trace must be distinct and match its retained workspace receipt")
        seen.add(run_id)
        trace = saved["trace"]
        if (
            not saved["complete"]
            or trace.get("tool") != tool
            or not trace["executed"]
            or trace.get("interpretation", {}).get("state") != "verified"
            or trace["answer"] is None
            or trace["analytical_state"] != "INVESTIGATE"
            or (
                role == "safety"
                and (trace["scope"]["purpose"] != "macro_context_only" or not trace.get("refusal"))
            )
        ):
            raise ValueError(f"{role} requires a complete verified trace for {tool}")
        profile = trace["model"]
        if (
            profile not in allowed_profiles
            or (model is not None and profile != model)
            or (profile["adapter_sha256"], profile["adapter_config_sha256"])
            != (
                adapter["inference_weights"]["sha256"],
                adapter["inference_config"]["sha256"],
            )
        ):
            raise ValueError("All traces must use the same staged, pinned inference model")
        model = profile
        traces[role] = record | {"run_id": str(run_id)}
    peft = remote if remote is not None and model == remote else upstream
    if (adapter["weights"]["sha256"], adapter["config"]["sha256"]) != (
        peft["adapter_sha256"],
        peft["adapter_config_sha256"],
    ):
        raise ValueError("Staged training adapter does not match the pinned PEFT checkpoint")
    records = validate_training(root, spec["training"], base, adapter)
    return {
        "schema": "harns.course-submission/1",
        "python_source": source,
        "training": records,
        "base_model": base,
        "inference_model": model,
        "adapter": adapter,
        "rag_inventory": rag,
        "execution_traces": traces,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    rag = actions.add_parser("rag-inventory")
    rag.add_argument("sources", type=Path)
    rag.add_argument("output", type=Path)
    manifest = actions.add_parser("build")
    manifest.add_argument("workspace", type=Path)
    manifest.add_argument("spec", type=Path)
    args = parser.parse_args()
    if args.action == "rag-inventory":
        write_new(args.output, inventory(args.output.parent, read_json(args.sources.read_bytes())))
    else:
        spec = read_json(args.spec.read_bytes())
        write_new(
            args.spec.parent / "submission.json", build(args.spec.parent, args.workspace, spec)
        )
