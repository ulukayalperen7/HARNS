"""Validate the private manifest builder without course archives or model weights."""

import json
import tempfile
import unittest
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4
from zipfile import ZipFile

from experiments.acceptance import submission_manifest as manifest
from experiments.acceptance.export_trace import write_new


class SubmissionManifestTests(unittest.TestCase):
    def test_manifest_requires_real_files_and_receipt_matching(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            base = {
                "model_id": "example/model",
                "revision": "fixture",
                "source_url": "https://huggingface.co/example/model/tree/fixture",
            }
            with ZipFile(root / "source.zip", "w") as source:
                for name in (
                    "src/harns/interfaces/desktop_api.py",
                    "ui/desktop/route_study.py",
                    "pyproject.toml",
                ):
                    source.writestr(name, "# fixture\n")
            weights = b"fixture adapter"
            (root / "adapter.safetensors").write_bytes(weights)
            write_new(root / "adapter_config.json", {"r": 8, "lora_alpha": 16})
            profile = {
                "model_id": base["model_id"],
                "revision": base["revision"],
                "adapter_sha256": sha256(weights).hexdigest(),
                "adapter_config_sha256": sha256(
                    (root / "adapter_config.json").read_bytes()
                ).hexdigest(),
            }
            for name in ("train", "validation"):
                write_new(
                    root / f"{name}.jsonl",
                    {
                        "messages": [{"role": "assistant", "content": name}],
                    },
                )
            write_new(
                root / "training.json",
                {
                    "seed": 481,
                    "steps": 1,
                    "train_examples": 1,
                    "validation_examples": 1,
                    "base": base["model_id"],
                    "revision": base["revision"],
                    "adapter_sha256": profile["adapter_sha256"],
                },
            )
            write_new(
                root / "hyperparameters.json",
                {
                    "seed": 481,
                    "rank": 8,
                    "alpha": 16,
                    "learning_rate": "0.0001",
                    "epochs": 1,
                    "optimizer": "AdamW",
                    "quantization": "NF4",
                },
            )
            (root / "source.txt").write_bytes(b"fixture source document")
            write_new(
                root / "rag.json",
                manifest.inventory(
                    root,
                    [
                        {
                            "file": "source.txt",
                            "url": "https://example.com/document",
                            "publisher": "Example",
                            "retrieved_at": "2026-11-29T08:00:00+00:00",
                            "published_at": None,
                            "revision": None,
                        }
                    ],
                ),
            )
            archives = {}
            paths = {}
            for role, tool in manifest.SCENARIOS.items():
                run_id = uuid4()
                saved = {
                    "receipt": {"run_id": str(run_id)},
                    "complete": True,
                    "trace": {
                        "tool": tool,
                        "executed": True,
                        "answer": {"measured": "fixture"},
                        "interpretation": {"state": "verified"},
                        "analytical_state": "INVESTIGATE",
                        "model": profile,
                        "scope": {"purpose": "macro_context_only"},
                        "refusal": "fixture refusal",
                    },
                }
                archives[run_id] = saved
                paths[role] = f"{role}.json"
                write_new(root / paths[role], saved)
            spec = {
                "source": "source.zip",
                "base_model": base,
                "rag_inventory": "rag.json",
                "adapter": {
                    "weights": "adapter.safetensors",
                    "config": "adapter_config.json",
                    "inference_weights": "adapter.safetensors",
                    "inference_config": "adapter_config.json",
                },
                "traces": paths,
                "training": {
                    "train": "train.jsonl",
                    "validation": "validation.jsonl",
                    "run_config": "training.json",
                    "hyperparameters": "hyperparameters.json",
                },
            }
            with (
                patch.object(manifest, "windows_profile", return_value=profile),
                patch.object(manifest, "export", side_effect=lambda _, run_id: archives[run_id]),
            ):
                result = manifest.build(root, root, spec)
                self.assertEqual(result["inference_model"], profile)
                self.assertEqual(set(result["execution_traces"]), set(manifest.SCENARIOS))
                training_path = root / "training.json"
                training = json.loads(training_path.read_bytes())
                training["updates"] = training.pop("steps")
                training_path.write_text(json.dumps(training), encoding="utf8")
                self.assertEqual(manifest.build(root, root, spec)["inference_model"], profile)
                training["provenance"] = {
                    "supervision_sha256": {
                        "train": sha256((root / "train.jsonl").read_bytes()).hexdigest(),
                        "valid": sha256((root / "validation.jsonl").read_bytes()).hexdigest(),
                    }
                }
                training_path.write_text(json.dumps(training), encoding="utf8")
                manifest.build(root, root, spec)
                (root / "validation.jsonl").write_text(
                    '{"messages":[{"role":"assistant","content":"different"}]}\n', encoding="utf8"
                )
                with self.assertRaisesRegex(ValueError, "supervision digests"):
                    manifest.build(root, root, spec)
                training.pop("provenance")
                for invalid in (
                    training | {"steps": 2},
                    training | {"updates": True},
                    training | {"updates": 0},
                ):
                    training_path.write_text(json.dumps(invalid), encoding="utf8")
                    with self.assertRaisesRegex(ValueError, "Training configuration"):
                        manifest.build(root, root, spec)
                training_path.write_text(json.dumps(training), encoding="utf8")
                (root / "sector.json").unlink()
                with self.assertRaises(FileNotFoundError):
                    manifest.build(root, root, spec)
                write_new(root / "sector.json", next(iter(archives.values())) | {"complete": False})
                with self.assertRaisesRegex(ValueError, "match its retained workspace receipt"):
                    manifest.build(root, root, spec)
                (root / "source.txt").write_bytes(b"changed source document")
                with self.assertRaisesRegex(ValueError, "inventory differs"):
                    manifest.build(root, root, spec)
