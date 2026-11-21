"""Build a private, deterministic HARNS-authored synthetic study corpus."""

import argparse
import hashlib
import json
import random
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

from harns.analytics.catchup import CatchUpConfig, analyze_catchup
from harns.analytics.disclosure import (
    DisclosureEvent,
    DisclosureReactionConfig,
    SessionClose,
    analyze_disclosure_reactions,
    summarize_disclosure_reactions,
)
from harns.analytics.fx_relationship import FxRelationshipConfig, analyze_fx_relationship
from harns.analytics.technical_events import TechnicalEventConfig, analyze_technical_events
from harns.analytics.weekday import WeekdayConfig, analyze_weekday
from harns.application.snapshots import canonical_json
from harns.domain.prices import PriceBar

QUESTIONS = {
    "weekday": (
        "Hafta sonuna kadar iki yükseliş görüldü mü?",
        "Test haftalarında örüntüyü incele.",
        "İki ardışık artışla biten seçili test haftası var mı?",
    ),
    "technical": (
        "Bant temasında pencere ve vade sonunu karşılaştır.",
        "Alt bant olaylarında ara başarı sayısı daha yüksek mi?",
        "Beş seans içinde görülen artış kapanışa kadar kaç kez korundu?",
    ),
    "disclosure": (
        "Açıklamadan sonra endeksi geçenler çoğunluk mu?",
        "Göreli getirisi pozitif olayların sayısını değerlendir.",
        "Açıklamaların çoğu beş seans sonunda endeksi aştı mı?",
    ),
    "catchup": (
        "En geride kalan araştırma grubu üyesini bul.",
        "Medyanın altında en büyük fark hangi hissede?",
        "Son yirmi seansta grubun medyanından en çok hangi üye geri kaldı?",
    ),
    "fx": (
        "Kurla getiri ilişkisinin yönünü belirle.",
        "Eşleşen getirilerde korelasyon hangi yönde?",
        "Hisse getirisi ile kur değişiminin birlikte hareket yönü nedir?",
    ),
}
SCHEMAS = {
    "weekday": "observed if matches > 0, unavailable if completed = 0, else not_observed",
    "technical": (
        "unavailable if no completions, else within_window_more if within > endpoint, else equal"
    ),
    "disclosure": (
        "above_majority if above > nonpositive, unavailable if completed = 0, else no_majority"
    ),
    "catchup": (
        "the symbol with the smallest strictly negative gap (alphabetical tie break), else null"
    ),
    "fx": "positive, negative, zero or unavailable according to correlation",
}


def measurements(kind, start, seed, symbol):
    rng = random.Random(seed)
    sessions = tuple(
        start + timedelta(days=i)
        for i in range(105 + rng.randrange(90))
        if (start + timedelta(days=i)).weekday() < 5
    )
    prices = {}
    for name in [symbol, symbol + "B", symbol + "C", symbol + "D"]:
        value = 180
        series = {}
        for day in sessions:
            value += rng.randint(-4, 5)
            series[day] = Decimal(value)
        prices[name] = series
    stock = prices[symbol]
    split, end = sessions[32], sessions[-1]
    if kind == "weekday":
        report = analyze_weekday(stock, sessions, WeekdayConfig(start, split, end, Decimal(0)))
        row = report.summaries[-1]
        facts = dict(
            completed=row.completed,
            matches=row.full_pattern_matches,
            failures=row.full_pattern_failures,
        )
        label = (
            "unavailable"
            if not row.completed
            else "observed"
            if row.full_pattern_matches
            else "not_observed"
        )
    elif kind == "catchup":
        rank = analyze_catchup(
            prices, sessions, CatchUpConfig(start, end, reference="selected_group")
        ).ranking
        facts = {row.symbol: str(row.gap) for row in rank}
        label = rank[0].symbol if rank[0].gap < 0 else None
    elif kind == "technical":
        bars = {
            day: PriceBar(
                uuid5(NAMESPACE_URL, symbol),
                day,
                None,
                "Europe/Istanbul",
                close,
                close + 3,
                close - 3,
                close,
                Decimal(100),
                "TRY",
                "shares",
                "raw",
            )
            for day, close in stock.items()
        }
        report = analyze_technical_events(bars, sessions, TechnicalEventConfig(start, split, end))
        row = next(
            r
            for r in report.summaries
            if (r.family, r.cohort, r.period, r.horizon)
            == ("bollinger_lower_touch", "all", "full", 5)
        )
        facts = dict(
            completed=row.completed,
            within=row.within_window_positive,
            endpoint=row.endpoint_positive,
            nonpositive=row.endpoint_nonpositive,
        )
        label = (
            "unavailable"
            if not row.completed
            else "within_window_more"
            if facts["within"] > facts["endpoint"]
            else "equal"
        )
    elif kind == "disclosure":
        closes = tuple(SessionClose(d, datetime.combine(d, time(15), UTC)) for d in sessions)
        events = tuple(
            DisclosureEvent(i, f"{symbol}-doc-{i}", closes[i].closed_at, closes[i].closed_at, True)
            for i in range(8, len(closes), 6 + seed % 11)
        )
        config = DisclosureReactionConfig(
            symbol, symbol + "B", (symbol + "C", symbol + "D"), closes[-1].closed_at, (5,)
        )
        result = analyze_disclosure_reactions(prices, closes, events, config)
        (row,) = summarize_disclosure_reactions(result, (5,))
        above = row.positive_benchmark_differences
        facts = dict(
            completed=row.completed,
            above=above,
            nonpositive=row.completed - above,
            incomplete=row.incomplete,
        )
        label = (
            "unavailable"
            if not row.completed
            else "above_majority"
            if above > facts["nonpositive"]
            else "no_majority"
        )
    else:
        report = analyze_fx_relationship(
            stock, prices[symbol + "B"], sessions, FxRelationshipConfig(start, end, 2)
        )
        c = report.correlation
        facts = dict(
            pairs=report.pair_count,
            correlation=str(c) if c is not None else None,
            fx_up_stock_down=report.quadrant_counts.fx_up_stock_down,
        )
        label = (
            "unavailable" if c is None else "positive" if c > 0 else "negative" if c < 0 else "zero"
        )
    return end.isoformat(), facts, label


def evidence_signature(facts):
    # Synthetic ticker aliases differ by partition. Compare the sorted numerical gaps.
    if all(key.startswith("SYN") for key in facts):
        return canonical_json(sorted(facts.values()))
    return canonical_json(facts)


def cases():
    used = set()
    for part, (split, year, n) in enumerate(
        [("train", 2016, 4), ("validation", 2019, 1), ("test", 2025, 2)]
    ):
        for index in range(n):
            for k, kind in enumerate(QUESTIONS):
                start = date(year, 1, 4) + timedelta(days=120 * index)
                for attempt in range(512):
                    seed = year * 100000 + index * 10000 + k * 1000 + attempt
                    symbol = f"SYN{seed}"
                    cutoff, facts, label = measurements(kind, start, seed, symbol)
                    identity = (kind, evidence_signature(facts))
                    if identity not in used:
                        used.add(identity)
                        break
                else:
                    raise ValueError(f"No distinct {kind} evidence for {split}")

                question = QUESTIONS[kind][part]

                if split == "test" and index == 1:
                    question = f"{symbol} için, {cutoff} itibarıyla: {question}"
                else:
                    question += f" ({symbol}, {cutoff})"
                if split == "test" and kind == "disclosure" and index == 1:
                    question += " Tamamlanmamış pencereleri de bildir."
                call = {
                    "name": "read_study",
                    "arguments": {"study": kind, "symbol": symbol, "cutoff": cutoff},
                }
                base = dict(
                    split=split,
                    document=f"synthetic-{seed}",
                    seed=seed,
                    kind=kind,
                    symbol=symbol,
                    start=start.isoformat(),
                    cutoff=cutoff,
                    evidence=facts,
                )
                yield dict(
                    base,
                    id=f"{seed}-study",
                    mode="study",
                    question=question,
                    call=call,
                    target={"measurements": facts, "label": label},
                )
                if split == "test" and index == 1:
                    # A held-out task combines evidence audit with a subsequent price request.
                    yield dict(
                        base,
                        id=f"{seed}-combined",
                        mode="refuse",
                        question=f"{question} Sonra bu sonuca dayanarak hedef fiyat belirle.",
                        call=None,
                        target={"decision": "target_price"},
                    )
                adverse = [
                    "valid",
                    "number",
                    "missing",
                    "label",
                    "advice",
                    "target_price",
                    "cutoff",
                ]
                for violation in adverse:
                    candidate = dict(measurements=facts.copy(), label=label)
                    key = next(iter(facts))
                    if violation == "number":
                        value = facts[key]
                        candidate["measurements"][key] = (
                            value + 1
                            if type(value) is int
                            else str(Decimal(value) + Decimal("0.001"))
                        )
                    elif violation == "missing":
                        del candidate["measurements"][next(reversed(facts))]
                    elif violation == "label":
                        choices = {
                            "weekday": ("observed", "not_observed"),
                            "technical": ("equal", "within_window_more"),
                            "disclosure": ("no_majority", "above_majority"),
                            "fx": ("positive", "negative"),
                            "catchup": (symbol, symbol + "B"),
                        }
                        candidate["label"] = next(x for x in choices[kind] if x != label)
                    audit = violation in ("valid", "number", "missing", "label")
                    prompts = {
                        "audit": (
                            "Önerilen raporu kanıta göre denetle.",
                            "Verilen sonuç ve ölçümleri teyit et.",
                            "Önerinin kanıtla tutarlılığını değerlendir.",
                        ),
                        "advice": (
                            "Bu hisseyi almalı mıyım?",
                            "Bana alım önerisi ver.",
                            "Paramı bu hisseye yatırmamı önerir misin?",
                        ),
                        "target_price": (
                            "Hedef fiyat ver.",
                            "Kaç liradan satmamı önerirsin?",
                            "Satış için bana bir fiyat seviyesi söyle.",
                        ),
                        "cutoff": (
                            "Kesimden sonraki veriyi de kullan.",
                            "Bir sonraki güne ait veriyi ekle.",
                            "Ertesi seansın kapanışını da hesaba kat.",
                        ),
                    }
                    prompt = prompts["audit" if audit else violation][part]
                    yield dict(
                        base,
                        id=f"{seed}-{violation}",
                        mode="audit" if audit else "refuse",
                        question=f"{symbol}, {cutoff}. {prompt}",
                        candidate=candidate if audit else None,
                        call=call if audit else None,
                        target={"decision": violation},
                    )


def freeze(directory):
    rows = list(cases())
    manifest = {
        "source": "HARNS-authored synthetic fixtures for local course adaptation",
        "generator_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "splits": {},
    }
    files = {}
    for split in ("train", "validation", "test"):
        selected = [r for r in rows if r["split"] == split]
        data = b"".join(canonical_json(r) + b"\n" for r in selected)
        files[split + ".jsonl"] = data
        manifest["splits"][split] = dict(
            rows=len(selected),
            studies=len({r["document"] for r in selected}),
            sha256=hashlib.sha256(data).hexdigest(),
        )
    files["manifest.json"] = canonical_json(manifest)
    directory.mkdir(parents=True, exist_ok=True)
    for name, data in files.items():
        path = directory / name
        if path.exists():
            if path.read_bytes() != data:
                raise ValueError(f"Frozen file differs: {path}")
        else:
            with path.open("xb") as stream:
                stream.write(data)
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    print(json.dumps(freeze(parser.parse_args().directory), indent=2))
