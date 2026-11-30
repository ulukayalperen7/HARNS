"""Record oracle interpretation turns and their policy-verified counterfactual siblings."""

import argparse
import asyncio
import json
import subprocess
import sys
from collections import Counter
from copy import deepcopy
from dataclasses import asdict, replace
from datetime import date
from decimal import Decimal
from hashlib import sha256
from pathlib import Path
from statistics import median
from uuid import UUID

from routing_corpus import (
    DISCLOSURE_SYMBOL,
    ROOT,
    TOOLS,
    TRAIN,
    VALID,
    Builder,
    Oracle,
    plan,
    training_templates,
    unique,
    verified_answer,
)

from harns.analytics.arithmetic import financial_arithmetic
from harns.analytics.disclosure import (
    analyze_disclosure_reactions,
    summarize_disclosure_reactions,
)
from harns.analytics.technical_events import analyze_technical_events
from harns.application import catchup_evidence, disclosure_evidence, technical_evidence
from harns.application import evidence_verification as fx
from harns.application.disclosure_requests import (
    DisclosureReactionRequest,
    prepare_disclosure_reaction,
)
from harns.application.price_research import read_retained_calendar
from harns.application.snapshots import canonical_json
from harns.application.study_interpretation import INTERPRETATION_POLICIES, _request
from harns.application.technical_requests import TechnicalRequest, prepare_technical
from harns.application.verification import artifact_ref
from harns.interfaces.desktop_api import DesktopAPI


def digest(value):
    return sha256(canonical_json(value)).hexdigest()


def seal(bundle):
    """Bind every counterfactual row and rebuild the registered proposal in memory."""
    bundle.pop("bundle_id", None)
    bundle.pop("proposal", None)
    identity = {k: bundle[k] for k in ("policy_id", "policy_version", "run_id", "hypothesis_id")}
    for row in bundle["evidence"]:
        row.pop("evidence_id", None)
        row["evidence_id"] = digest(identity | row)
    bundle["bundle_id"] = digest(bundle)
    proposal = {
        fx.POLICY_ID: fx._proposal,
        technical_evidence.POLICY_ID: technical_evidence._proposal,
        catchup_evidence.POLICY_ID: catchup_evidence._proposal,
    }.get(bundle["policy_id"], deepcopy)
    if bundle["policy_id"] != disclosure_evidence.POLICY_ID:
        bundle["proposal"] = proposal(bundle)
    return bundle


def weekday(source):
    for label in ("observed", "not_observed", "unavailable"):
        bundle = deepcopy(source)
        rows = {
            row["claim_id"].split(":")[1]: row
            for row in bundle["evidence"]
            if row["period"] == "out_of_sample"
        }
        values = {k: r["value"] for k, r in rows.items()}
        n = values["completed"]
        if label == "observed" and not values["positive"]:
            continue  # Two rising closes require a positive endpoint.
        if label == "unavailable":
            # Deselect the completed weeks. Their unconditional returns are still measured.
            values["selected"] -= n
            n = values["completed"] = values["positive"] = values["nonpositive"] = 0
            for field in (
                "positive_endpoint_rate",
                "mean_return",
                "median_return",
                "mean_cost_sensitivity_return",
                "median_cost_sensitivity_return",
            ):
                values[field] = None
        matches = int(label == "observed")
        values["full_pattern_matches"] = matches
        values["full_pattern_failures"] = n - matches
        with financial_arithmetic():
            values["full_pattern_match_rate"] = str(Decimal(matches) / n) if n else None
        for key, row in rows.items():
            row.update(value=values[key], sample_count=n, role="context")
            if values[key] and key in {"full_pattern_matches", "positive"}:
                row["role"] = "supporting"
            if values[key] and key in {"full_pattern_failures", "nonpositive"}:
                row["role"] = "contradicting"
        yield seal(bundle)


def window_counts(bundle):
    counts = {}
    for row in bundle["evidence"]:
        claim, value = row["claim_id"], row["value"]
        if bundle["policy_id"] == technical_evidence.POLICY_ID and claim.endswith(":summary"):
            counts[claim] = {
                field: value[field]
                for field in (
                    "events",
                    "completed",
                    "incomplete",
                    "unknown_conditions",
                    "nonoverlap_completed",
                    "unavailable_outcomes",
                )
            }
        elif bundle["policy_id"] == disclosure_evidence.POLICY_ID and (
            claim.endswith((":event_count", ":completed", ":incomplete")) or ":excluded:" in claim
        ):
            counts[claim] = value
    return counts


def technical(source, inputs, config, raw_events):
    anchors = {
        date.fromisoformat(event["detected_on"]): (
            event["high_volume"],
            event["rsi_volume"],
            event["bearish_cloud"],
        )
        for event in raw_events
        if event["family"] == technical_evidence.HYPOTHESIS_ID
    }
    label = verified_answer(source)["endpoint_vs_window"]
    if label == "unavailable":
        return
    # A rising path realizes equality. A dip at a window endpoint can leave an
    # earlier gain inside the window. Preserve the scheduled gaps and volume.
    ends = sorted(
        {
            date.fromisoformat(o["end_on"])
            for event in raw_events
            if event["family"] == technical_evidence.HYPOTHESIS_ID
            for o in event["outcomes"]
            if o["horizon"] > 1 and o["reason"] is None
        }
    )
    bars = {b.session_date: b for b in inputs.bars}
    dips = [None] if label == "within_window_more" else ends[:8]
    depth = max(config.horizons)
    for dip in dips:
        modified = {}
        for i, day in enumerate(inputs.sessions):
            if day in bars:
                close = Decimal(100 + i + (0 if day == dip else depth))
                low = close / 2 if day in anchors else close
                modified[day] = replace(bars[day], open=close, high=close, low=low, close=close)
        result = analyze_technical_events(modified, inputs.sessions, config)
        if anchors != {
            e.detected_on: (e.high_volume, e.rsi_volume, e.bearish_cloud)
            for e in result.events
            if e.family == technical_evidence.HYPOTHESIS_ID
        }:
            continue
        summaries = {
            (s.cohort, s.horizon): json.loads(canonical_json(asdict(s)))
            for s in result.summaries
            if s.family == technical_evidence.HYPOTHESIS_ID and s.period == "full"
        }
        bundle = deepcopy(source)
        bundle["required_context"]["unavailable_feature_days"] = result.unavailable_feature_days
        for row in bundle["evidence"]:
            cohort, horizon, field = row["claim_id"].split(":")
            summary = summaries[cohort, int(horizon)]
            row.update(
                sample_count=summary["completed"],
                value=summary if field == "summary" else summary[field],
            )
        if window_counts(bundle) == window_counts(source):
            bundle = seal(bundle)
            if verified_answer(bundle)["endpoint_vs_window"] != label:
                yield bundle
                return


def disclosure(source, prepared, config):
    prices = {
        item.snapshot.symbol: {bar.session_date: bar.close for bar in item.bars}
        for item in prepared.prices
    }
    seen = {verified_answer(source)["majority_above_benchmark"]}
    if "unavailable" in seen:
        return
    # Try a rising relative price, a flat relative price, then raise the shared
    # endpoints of each individual horizon to seek a mixed majority.
    anchors = {item["anchor_session"] for item in source["required_context"]["availability"]}
    days = [session.session_date for session in prepared.closes]
    indices = [i for i, day in enumerate(days) if day.isoformat() in anchors]
    for shape in ("rising", "flat", *config.horizons):
        peaks = {i + shape for i in indices} if isinstance(shape, int) else set()
        modified = dict(prices)
        modified[config.benchmark] = dict.fromkeys(prices[config.benchmark], Decimal(100))
        modified[config.symbol] = {
            day: Decimal(100 + (i if shape == "rising" else int(i in peaks)))
            for i, day in enumerate(days)
            if day in prices[config.symbol]
        }
        result = analyze_disclosure_reactions(
            modified, prepared.closes, prepared.events, config, descriptive=True
        )
        summaries = summarize_disclosure_reactions(result, config.horizons)
        bundle = deepcopy(source)
        refs = bundle["evidence"][0]["source_refs"]
        bundle["evidence"] = [
            row
            for i, s in enumerate(summaries)
            for row in disclosure_evidence._summary_rows(
                i, json.loads(canonical_json(asdict(s))), refs
            )
        ]
        if window_counts(bundle) != window_counts(source):
            continue
        bundle = seal(bundle)
        label = verified_answer(bundle)["majority_above_benchmark"]
        if label not in seen:
            yield bundle
            seen.add(label)
        if len(seen) == 3:
            return


def currency(source):
    for label in ("positive", "negative", "zero", "unavailable"):
        bundle = deepcopy(source)
        rows = {r["claim_id"]: r for r in bundle["evidence"]}
        coefficient = rows.get("pearson_correlation")
        n = rows["pair_count"]["value"]
        if n < source["measurement_assumptions"]["minimum_pairs"]:
            return  # No return series of this size qualifies for the pinned Pearson calculation.
        if coefficient is None:
            if label == "unavailable":
                continue
            bundle["caveats"] = [
                c for c in bundle["caveats"] if c["caveat_id"] not in fx._CORRELATION_REASONS
            ]
            coefficient = rows["pair_count"] | {
                "claim_id": "pearson_correlation",
                "label": "Pearson correlation",
                "artifact_locator": "/measurements/correlation",
                "unit": "dimensionless",
                "value": "0",
            }
            bundle["evidence"].append(coefficient)
        value = Decimal(coefficient["value"])
        if label == "unavailable":
            # Flat stock prices give zero stock variance for any retained FX series.
            for key, _, _ in fx._QUADRANTS:
                rows[key].update(value=n if key == "zero_pairs" else 0, role="context")
            bundle["evidence"].remove(coefficient)
            bundle["caveats"].append(
                {
                    "caveat_id": "zero_variance",
                    "label": fx._CORRELATION_REASONS["zero_variance"],
                    "artifact_locator": "/measurements/reason",
                }
            )
        elif label == "zero":
            # In each FX-sign group assign stock magnitudes inversely proportional
            # to the positive/negative counts. Both conditional stock sums are zero.
            if not all(rows[k]["value"] for k, _, _ in fx._QUADRANTS[:4]):
                if n < 3:
                    continue  # Two nonconstant pairs have absolute correlation one.
                # Three paired deviations (+1,+1), (+1,-1), (-2,0) and zero padding.
                counts = (1, 1, 0, 0, n - 2)
                for (key, _, role), count in zip(fx._QUADRANTS, counts, strict=True):
                    rows[key].update(value=count, role=role if count else "context")
            coefficient.update(value="0", role="context")
        elif value and (value > 0) != (label == "positive"):
            # Reflect stock returns about zero, preserving every FX sign and magnitude.
            for prefix in ("fx_up_stock_", "fx_down_stock_"):
                up, down = rows[prefix + "up"], rows[prefix + "down"]
                up["value"], down["value"] = down["value"], up["value"]
            for k, _, role in fx._QUADRANTS:
                rows[k]["role"] = role if rows[k]["value"] else "context"
            coefficient.update(
                value=str(value.copy_negate()),
                role="supporting" if label == "positive" else "contradicting",
            )
        elif not value:
            # One nonzero pair and zero padding give perfect signed association.
            positive = label == "positive"
            counts = (int(positive), int(not positive), 0, 0, n - 1)
            for (key, _, role), count in zip(fx._QUADRANTS, counts, strict=True):
                rows[key].update(value=count, role=role if count else "context")
            coefficient.update(
                value="1" if positive else "-1", role="supporting" if positive else "contradicting"
            )
        else:
            continue
        yield seal(bundle)


def catchup(source):
    period = "out_of_sample" if "split" in source["measurement_assumptions"] else "full_sample"
    indices = [
        i for i, r in enumerate(source["evidence"]) if r["period"] == period and "lookback" in r
    ]
    if not indices:
        return
    for target in [None, *indices]:
        bundle = deepcopy(source)
        gaps = [bundle["evidence"][i] for i in indices]
        if target is None:
            for row in gaps:
                row["value"] = "0"
            # Equal lookback returns throughout this period never cross the lag threshold.
            for row in bundle["evidence"]:
                if row["period"] == period and "horizon" in row:
                    row.update(value=0, sample_count=0, role="context")
        else:
            first = min(gaps, key=lambda r: (Decimal(r["value"]), r["symbol"]))
            other = bundle["evidence"][target]
            first["value"], other["value"] = other["value"], first["value"]
            winner = min(gaps, key=lambda r: (Decimal(r["value"]), r["symbol"]))
            if Decimal(winner["value"]) >= 0 or winner is not other:
                # Swapping tied gaps cannot always make the requested peer the largest lag.
                returns = {
                    r["symbol"]: Decimal("-0.0001") if r is other else Decimal(0) for r in gaps
                }
                include_target = bundle["reference_definition"] == "explicit_group_including_target"
                for r in gaps:
                    symbol = r["symbol"]
                    reference = median(
                        v for s, v in returns.items() if include_target or s != symbol
                    )
                    r["value"] = str(returns[symbol] - reference)
        locators = [r["artifact_locator"] for r in gaps]
        ranked = sorted(gaps, key=lambda r: (Decimal(r["value"]), r["symbol"]))
        for i, row, locator in zip(indices, ranked, locators, strict=True):
            row["artifact_locator"] = locator
            bundle["evidence"][i] = row
        yield seal(bundle)


def messages(bundle, request, question):
    raw = canonical_json(bundle)
    key = sha256(raw).hexdigest()
    rebuilt = json.loads(
        _request(
            bundle,
            request["model"],
            {"key": key, "digest": key, "size": len(raw)},
            question=question,
        )
    )
    if rebuilt["prompt_version"] != request["prompt_version"]:
        raise ValueError("recorded prompt version differs from the production default")
    answer = verified_answer(bundle)
    return [
        *rebuilt["messages"],
        {"role": "assistant", "content": canonical_json(answer).decode()},
    ]


class PairOracle(Oracle):
    def interpretation(self, payload):
        bundle = self.api._study_interpretation.evidence.get(UUID(payload["run_id"]))["bundle"]
        self.sources.append((payload, bundle))
        return verified_answer(bundle)


def variants(bundle, api):
    field = INTERPRETATION_POLICIES[bundle["policy_id"]].conclusion
    if field in {"endpoint_vs_window", "majority_above_benchmark"}:
        calendar = read_retained_calendar(
            api._artifacts, bundle["required_context"]["calendar"]["artifact"]
        )
        args = bundle["measurement_assumptions"]
        if field == "endpoint_vs_window":
            request = TechnicalRequest.from_dict(args)
            inputs = prepare_technical(request, api._artifacts, api._research, calendar=calendar)
            ref = artifact_ref(bundle["evidence"][0]["source_refs"]["report"])
            events = json.loads(api._artifacts.read(ref))["measurements"]["events"]
            return technical(bundle, inputs, request.config, events)
        inputs = prepare_disclosure_reaction(
            DisclosureReactionRequest.from_dict(args),
            api._artifacts,
            api._research,
            calendar=calendar,
        )
        return disclosure(bundle, inputs.prepared, inputs.config)
    return {"holdout_pattern": weekday, "direction": currency, "largest_lag_symbol": catchup}[
        field
    ](bundle)


def paired_rows(row, source, request, api, seen, lag_counts, *, price_path_only=False):
    yield row, source
    if row["split"] == "valid" and source["policy_id"] == disclosure_evidence.POLICY_ID:
        return
    field = INTERPRETATION_POLICIES[source["policy_id"]].conclusion
    if price_path_only and field not in {"endpoint_vs_window", "majority_above_benchmark"}:
        return
    real_label = json.loads(row["messages"][-1]["content"])[field]
    labels = {real_label}
    balance_lags = field == "largest_lag_symbol" and row["split"] == "train"
    if balance_lags:
        lag_counts[real_label] += 1
    for bundle in variants(source, api):
        msgs = messages(bundle, request, row["question"])
        label = json.loads(msgs[-1]["content"])[field]
        if balance_lags and label is None:
            # Every group can yield null, while a named target must belong to that group.
            nulls = lag_counts[None]
            if nulls and nulls * len(TRAIN) >= lag_counts.total() - nulls:
                continue
        sibling = row | {"messages": msgs, "counterfactual": True}
        if label not in labels and unique([sibling], seen):
            labels.add(label)
            if balance_lags:
                lag_counts[label] += 1
            yield sibling, bundle


async def record(
    workspace,
    routing_train,
    adapter,
    output,
    counts,
    seed,
    shared_disclosure_validation=False,
    enrolled_plan=False,
):
    from enrolled_plan import load_plan
    from mcp import Client, StdioServerParameters
    from route_study import route

    enrolled, source_digest = (
        load_plan(routing_train)
        if enrolled_plan
        else (None, sha256(routing_train.read_bytes()).hexdigest())
    )
    builder = (
        None
        if enrolled is not None
        else Builder(workspace, training_templates(routing_train), seed)
    )
    api = DesktopAPI(workspace, study_adapter=adapter)
    oracle = PairOracle(api)
    api._study_interpretation.generate = oracle
    params = StdioServerParameters(
        command=sys.executable,
        args=[str(ROOT / "ui/desktop/app.py"), "--mcp", "--workspace", str(workspace)],
    )
    output.mkdir(parents=True, exist_ok=False)
    audit = output / "verification"
    audit.mkdir()
    outcomes = Counter()
    lag_counts = Counter()
    seen = set()
    async with Client(params) as client:
        for split, count in counts.items():
            with (
                (output / f"interpretation-{split}.jsonl").open("x", encoding="utf-8") as rows,
                (audit / f"{split}.jsonl").open("x", encoding="utf-8") as proofs,
            ):
                cases = (
                    enrolled[split]
                    if enrolled is not None
                    else ((*case, {}) for case in plan(builder, split, count))
                )
                for number, (question, scope, gold, expected, group) in enumerate(cases):
                    if (
                        split == "valid"
                        and enrolled is None
                        and not shared_disclosure_validation
                        and any(g["name"] == TOOLS["disclosure-reaction"] for g in scope["grants"])
                    ):
                        continue
                    if expected != "human_review_pending":
                        continue
                    oracle.gold, oracle.scope, oracle.proposed, oracle.turns = (
                        gold,
                        scope,
                        set(),
                        [],
                    )
                    oracle.sources = []
                    result = await route(api, client, question, scope)
                    reason = result["trace"]["reason"]
                    outcomes[f"{split}:{reason}"] += 1
                    if reason != expected:
                        continue
                    turns = [t for t in oracle.turns if t["kind"] == "interpretation"]
                    for turn, (payload, source) in zip(turns, oracle.sources, strict=True):
                        row = dict(
                            split=split,
                            case=number,
                            kind="interpretation",
                            question=question,
                            receipt=result["receipt"]["run_id"],
                            messages=turn["messages"],
                            source_case=source["run_id"],
                            counterfactual=False,
                            **group,
                        )
                        if not unique([row], seen):
                            continue
                        refs = source["evidence"][0]["source_refs"]
                        ids = refs.get("snapshot_ids") or [refs["stock_snapshot_id"]]
                        symbols = {i: api._research.get_snapshot(UUID(i)).symbol for i in ids}
                        request = {k: payload[k] for k in ("model", "prompt_version")}

                        for example, bundle in paired_rows(
                            row, source, request, api, seen, lag_counts, price_path_only=True
                        ):
                            rows.write(json.dumps(example, ensure_ascii=False) + "\n")
                            proof = dict(bundle=bundle, symbols=symbols, request=request)
                            proofs.write(json.dumps(proof) + "\n")
    paths = sorted(output.rglob("*.jsonl"))
    manifest = dict(
        corpus="interpretation_pairs",
        counterfactuals="reproduced_price_path",
        enrolled_plan=enrolled_plan,
        source_templates_sha256=source_digest,
        shared_disclosure_validation=shared_disclosure_validation,
        seed=seed,
        counts=counts,
        outcomes=outcomes,
        commit=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        train_symbols=TRAIN,
        valid_symbols=VALID,
        shared_instruments={"disclosure": DISCLOSURE_SYMBOL},
        files={p.relative_to(output).as_posix(): sha256(p.read_bytes()).hexdigest() for p in paths},
    )
    (output / "manifest.json").write_text(json.dumps(manifest, indent=1))
    from interpretation_report import report

    summary, problems = report(output)
    print(json.dumps(summary, indent=1))
    if problems:
        raise SystemExit("\n".join(problems))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workspace", type=Path, help="writable restored course workspace")
    parser.add_argument(
        "routing_train", type=Path, help="routing-train.jsonl from the recorded training corpus"
    )
    parser.add_argument(
        "adapter", type=Path, help="pinned local MLX adapter directory (profile only)"
    )
    parser.add_argument("output", type=Path)
    parser.add_argument("--train", type=int, default=120)
    parser.add_argument("--valid", type=int, default=24)
    parser.add_argument("--seed", type=int, default=481)
    parser.add_argument(
        "--enrolled-plan", action="store_true", help="use a reviewed JSONL input plan"
    )
    parser.add_argument(
        "--shared-disclosure-validation",
        action=argparse.BooleanOptionalAction,
        default=False,
        help="include real held-out wording on the retained TUPRS bundle",
    )
    args = parser.parse_args()
    asyncio.run(
        record(
            args.workspace.resolve(strict=True),
            args.routing_train,
            args.adapter,
            args.output,
            {"train": args.train, "valid": args.valid},
            args.seed,
            args.shared_disclosure_validation,
            args.enrolled_plan,
        )
    )
