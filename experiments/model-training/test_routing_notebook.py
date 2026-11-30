import json
import sys
from hashlib import sha256
from pathlib import Path
from unittest.mock import Mock, patch

import pytest

from harns.application.study_interpretation import _request

with patch.object(sys, "path", [str(Path(__file__).parent), *sys.path]):
    from interpretation_pairs import messages
    from routing_notebook import build
    from test_interpretation_pairs import weekday_fixture
    from test_routing_corpus import routing_row


@pytest.fixture
def corpora(tmp_path):
    routing = tmp_path / "routing"
    pairs = tmp_path / "pairs"
    routing.mkdir()
    (pairs / "verification").mkdir(parents=True)
    files = {}
    for split, symbol in (("train", "AKSEN"), ("valid", "ENKAI")):
        route = routing_row(f"Route {symbol}.", [symbol]) | {"split": split}
        (routing / f"routing-{split}.jsonl").write_text(json.dumps(route) + "\n")
        source = weekday_fixture(snapshot=symbol)
        request = {"model": {}, "prompt_version": "weekday-study-holdout/2"}
        question = f"Interpret {symbol}."
        row = dict(
            kind="interpretation",
            split=split,
            case=1,
            question=question,
            receipt=split,
            source_case=source["run_id"],
            counterfactual=False,
            messages=messages(source, request, question),
        )
        proof = dict(bundle=source, request=request, symbols={symbol: symbol})
        for name, item in (
            (f"interpretation-{split}.jsonl", row),
            (f"verification/{split}.jsonl", proof),
        ):
            raw = (json.dumps(item) + "\n").encode()
            (pairs / name).write_bytes(raw)
            files[name] = sha256(raw).hexdigest()
        routing_interpretation = row | {"messages": [*route["messages"][:-1], row["messages"][-1]]}
        (routing / f"interpretation-{split}.jsonl").write_text(
            json.dumps(routing_interpretation) + "\n"
        )
    (routing / "manifest.json").write_text(
        json.dumps(
            {
                "commit": "fixture",
                "outcomes": {},
                "questions": "bank",
                "files": {
                    p.name: sha256(p.read_bytes()).hexdigest() for p in routing.glob("*.jsonl")
                },
            }
        )
    )
    (pairs / "manifest.json").write_text(
        json.dumps({"corpus": "interpretation_pairs", "files": files})
    )
    return routing, pairs


def test_combined_payload_uses_routing_and_pairs_from_the_clean_base(corpora, tmp_path, capsys):
    routing, pairs = corpora
    out = tmp_path / "notebook"
    build(routing, out, "owner", "train", interpretation_corpus=pairs)
    notebook = json.loads((out / "clean-combined.ipynb").read_bytes())
    capture = Mock()
    exec("".join(notebook["cells"][-1]["source"]), {"json": json, "run": capture})
    payload = capture.call_args.kwargs
    printed = capsys.readouterr().out.splitlines()
    for split in ("train", "valid"):
        expected = []
        for kind, directory in (("routing", routing), ("interpretation", pairs)):
            row = json.loads((directory / f"{kind}-{split}.jsonl").read_bytes())
            if kind == "routing":
                target = row["messages"][-1]
                assert target["content"].startswith('{"arguments":')
                target["content"] = (
                    '{"name":"start_weekday","arguments":{"attempt_id":"a",'
                    '"request":{"snapshot_id":"sample"}}}'
                )
            expected.append({"messages": row["messages"], "max_new_tokens": 2048})
            assert f"{split} {kind} examples: 1" in printed
            manifest = (directory / "manifest.json").read_bytes()
            assert (
                payload["provenance"][kind]["corpus_manifest_sha256"]
                == sha256(manifest).hexdigest()
            )
        assert payload[split] == expected
        supervision = (out / f"supervision-{split}.jsonl").read_bytes()
        assert payload["provenance"]["supervision_sha256"][split] == sha256(supervision).hexdigest()
    config = payload["config"]
    assert [
        config[k] for k in ("label_weight", "learning_rate", "epochs", "seed", "attention")
    ] == [1, 1e-4, 2, 481, "sdpa"]
    assert "initial_adapter" not in config


def test_clean_builder_refuses_unapproved_initial_adapter(corpora, tmp_path):
    routing, _ = corpora
    with pytest.raises(SystemExit, match="requires a fresh adapter"):
        build(
            routing,
            tmp_path / "notebook",
            "owner",
            "train",
            overrides={"initial_adapter": {"repo": "some/adapter"}},
        )


@pytest.mark.parametrize("failing", ["routing", "interpretation"])
def test_combined_payload_refuses_either_failing_report(corpora, tmp_path, failing):
    routing, pairs = corpora
    if failing == "routing":
        path = routing / "routing-train.jsonl"
        path.write_bytes(path.read_bytes() * 2)
    else:
        path = pairs / "verification/valid.jsonl"
        path.write_bytes(b" " + path.read_bytes())
    out = tmp_path / "notebook"
    with pytest.raises(SystemExit, match=f"{failing}_report.py failed"):
        build(routing, out, "owner", "train", interpretation_corpus=pairs)
    assert not out.exists()


@pytest.mark.parametrize("split", ["train", "valid"])
def test_rejects_substitution_of_an_in_menu_distractor(corpora, tmp_path, split):
    routing, pairs = corpora
    path = routing / f"routing-{split}.jsonl"
    row = json.loads(path.read_bytes())
    target = row["messages"][-1]
    menu = json.loads(row["messages"][1]["content"])["available_inputs"]
    assert json.loads(target["content"]) == menu[1] and menu[1]["name"] == "start_weekday"
    target["content"] = json.dumps(menu[0], separators=(",", ":"), sort_keys=True)
    path.write_text(json.dumps(row) + "\n")
    out = tmp_path / "notebook"
    with pytest.raises(SystemExit, match=rf"{path.name}: file digest differs"):
        build(routing, out, "owner", "train", interpretation_corpus=pairs)
    assert not out.exists()


@pytest.mark.parametrize("paired", [False, True])
def test_split_bytes_are_checked_after_the_report(corpora, tmp_path, paired):
    routing, pairs = corpora
    corpus = pairs if paired else routing
    path = corpus / ("interpretation-valid.jsonl" if paired else "routing-train.jsonl")

    def replace_split(*args, **kwargs):
        path.write_bytes(path.read_bytes() + b" ")
        return Mock(returncode=0)

    with (
        patch("routing_notebook.subprocess.run", side_effect=replace_split),
        pytest.raises(SystemExit, match=rf"{path.name}: file digest differs"),
    ):
        build(corpus, tmp_path / "notebook", "owner", "train")


def test_payload_uses_same_bytes_that_passed_the_digest_check(corpora, tmp_path, monkeypatch):
    routing, _ = corpora
    path = routing / "routing-train.jsonl"
    read_bytes = Path.read_bytes

    def read_then_replace(file):
        data = read_bytes(file)
        if file == path:
            file.write_bytes(b"invalid JSON\n")
        return data

    monkeypatch.setattr(Path, "read_bytes", read_then_replace)
    out = tmp_path / "notebook"
    build(routing, out, "owner", "train", routing_continuation=True)
    notebook = json.loads((out / "routing-continuation.ipynb").read_bytes())
    capture = Mock()
    exec("".join(notebook["cells"][-1]["source"]), {"json": json, "run": capture})
    messages = capture.call_args.kwargs["train"][0]["messages"]
    assert json.loads(messages[-1]["content"])["name"] == "start_weekday"


@pytest.mark.parametrize("split", ["train", "valid"])
def test_clean_routing_omits_unpaired_stale_interpretation(corpora, tmp_path, split):
    routing, pairs = corpora
    manifest = json.loads((routing / "manifest.json").read_bytes())
    for part in ("train", "valid"):
        path = routing / f"interpretation-{part}.jsonl"
        data = b""
        if part == split:
            row = json.loads((pairs / path.name).read_bytes())
            proof = json.loads((pairs / f"verification/{part}.jsonl").read_bytes())
            stale = _request(
                proof["bundle"],
                {},
                {},
                prompt_version="weekday-study-holdout/1",
                question=row["question"],
            )
            row["messages"][:-1] = json.loads(stale)["messages"]
            data = (json.dumps(row) + "\n").encode()
        path.write_bytes(data)
        manifest["files"][path.name] = sha256(data).hexdigest()
    (routing / "manifest.json").write_text(json.dumps(manifest))
    out = tmp_path / "notebook"
    build(routing, out, "owner", "train")
    notebook = json.loads((out / "clean-routing.ipynb").read_bytes())
    capture = Mock()
    exec("".join(notebook["cells"][-1]["source"]), {"json": json, "run": capture})
    assert len(capture.call_args.kwargs[split]) == 1
    assert "name" in json.loads(capture.call_args.kwargs[split][0]["messages"][-1]["content"])
