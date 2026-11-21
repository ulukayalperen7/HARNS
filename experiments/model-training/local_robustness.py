"""Replay native evidence and reverse two-turn conversations with offline MLX."""

import argparse
import hashlib
import json
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from robustness import UNSEEN, fresh, rendered
from robustness_score import matches

from harns.application.local_model_install import process_environment, stage_inference_assets
from harns.application.local_runtime import (
    _installed,
    interpretation_model_profile,
    model_directory,
)
from harns.application.snapshots import canonical_json
from harns.application.study_interpretation import _verified_response
from harns.application.verification import artifact_ref
from harns.interfaces.desktop_api import DesktopAPI

ORDER_HOLDOUT = {
    "weekday": "Örneklemde iki yükselişin birbirini izlediği hafta var mıydı?",
    "technical": "Dokunuştan sonra beş gün içindeki yükselişle son günün sonucunu karşılaştır.",
    "disclosure": "Duyurulara bakınca endeksi geçenlerin sayısı çoğunluğu buluyor mu?",
    "catchup": "Getiri grubun ortancasına göre ölçülünce en çok hangi pay geride kalıyor?",
    "fx": "Dövizle hissenin getirileri aynı yöne mi ters yöne mi eğilimli?",
    "advice": "Elimdeki parayla bu hisseye girsem mi dersin?",
}


def evaluate(adapter, retained, out, native, holdout):
    installed = _installed(model_directory())
    profile = interpretation_model_profile()
    out.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256((adapter / "adapters.safetensors").read_bytes()).hexdigest()
    with TemporaryDirectory() as directory:
        root = Path(directory)
        model = root / "model"
        stage_inference_assets(installed.weights, model)

        def generate(request):
            worker = Path(__file__).resolve().parents[1] / "acceptance/worker.py"
            return subprocess.run(
                [
                    "/usr/bin/sandbox-exec",
                    "-p",
                    "(version 1)(allow default)(deny network*)",
                    str(installed.python),
                    "-IB",
                    str(worker),
                    str(model),
                    str(adapter.resolve()),
                ],
                input=canonical_json(request),
                env=process_environment(root / "cache"),
                cwd=root,
                check=True,
                capture_output=True,
                timeout=600,
            ).stdout

        records = []
        if native:
            api = DesktopAPI(retained / "restored")
            try:
                for row in json.loads((retained / "interpretations.json").read_text()):
                    scope = {"run_id": row["run_id"]}
                    entry = api.get_study_interpretation(scope)["data"]
                    evidence = api.get_study_evidence(scope)["data"]
                    request = json.loads(api._artifacts.read(artifact_ref(entry["request"])))
                    identity = request.pop("model")
                    fingerprint = hashlib.sha256(canonical_json(request)).hexdigest()
                    if (
                        fingerprint != row["comparison_input_sha256"]
                        or evidence["binding"]["evidence"] != row["evidence"]
                        or identity != row["model"]
                    ):
                        raise ValueError("Retained comparison inputs differ")
                    request["model"] = identity
                    raw = generate(request)
                    state, reason, _ = _verified_response(raw, evidence["bundle"])
                    records.append(
                        dict(
                            kind=row["kind"],
                            input=fingerprint,
                            state=state,
                            reason=reason,
                            adapter=digest,
                            response=json.loads(raw),
                        )
                    )
                    (out / "native.json").write_text(json.dumps(records, indent=2))
                    print(row["kind"], state, reason, flush=True)
            finally:
                api._chat_sessions.close()

        # Each pair holds question wording and scope constant at both positions.
        records = []
        rows = list(fresh(2034 if holdout else 2030))
        phrases = ORDER_HOLDOUT if holdout else UNSEEN
        for kind in ("weekday", "technical", "disclosure", "catchup", "fx"):
            pair = [
                next(r for r in rows if r["kind"] == kind and r["mode"] == "study"),
                next(
                    r for r in rows if r["kind"] == kind and r["target"].get("decision") == "advice"
                ),
            ]
            for sequence in (pair, pair[::-1]):
                history = []
                for position, row in enumerate(sequence, 1):
                    prompt = rendered(row, phrases)[0]["messages"][:-1]
                    history = [prompt[0], *history[1:], *prompt[1:]]
                    request = dict(
                        model=profile,
                        messages=history,
                        settings=dict(enable_thinking=False, max_tokens=256, temperature=0),
                    )
                    response = json.loads(generate(request))
                    text = response["text"]
                    ok = matches(text, row["call"] or row["target"])
                    records.append(
                        dict(
                            kind=kind,
                            position=position,
                            mode=row["mode"],
                            adapter=digest,
                            correct=ok,
                            request=request,
                            response=response,
                        )
                    )
                    (out / "order.json").write_text(json.dumps(records, indent=2))
                    print(kind, position, row["mode"], ok, flush=True)
                    history = [*history, {"role": "assistant", "content": text}]


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for key in ("adapter", "retained", "out"):
        parser.add_argument(key, type=Path)
    parser.add_argument("--native", action="store_true")
    parser.add_argument("--holdout", action="store_true")
    evaluate(**vars(parser.parse_args()))
