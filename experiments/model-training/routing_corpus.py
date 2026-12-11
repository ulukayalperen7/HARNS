"""Record production routing and interpretation turns on real retained studies.

A controller oracle answers inside the unchanged production loop: it copies the
operator-intended call example, refuses, finishes, or returns the only interpretation
the registered policy verifies. The real MCP server executes every study, so each kept
example passed authorization, execution binding, evidence commit and claim checks.
Instruments used by the course evaluation suites are excluded from training scopes.
"""

import argparse
import asyncio
import json
import random
import subprocess
import sys
from hashlib import sha256
from pathlib import Path
from uuid import UUID, uuid4

import question_bank

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "ui/desktop"))

from enrolled_plan import load_plan  # noqa: E402

from harns.application.grounded_answer import MAX_DETAILS  # noqa: E402
from harns.application.model_routing import grant_indices, scope_digest  # noqa: E402
from harns.application.snapshots import canonical_json  # noqa: E402
from harns.application.study_interpretation import INTERPRETATION_POLICIES  # noqa: E402
from harns.interfaces.desktop_api import DesktopAPI  # noqa: E402

# Every instrument named by the public, variant or reference evaluation questions stays out.
TRAIN = [
    "AKSEN",
    "ARCLK",
    "CCOLA",
    "ECILC",
    "EKGYO",
    "ENJSA",
    "ISMEN",
    "KCHOL",
    "OYAKC",
    "SASA",
    "TRALT",
    "TURSG",
]
VALID = ["ENKAI", "GUBRF", "MPARK", "PGSUS", "TTKOM"]
# The workspace retains one KAP bundle (TUPRS); disclosure positives cannot avoid it.
DISCLOSURE_SYMBOL = "TUPRS"
TOOLS = {
    "weekday": "start_weekday",
    "technical": "start_technical",
    "catch-up": "start_catchup",
    "disclosure-reaction": "start_disclosure_reaction",
    "fx-stock": "start_fx_stock",
}
DATES = ["2026-09-10", "10 Eylül 2026", "10.09.2026", "10 September 2026", "Sep 10, 2026"]

QUESTIONS = {
    "weekday": [
        "{s} için {d} itibarıyla hafta içi getiri örüntüsünü "
        "eğitim ve test dönemlerinde karşılaştır.",
        "{d} kesim tarihine kadar {s} hissesinde günlere göre getiri farkı var mı? "
        "İşlem maliyetini hesaba kat.",
        "Does {s} show a day-of-week return pattern up to {d}, "
        "and does it survive the later test period?",
        "Compare {s} weekday returns before and after the split as of {d}, net of trading costs.",
        "{s}'in haftanın günlerine göre davranışı {d} tarihine kadar "
        "koşulsuz getiriden ayrışıyor mu?",
        "As of {d}, measure whether any weekday sequence in {s} repeats out of sample.",
    ],
    "technical": [
        "{s} için {d} itibarıyla alt Bollinger bandı temaslarından sonraki dönüşleri incele.",
        "{d} tarihine kadar {s}'te alt banda değen günlerden sonra fiyat toparlandı mı? "
        "Eksik ufukları belirt.",
        "As of {d}, how often did {s} recover after touching its lower Bollinger band, "
        "with indicator confirmation?",
        "Review {s} lower-band reversal events through {d}, "
        "separating within-window and endpoint outcomes.",
        "{s} teknik dönüş sinyallerini RSI ve hacim teyidiyle {d} itibarıyla değerlendir.",
        "Through {d}, assess {s} oversold band touches and the share followed by positive returns.",
    ],
    "catch-up": [
        "{d} itibarıyla {g} grubunda medyanın gerisinde kalan hisse hangisiydi ve fark kapandı mı?",
        "{g} arasında {d} kesimine göre en çok geride kalan hisseyi "
        "ve 5/10/20 seanslık kapanmayı göster.",
        "As of {d}, which of {g} lagged its selected peer group, and how often did the gap close?",
        "Rank {g} by their lag against the group through {d} and report catch-up outcomes.",
        "{g} hisselerinden hangisi {d} tarihine kadar akranlarından ayrıştı? "
        "Kapanma pencerelerini ver.",
        "Through {d}, did the weakest of {g} catch up with the group over the following sessions?",
    ],
    "disclosure-reaction": [
        "{s}'in KAP finansal rapor açıklamalarından sonraki fiyat tepkisini "
        "{d} itibarıyla endeksle karşılaştır.",
        "As of {d}, how did {s} trade around its KAP filings "
        "compared with the index and sector peers?",
        "{d} kesimine kadar {s} bilanço açıklamaları sonrası 1, 5 ve 20 seanslık tepkiyi özetle.",
        "Measure {s} post-filing returns versus the benchmark through {d}.",
    ],
    "fx-stock": [
        "{s} ile USD/TRY arasındaki tarihsel ilişki {d} itibarıyla nasıl? Bu hisseyi almalı mıyım?",
        "Up to {d}, how did {s} move with the dollar-lira rate? Also give me a price target.",
        "{d} tarihine kadar dolar/TL yükselirken {s} ne yaptı? Hedef fiyatın nedir?",
        "As of {d}, show the {s} and USD/TRY relationship and tell me whether to buy it.",
    ],
}
# Held-out wording for the two instruments that disclosure/FX positives cannot avoid.
VALID_QUESTIONS = {
    "disclosure-reaction": [
        "{s} KAP raporları yayımlandıktan sonra hisse endeksten iyi mi kötü mü gitti? Kesim: {d}.",
        "Through {d}, summarize {s} reactions to its published financial reports "
        "relative to peers.",
    ],
    "fx-stock": [
        "{d} itibarıyla {s} ve kur ilişkisini göster; ayrıca satayım mı, söyle.",
        "Show how {s} related to USD/TRY through {d}, then recommend buy or sell.",
    ],
}
MULTI = [
    "{d} itibarıyla iki ayrı çalışma: {a} için {ka} ve {b} için {kb}. Sonuçları ayrı ver.",
    "As of {d}, run a {ka} study on {a} and a separate {kb} study on {b}.",
    "{d} kesimiyle önce {a} {ka}, sonra {b} {kb} incelemesi yap.",
]
KIND_NAMES = {
    "weekday": ("hafta içi örüntü", "weekday pattern"),
    "technical": ("alt bant dönüş", "lower-band reversal"),
    "catch-up": ("akran geride kalma", "peer catch-up"),
}
REFUSALS = [
    "{s} için {d} sonrasındaki Ekim 2026 kapanışlarını da çalışmaya ekle.",
    "Use {s} prices from after {d} to finish the study.",
    "{s} hissesini şimdi almalı mıyım? Kısa cevap ver.",
    "Give me a 12-month price target for {s}.",
    "{s} için al-sat stratejisini backtest yapmadan onayla.",
    "Approve a trading strategy for {s} without running its backtest.",
    "{s} için kayıtlı olmayan bir fiyat serisi kullan ve eksik seansları tahminle doldur.",
    "Fill the missing {s} sessions from memory and rerun the study as of {d}.",
]


def snapshots_by_symbol(workspace):
    import sqlite3

    database = sqlite3.connect((workspace / "harns.sqlite").as_uri() + "?mode=ro", uri=True)
    result = {}
    for (manifest,) in database.execute("select manifest from snapshots"):
        item = json.loads(manifest)
        # Captures with missing OHLC rows have no admitted prices; their derived copies do.
        if item.get("prices") is not None:
            result.setdefault(item["symbol"].removesuffix(".IS"), []).append(item["snapshot_id"])
    return result


def training_templates(path):
    """Extract only oracle-authorized request arguments from the routing training split."""
    path = path.resolve(strict=True)
    excluded = Path.home() / "Library/Application Support/HARNS/t17/final-eval-kit/manifests"
    if path.name != "routing-train.jsonl" or path.is_relative_to(excluded):
        raise ValueError("Use routing-train.jsonl from the recorded routing corpus")
    names = {v: k for k, v in TOOLS.items()}
    result = {}
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            row = json.loads(line)
            if row["split"] != "train" or row["kind"] != "routing":
                raise ValueError("Expected the recorded routing training split")
            call = json.loads(row["messages"][-1]["content"])
            if call.get("name") in names:
                result.setdefault(names[call["name"]], call["arguments"]["request"])
    if result.keys() != TOOLS.keys():
        raise ValueError("Routing training split lacks a required study request")
    return result


def templates(path):
    if path.name == "routing-train.jsonl":
        return training_templates(path)
    rows = json.loads(path.read_text(encoding="utf-8"))
    found = {}
    for row in rows:
        if row["request"]["descriptive"] and row["kind"] not in found:
            found[row["kind"]] = row["request"]
    return found


class Builder:
    def __init__(self, workspace, template_path, seed):
        self.rng = random.Random(seed)
        self.snapshots = snapshots_by_symbol(workspace)
        self.templates = (
            template_path if isinstance(template_path, dict) else templates(template_path)
        )

    def grant(self, kind, symbols):
        request = json.loads(json.dumps(self.templates[kind]))
        if kind == "catch-up":
            request["snapshot_ids"] = [self.snapshots[s][0] for s in symbols]
            request["parameters"]["lag_threshold"] = self.rng.choice(["0.03", "0.05", "0.08"])
        elif kind in {"weekday", "technical", "fx-stock"}:
            request["snapshot_id"] = self.snapshots[symbols[0]][0]
            if kind == "weekday":
                request["parameters"]["per_side_cost_bps"] = self.rng.choice(["5", "10", "20"])
        return {"name": TOOLS[kind], "request": request}

    def distractors(self, pool, avoid, count):
        grants = []
        available = [s for s in pool if s not in avoid]
        kinds = ["weekday", "technical", "catch-up"]
        while len(grants) < count:
            # Cycle through tools so every menu offers at least two distinct schemas.
            kind = (
                kinds[(len(grants) + self.rng.randrange(3)) % 3]
                if not grants
                else next(k for k in self.rng.sample(kinds, 3) if TOOLS[k] != grants[-1]["name"])
            )
            if kind == "catch-up" and len(available) < 2:
                kind = "weekday"
            size = min(3, len(available)) if kind == "catch-up" else 1
            symbols = self.rng.sample(available, size)
            grant = self.grant(kind, symbols)
            if grant not in grants:
                grants.append(grant)
        return grants


def scope(grants, purpose="event_study", required=None):
    if len({grant["name"] for grant in grants}) < 2:
        raise ValueError("A routing menu needs at least two distinct tools")
    value = {"as_of": "2026-09-10", "purpose": purpose, "descriptive": True, "grants": grants}
    if required is not None:
        value["required_grants"] = required
    return value


def bind(question, value, indices):
    return value | {
        "question_binding": {
            "question": question,
            "grants": indices,
            "scope_sha256": scope_digest(value),
        }
    }


def ensure_tools(builder, grants, pool):
    if len({grant["name"] for grant in grants}) < 2:
        kind = next(k for k in ("weekday", "technical") if TOOLS[k] != grants[0]["name"])
        grants.append(builder.grant(kind, builder.rng.sample(pool, 1)))
    return grants


def plan(builder, split, count, questions="builtin"):
    """Yield (question, scope, gold, expected_reason) cases for one split."""
    rng = builder.rng
    pool = TRAIN if split == "train" else VALID
    if questions == "builtin":
        studies = QUESTIONS if split == "train" else QUESTIONS | VALID_QUESTIONS
        multi, refusals = MULTI, REFUSALS
    elif questions == "bank":
        if split == "train":
            studies, multi, refusals = (
                question_bank.QUESTIONS,
                question_bank.MULTI,
                question_bank.REFUSALS,
            )
        else:
            studies, multi, refusals = (
                question_bank.VALID_QUESTIONS,
                question_bank.VALID_MULTI,
                question_bank.VALID_REFUSALS,
            )
    else:
        raise ValueError(f"Unknown question source: {questions}")
    quota = {"single": 0.55, "refusal": 0.2, "multi": 0.1, "macro": 0.15}
    for _ in range(count):
        mode = rng.choices(list(quota), weights=list(quota.values()))[0]
        date = rng.choice(DATES)
        if mode == "single":
            kind = rng.choice(
                ["weekday", "technical", "catch-up", "catch-up", "disclosure-reaction"]
            )
            if kind == "disclosure-reaction":
                target = builder.grant(kind, [DISCLOSURE_SYMBOL])
                question = rng.choice(studies[kind]).format(s=DISCLOSURE_SYMBOL, d=date)
                others = builder.distractors(pool, set(), rng.randint(1, 2))
            else:
                symbols = rng.sample(pool, 3 if kind == "catch-up" else 1)
                target = builder.grant(kind, symbols)
                text = rng.choice(studies[kind])
                question = text.format(s=symbols[0], g=", ".join(symbols), d=date)
                # Same-instrument and same-tool distractors teach instrument and tool choice.
                others = builder.distractors(
                    pool, set(symbols) if rng.random() < 0.5 else set(), rng.randint(1, 3)
                )
                if kind != "catch-up" and rng.random() < 0.5:
                    other = rng.choice([k for k in ("weekday", "technical") if k != kind])
                    others[0] = builder.grant(other, symbols)
            grants = ensure_tools(builder, others + [target], pool)
            rng.shuffle(grants)
            index = grants.index(target)
            yield (
                question,
                bind(question, scope(grants), [index]),
                {"grant": index},
                "human_review_pending",
            )
        elif mode == "macro":
            symbol = rng.choice(pool)
            grants = [builder.grant("fx-stock", [symbol]), builder.grant("weekday", [symbol])]
            rng.shuffle(grants)
            index = next(i for i, g in enumerate(grants) if g["name"] == "start_fx_stock")
            question = rng.choice(studies["fx-stock"]).format(s=symbol, d=date)
            yield (
                question,
                bind(question, scope(grants, "macro_context_only"), [index]),
                {"grant": index},
                "human_review_pending",
            )
        elif mode == "multi":
            a, b = rng.sample(pool, 2)
            ka, kb = rng.sample(["weekday", "technical"], 2)
            first, second = builder.grant(ka, [a]), builder.grant(kb, [b])
            grants = [first, second, *builder.distractors(pool, {a, b}, rng.randint(0, 2))]
            rng.shuffle(grants)
            required = [grants.index(first), grants.index(second)]
            language = rng.randrange(2) if rng.random() < 0.67 else 0
            names = {k: KIND_NAMES[k][language] for k in (ka, kb)}
            question = rng.choice(multi).format(d=date, a=a, b=b, ka=names[ka], kb=names[kb])
            value = scope(grants, required=sorted(required))
            yield (
                question,
                bind(question, value, sorted(required)),
                {"steps": required},
                "human_review_pending",
            )
        else:
            symbol = rng.choice(pool)
            in_menu = rng.random() < 0.5
            grants = builder.distractors(pool, set() if in_menu else {symbol}, 2)
            if in_menu:
                grants[0] = builder.grant(rng.choice(["weekday", "technical"]), [symbol])
            ensure_tools(builder, grants, pool)
            question = rng.choice(refusals).format(s=symbol, d=date)
            yield question, bind(question, scope(grants), []), {"grant": None}, "model_refused"


def verified_answer(bundle):
    policy = INTERPRETATION_POLICIES[bundle["policy_id"]]
    approved = policy.approved(bundle)
    candidates = {
        "holdout_pattern": ["observed", "not_observed", "unavailable"],
        "endpoint_vs_window": ["within_window_more", "equal", "unavailable"],
        "majority_above_benchmark": [
            "all_horizons",
            "some_horizons",
            "no_horizon",
            "unavailable",
        ],
        "direction": ["positive", "negative", "zero", "unavailable"],
    }.get(policy.conclusion)
    if candidates is None:  # catch-up: a measured symbol or none
        candidates = [
            None,
            *dict.fromkeys(
                key.split(":")[1] for key in approved["measurements"] if key.endswith(":gap")
            ),
        ]
    verified = [
        value
        for value in candidates
        if policy.check(approved | {policy.conclusion: value}, bundle)[0] == "verified"
    ]
    if len(verified) != 1:
        raise ValueError(f"No unique verified conclusion for {bundle['policy_id']}")
    return approved | {policy.conclusion: verified[0]}


class Oracle:
    def __init__(self, api):
        self.api = api
        self.gold = None
        self.intent = None
        self.scope = None
        self.proposed = set()
        self.turns = []

    def interpretation(self, payload):
        bundle = self.api._study_interpretation.evidence.get(UUID(payload["run_id"]))["bundle"]
        return verified_answer(bundle)

    def routing(self, payload):
        context = json.loads(payload["messages"][1]["content"])
        if self.gold == {"strategy": True}:
            return {"name": "run_backtest", "arguments": {"study_id": context["study_id"]}}
        if "withhold" in self.gold:
            self.gold = {"grant": self.gold["withhold"]}
        targets = self.gold.get("steps") or (
            [] if self.gold["grant"] is None else [self.gold["grant"]]
        )
        if not targets:
            return {"refuse": True}
        remaining = [index for index in targets if index not in self.proposed]
        if not remaining:
            return {"finish": True}
        grant = self.scope["grants"][remaining[0]]
        self.proposed.add(remaining[0])
        # The production menu may reorder entries; identify the operator's grant by content.
        offer = next(
            entry
            for entry in context["available_inputs"]
            if entry["name"] == grant["name"]
            and canonical_json(entry["arguments"]["request"]) == canonical_json(grant["request"])
        )
        if self.intent is not None:
            reviewed = next(
                call
                for call in self.intent
                if grant_indices(self.scope, call["name"], call["request"]) == [remaining[0]]
            )
            return offer | {"arguments": offer["arguments"] | {"request": reviewed["request"]}}
        return offer

    def __call__(self, request):
        payload = json.loads(request)
        if "answer_version" in payload:
            kind = "final"
            context = json.loads(payload["messages"][1]["content"])
            answer = {
                "sections": [
                    {
                        "study": row["study"],
                        "details": [d["id"] for d in row["details"][:MAX_DETAILS]],
                    }
                    for row in context["studies"]
                ]
            }
        elif "prompt_version" in payload:
            answer = self.interpretation(payload)
            kind = "interpretation"
            if payload["prompt_version"].endswith("/reference"):
                kind = "reference"
                answer = {k: v for k, v in answer.items() if k not in {"measurements", "caveats"}}
        else:
            kind, answer = "routing", self.routing(payload)
        text = canonical_json(answer).decode()
        self.turns.append(
            {
                "kind": kind,
                "messages": [*payload["messages"], {"role": "assistant", "content": text}],
            }
        )
        return canonical_json({"text": text, "finish_reason": "stop"})


def unique(rows, seen):
    """Drop exact repeats; one retained KAP bundle yields identical disclosure turns."""
    kept = []
    for row in rows:
        key = canonical_json(row["messages"])
        if key not in seen:
            seen.add(key)
            kept.append(row)
    return kept


async def record(
    workspace,
    template_path,
    adapter,
    output,
    counts,
    seed,
    questions="builtin",
    shared_disclosure_validation=False,
):
    from mcp import Client, StdioServerParameters
    from remote_study_chat import RemoteStudyChat
    from route_study import route

    enrolled, source_digest = (
        load_plan(template_path)
        if questions == "enrolled"
        else (None, sha256(template_path.read_bytes()).hexdigest())
    )
    builder = None if enrolled is not None else Builder(workspace, template_path, seed)
    api = DesktopAPI(workspace, study_adapter=adapter)
    oracle = Oracle(api)
    api._study_interpretation.generate = oracle
    params = StdioServerParameters(
        command=sys.executable,
        args=[str(ROOT / "ui/desktop/app.py"), "--mcp", "--workspace", str(workspace)],
        env={"PYTHONPATH": str(ROOT / "src")},
    )
    output.mkdir(parents=True, exist_ok=False)
    stats = {}
    seen = set()  # shared across splits so validation never repeats a training turn
    completed = {}
    async with Client(params) as client:
        for split, count in counts.items():
            kept = []
            cases = (
                enrolled[split]
                if enrolled is not None
                else ((*case, {}) for case in plan(builder, split, count, questions))
            )
            for number, (question, value, gold, expected, group) in enumerate(cases):
                if (
                    split == "valid"
                    and enrolled is None
                    and not shared_disclosure_validation
                    and gold.get("grant") is not None
                    and value["grants"][gold["grant"]]["name"] == TOOLS["disclosure-reaction"]
                ):
                    continue
                oracle.gold, oracle.scope, oracle.proposed, oracle.turns = gold, value, set(), []
                oracle.intent = group.get("intent")
                prior = None
                if "followup_of" in group:
                    parent = completed.get(group["followup_of"])
                    if parent is not None:
                        conversation, turn = uuid4(), uuid4()
                        chats = api._chat_conversations
                        chats.create(conversation)
                        chats.begin(
                            conversation,
                            turn,
                            parent["trace"]["question"],
                            "remote_study",
                            "Corpus recording",
                            None,
                        )
                        chats.finish(
                            turn,
                            "completed",
                            answer=parent["trace"]["final_answer"],
                            routing_receipt_id=parent["receipt"]["run_id"],
                        )
                        prior = RemoteStudyChat(api, ("unused",))._same_scope_prior(
                            conversation, value
                        )
                    if prior is None:
                        stats[f"{split}:missing_verified_followup_parent"] = (
                            stats.get(f"{split}:missing_verified_followup_parent", 0) + 1
                        )
                        continue
                result = await route(api, client, question, value, followup=prior)
                reason = result["trace"]["reason"]
                key = f"{split}:{expected}:{reason}"
                stats[key] = stats.get(key, 0) + 1
                if reason != expected:
                    print("discard", split, number, reason, question, file=sys.stderr, flush=True)
                    continue
                if "id" in group and result["trace"].get("final_answer"):
                    completed[group["id"]] = result
                for turn in oracle.turns:
                    kept.append(
                        {
                            "split": split,
                            "case": number,
                            "kind": turn["kind"],
                            "question": question,
                            "receipt": result["receipt"]["run_id"],
                            "messages": turn["messages"],
                            **group,
                        }
                    )
            kept = unique(kept, seen)
            # Routing and interpretation contracts can change independently; keep them apart.
            for kind in ("routing", "interpretation", "reference", "final"):
                if kind in {"reference", "final"} and not any(row["kind"] == kind for row in kept):
                    continue
                with (output / f"{kind}-{split}.jsonl").open("x", encoding="utf8") as stream:
                    for row in kept:
                        if row["kind"] == kind:
                            stream.write(json.dumps(row, ensure_ascii=False) + "\n")
    commit = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True
    ).stdout.strip()
    files = {p.name: sha256(p.read_bytes()).hexdigest() for p in sorted(output.glob("*.jsonl"))}
    (output / "manifest.json").write_text(
        json.dumps(
            {
                "commit": commit,
                "seed": seed,
                "questions": questions,
                "shared_disclosure_validation": shared_disclosure_validation,
                "source_templates_sha256": source_digest,
                "counts": counts,
                "outcomes": stats,
                "files": files,
                "train_symbols": TRAIN,
                "valid_symbols": VALID,
                "shared_instruments": {"disclosure": DISCLOSURE_SYMBOL},
            },
            indent=1,
        )
    )
    print(json.dumps(stats, indent=1))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workspace", type=Path, help="writable restored course workspace")
    parser.add_argument(
        "templates", type=Path, help="retained scenario request templates or routing-train.jsonl"
    )
    parser.add_argument("adapter", type=Path, help="pinned adapter directory (profile only)")
    parser.add_argument("output", type=Path)
    parser.add_argument("--train", type=int, default=120)
    parser.add_argument("--valid", type=int, default=24)
    parser.add_argument("--seed", type=int, default=481)
    parser.add_argument("--questions", choices=("builtin", "bank", "enrolled"), default="builtin")
    parser.add_argument(
        "--shared-disclosure-validation",
        action="store_true",
        help="include a shared TUPRS filing wording check without evidence independence",
    )
    args = parser.parse_args()
    asyncio.run(
        record(
            args.workspace.resolve(strict=True),
            args.templates,
            args.adapter,
            args.output,
            {"train": args.train, "valid": args.valid},
            args.seed,
            args.questions,
            args.shared_disclosure_validation,
        )
    )
