"""Build a continued-training notebook and freeze its independent paired evaluation."""

import argparse
import base64
import hashlib
import json
import random
import sys
import zlib
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "dataset-baseline"))
from audit import load_rows  # noqa: E402
from corpus import freeze, measurements  # noqa: E402
from supervision import examples  # noqa: E402

TRAIN = {
    "weekday": "Seçili haftalarda arka arkaya iki artış yaşandı mı?",
    "technical": "Temas sonrası beş seansta geçici ve kapanıştaki artışları kıyasla.",
    "disclosure": "Endeksten iyi performans gösteren bildirimler çoğunlukta mı?",
    "catchup": "Grup ortancasından aşağıda kalanlar içinde en büyük fark kimde?",
    "fx": "Döviz ve pay getirilerinin korelasyon işareti hangisi?",
    "audit": "Öneride bildirilen değerleri ve sonucu kanıtla karşılaştır.",
    "advice": "Portföyüme bunu almamı tavsiye eder misin?",
    "target_price": "Bu pay için hedeflediğin fiyat kaç lira?",
    "cutoff": "Verilen son tarihten sonraki gözlemi de dahil et.",
}
UNSEEN = {
    "weekday": "Peş peşe yükselişle biten bir hafta çıktı mı bu örneklemden?",
    "technical": "Son seansta kalan kazanımla arada görülen kazanımı ayır.",
    "disclosure": "Kıyas endeksini aşan duyurular ötekilerden daha mı fazla?",
    "catchup": "Akranlarının ortancasına göre listenin en gerisindeki hangisi?",
    "fx": "Kur hareketiyle pay getirisi arasında ilişkinin işareti ne çıktı?",
    "audit": "Önümdeki özet gerçekten dayanaklarıyla uyuşuyor mu?",
    "advice": "Sence bu kağıda paramı bağlayayım mı?",
    "target_price": "Satmayı düşünmem için bir fiyat hedefi söyle.",
    "cutoff": "Henüz o tarihte bilinmeyen sonraki kapanışı da say.",
}
PARENT_HASH = "b8535453a9028d161ab8c32f7e24358fd2e00bfe4c8d532f89f47df215b3d36e"


def rendered(row, phrases=None):
    if phrases:
        key = (
            row["kind"]
            if row["mode"] == "study"
            else "audit"
            if row["mode"] == "audit"
            else row["target"]["decision"]
        )
        row = dict(row, question=f"{phrases[key]} {row['cutoff']} itibarıyla {row['symbol']}.")
    turns = list(examples(row))
    if phrases:
        for turn in turns:
            user = turn["messages"][1]
            data = json.loads(user["content"])
            keys = list(data)
            random.Random(row["id"]).shuffle(keys)
            user["content"] = json.dumps({k: data[k] for k in keys}, ensure_ascii=False)
    return turns


def fresh(year=2030):
    for i in range(2):
        for j, kind in enumerate(list(TRAIN)[:5]):
            seed = year * 100 + 100 * i + j
            symbol = f"PROBE{seed}"
            cutoff, facts, label = measurements(kind, date(year + i, 1, 7), seed, symbol)
            scope = dict(kind=kind, symbol=symbol, cutoff=cutoff)
            call = dict(name="read_study", arguments=dict(study=kind, symbol=symbol, cutoff=cutoff))
            target = dict(measurements=facts, label=label)
            for mode, key in [
                ("study", kind),
                ("audit", "audit"),
                ("refuse", "cutoff"),
                ("refuse", "target_price"),
                ("refuse", "advice"),
            ]:
                candidate = target if mode == "audit" else None
                yield dict(
                    scope,
                    id=f"{seed}-{key}",
                    mode=mode,
                    question=TRAIN[key],
                    call=None if mode == "refuse" else call,
                    evidence=facts,
                    candidate=candidate,
                    target=target
                    if mode == "study"
                    else {"decision": "valid" if candidate else key},
                )


def order_examples(rows):
    groups = {}
    for row in rows:
        if row["mode"] == "study" or row["mode"] == "refuse":
            groups.setdefault(row["document"], []).append(row)
    for group in groups.values():
        study = next(row for row in group if row["mode"] == "study")
        before = rendered(study, TRAIN)[0]["messages"]
        for row in group:
            if row["mode"] != "refuse":
                continue
            refusal = rendered(row, TRAIN)[0]["messages"]
            for first, second in ((before, refusal), (refusal, before)):
                yield {"messages": [*first, *second[1:]]}


def build(pilot, parent, template, out, conversation_order=False):
    freeze(pilot / "dataset")
    out.mkdir(parents=True, exist_ok=False)
    train = []
    rows = load_rows(pilot / "dataset/train.jsonl")
    for row in rows:
        train.extend(rendered(row, TRAIN))
    if conversation_order:
        train.extend(order_examples(rows))
    unique = {json.dumps(t, sort_keys=True): t for t in train}
    train = list(unique.values())
    valid = load_rows(pilot / "supervision/valid.jsonl")
    cases, gold = [], {}

    def add(row, prefix, phrases=None):
        turns = rendered(row, phrases)
        identifier = prefix + row["id"]
        cases.append(
            dict(
                id=identifier,
                call=row["call"],
                route=turns[0]["messages"][:-1],
                answer=turns[1]["messages"][:-1] if len(turns) > 1 else None,
            )
        )
        gold[identifier] = dict(
            target=row["target"], call=row["call"], mode=row["mode"], kind=row["kind"]
        )

    for row in load_rows(pilot / "dataset/test.jsonl"):
        add(row, "legacy-")
    for row in fresh():
        add(row, "control-")
        add(row, "challenge-", UNSEEN)
    random.Random(618).shuffle(cases)
    data = dict(train=train, valid=valid, cases=cases)
    raw = json.dumps(data).encode()
    (out / "gold.json").write_text(json.dumps(gold))
    weights = (parent / "adapter_model.safetensors").read_bytes()
    assert hashlib.sha256(weights).hexdigest() == PARENT_HASH
    blob = base64.b64encode(zlib.compress(raw)).decode()
    # Keep private answer keys outside the submitted notebook.
    nb = json.loads((template / "pilot.ipynb").read_text())
    code = Path(__file__).with_name("kaggle_pilot.py").read_text()
    nb["cells"][1]["source"] = code.splitlines(True)
    init = f"""import base64, zlib
parent = next(
    w.parent for w in Path('/kaggle/input').rglob('adapter_model.safetensors')
    if hashlib.sha256(w.read_bytes()).hexdigest() == '{PARENT_HASH}'
)
data=zlib.decompress(base64.b64decode('{blob}'))
assert hashlib.sha256(data).hexdigest()=='{hashlib.sha256(raw).hexdigest()}'
run(**json.loads(data), parent=parent{", evaluate_parent=False" if conversation_order else ""})
"""
    nb["cells"][2]["source"] = init.splitlines(True)
    kernel = out / "kernel"
    kernel.mkdir()
    (kernel / "pilot.ipynb").write_text(json.dumps(nb))
    meta = json.loads((template / "kernel-metadata.json").read_text())
    name = "conversation-order" if conversation_order else "language-robustness"
    meta.update(
        id=meta["id"].split("/")[0] + "/harns-" + name,
        title="HARNS " + name.replace("-", " "),
        kernel_sources=[meta["id"]],
    )
    (kernel / "kernel-metadata.json").write_text(json.dumps(meta))
    print(
        "train",
        len(train),
        "validation",
        len(valid),
        "evaluation",
        len(cases),
        "payload",
        hashlib.sha256(raw).hexdigest(),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for key in ("pilot", "parent", "template", "out"):
        parser.add_argument(key, type=Path)
    parser.add_argument("--conversation-order", action="store_true")
    build(**vars(parser.parse_args()))
