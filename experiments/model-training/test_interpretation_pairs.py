import json
import sys
import unittest
from collections import Counter
from copy import deepcopy
from dataclasses import replace
from datetime import UTC, date, datetime
from decimal import Decimal
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from uuid import uuid4

import pytest

from harns.application import evidence_verification as fx
from harns.application import weekday_evidence
from harns.application.disclosures import import_disclosure
from harns.application.snapshots import canonical_json
from harns.application.study_interpretation import INTERPRETATION_POLICIES, _request
from harns.data.bist_calendar import bist_calendar
from tests.test_catchup_interpretation import _catchup_run
from tests.test_disclosure_interpretation import _disclosure_run
from tests.test_disclosure_research import inputs as disclosure_inputs
from tests.test_evidence_verification import retained_fx
from tests.test_fx_stock_research import inputs as fx_inputs
from tests.test_kap import document
from tests.test_technical_interpretation import _technical_run
from tests.test_technical_requests import config as technical_config
from tests.test_weekday import fixture as weekday_prices

with patch.object(sys, "path", [str(Path(__file__).parent), *sys.path]):
    import interpretation_pairs as pairs
    from interpretation_report import HELD_OUT_DISCLOSURE, report


def visible_measurements(bundle):
    payload = json.loads(_request(bundle, {}, {}, question="Interpret the study."))
    return json.loads(payload["messages"][1]["content"])["approved_evidence"]["measurements"]


def weekday_fixture(snapshot="snapshot"):
    refs = {"snapshot_ids": [snapshot]}
    values = dict(
        eligible_weeks=4,
        selected=3,
        completed=2,
        incomplete=1,
        positive=1,
        nonpositive=1,
        full_pattern_matches=0,
        full_pattern_failures=2,
        full_pattern_match_rate="0",
        positive_endpoint_rate="0.5",
        mean_return="0",
        median_return="0",
        mean_cost_sensitivity_return="-0.001",
        median_cost_sensitivity_return="-0.001",
        unconditional_completed=3,
        unconditional_mean_return="0",
        unconditional_median_return="0",
    )
    rows = [
        dict(
            claim_id=f"{period}:{key}",
            value=value,
            period=period,
            source_refs=refs,
            artifact_locator=f"/measurements/summaries/{index}/{key}",
            sample_count=2,
            role="supporting"
            if key == "positive"
            else "contradicting"
            if key in {"nonpositive", "full_pattern_failures"}
            else "context",
            unit="weeks" if type(value) is int else "fraction",
        )
        for index, period in enumerate(("in_sample", "out_of_sample"))
        for key, value in values.items()
    ]
    return pairs.seal(
        dict(
            policy_id=weekday_evidence.POLICY_ID,
            policy_version="1",
            hypothesis_id=weekday_evidence.HYPOTHESIS_ID,
            run_id=str(uuid4()),
            evidence=rows,
            required_context={"warnings": ["descriptive"], "measurement_warnings": []},
        )
    )


class PairTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.mp = pytest.MonkeyPatch()
        self.addCleanup(self.mp.undo)

    def checked(self, source, variants, expected):
        original = canonical_json(source)
        policy = INTERPRETATION_POLICIES[source["policy_id"]]
        result = {}
        for bundle in [source, *variants]:
            answer = pairs.verified_answer(bundle)
            self.assertEqual(policy.check(answer, bundle)[0], "verified")
            result[answer[policy.conclusion]] = bundle
            rejected = answer | {policy.conclusion: "no_such_label"}
            self.assertEqual(policy.check(rejected, bundle)[0], "rejected")
            for row in bundle["evidence"]:
                identity = {
                    k: bundle[k] for k in ("policy_id", "policy_version", "hypothesis_id", "run_id")
                }
                self.assertEqual(
                    row["evidence_id"],
                    pairs.digest(identity | {k: v for k, v in row.items() if k != "evidence_id"}),
                )
        self.assertEqual(canonical_json(source), original)
        self.assertEqual(set(result), expected)
        return result

    def test_weekday_updates_counts_rates_roles_and_only_holdout(self):
        source = weekday_fixture()
        variants = self.checked(
            source, pairs.weekday(source), {"observed", "not_observed", "unavailable"}
        )
        for label, bundle in variants.items():
            self.assertEqual(
                bundle["proposal"], {k: v for k, v in bundle.items() if k != "proposal"}
            )
            self.assertEqual(
                [r for r in source["evidence"] if r["period"] == "in_sample"],
                [r for r in bundle["evidence"] if r["period"] == "in_sample"],
            )
            rows = {
                r["claim_id"].split(":")[1]: r
                for r in bundle["evidence"]
                if r["period"] == "out_of_sample"
            }
            n = rows["completed"]["value"]
            self.assertTrue(all(r["sample_count"] == n for r in rows.values()))
            m = rows["full_pattern_matches"]["value"]
            self.assertEqual(m + rows["full_pattern_failures"]["value"], n)
            self.assertEqual(
                rows["full_pattern_match_rate"]["value"], str(Decimal(m) / n) if n else None
            )
            self.assertEqual(rows["selected"]["value"], n + rows["incomplete"]["value"])
            self.assertEqual(rows["full_pattern_matches"]["role"], "supporting" if m else "context")
            if label == "unavailable":
                self.assertIsNone(rows["mean_return"]["value"])
                visible = visible_measurements(bundle)
                self.assertEqual(
                    [
                        visible[f"out_of_sample:{k}"]
                        for k in (
                            "eligible_weeks",
                            "selected",
                            "completed",
                            "incomplete",
                            "unconditional_completed",
                        )
                    ],
                    [4, 1, 0, 1, 3],
                )

    def test_technical_recomputes_cohorts_intervals_and_censoring(self):
        api, scope, _ = _technical_run(self.root, self.mp, self.fail)
        source = api.commit_study_evidence(scope)["data"]["bundle"]
        variants = self.checked(
            source,
            pairs.variants(source, api),
            {"equal", "within_window_more"},
        )
        measured = visible_measurements(source)
        self.assertGreater(measured["all:1:completed"], 0)
        for label, bundle in variants.items():
            visible = visible_measurements(bundle)
            for key in measured:
                if key.endswith((":completed", ":incomplete", ":unknown_conditions")):
                    self.assertEqual(visible[key], measured[key])
            rows = {r["claim_id"]: r for r in bundle["evidence"]}
            for key, row in rows.items():
                if not key.endswith(":summary"):
                    continue
                v = row["value"]
                self.assertEqual(v["completed"] + v["incomplete"], v["events"])
                self.assertEqual(sum(v["unavailable_outcomes"].values()), v["incomplete"])
                self.assertEqual(v["endpoint_nonpositive"] + v["endpoint_positive"], v["completed"])
                for field in ("within_window_positive", "endpoint_nonpositive"):
                    self.assertEqual(rows[key.removesuffix("summary") + field]["value"], v[field])
                self.assertLessEqual(v["endpoint_positive"], v["within_window_positive"])
                if v["horizon"] == 1 or label == "equal":
                    self.assertEqual(v["endpoint_positive"], v["within_window_positive"])

    def declining_prices(self):
        sessions = bist_calendar().sessions(date(2025, 12, 1), date(2026, 1, 24))[-22:]
        prices = {day: Decimal(100 - i) for i, day in enumerate(sessions)}
        return sessions, prices, weekday_prices()[2]

    def test_consecutive_lower_touches_need_a_positive_step_for_a_window_gain(self):
        prices = self.declining_prices()
        config = replace(technical_config(), start=prices[0][1])
        with patch("tests.test_weekday_research.fixture", return_value=prices):
            api, scope, view = _technical_run(self.root, self.mp, self.fail, base_config=config)
        source = api.commit_study_evidence(scope)["data"]["bundle"]
        events = view["result"]["measurements"]["events"]
        self.assertEqual(
            [e["detected_on"] for e in events if e["family"] == "bollinger_lower_touch"],
            [day.isoformat() for day in prices[0][1:]],
        )
        measured = visible_measurements(source)
        self.assertEqual(measured["all:1:completed"], 20)
        self.assertEqual(measured["all:1:endpoint_positive"], 0)
        (sibling,) = pairs.variants(source, api)
        measured = visible_measurements(sibling)
        self.assertEqual(measured["all:1:completed"], 20)
        self.assertGreater(
            measured["all:3:within_window_positive"], measured["all:3:endpoint_positive"]
        )
        self.assertGreater(measured["all:1:endpoint_positive"], 0)

    def shared_filings(self, count):
        sessions, prices, config = self.declining_prices()
        with patch("tests.test_weekday_research.fixture", return_value=(sessions, prices, config)):
            store, repo, ids, _, cutoff, assumptions = disclosure_inputs(self.root / "artifacts")
        refs = []
        for identity in range(123, 123 + count):
            filing = document().replace(b"Bildirim/123", f"Bildirim/{identity}".encode())
            filing = filing.replace(b"04.08.2026", sessions[0].strftime("%d.%m.%Y").encode())
            refs.append(
                import_disclosure(
                    filing, identity, datetime(2026, 11, 19, tzinfo=UTC), store
                ).evidence
            )
        return store, repo, ids, tuple(refs), cutoff, assumptions

    def filing_bundle(self, inputs):
        with patch("tests.test_disclosure_interpretation.disclosure_inputs", return_value=inputs):
            api, scope = _disclosure_run(self.root, self.mp, self.fail)
        return api, api.commit_study_evidence(scope)["data"]["bundle"]

    def test_shared_anchor_filings_cannot_split_benchmark_signs(self):
        api, source = self.filing_bundle(self.shared_filings(2))
        variants = self.checked(
            source, pairs.variants(source, api), {"all_horizons", "some_horizons", "no_horizon"}
        )
        positive = variants["all_horizons"]
        siblings = self.checked(positive, pairs.variants(positive, api), set(variants))
        for bundle in siblings.values():
            measured = visible_measurements(bundle)
            for horizon in (1, 5, 20):
                self.assertEqual(measured[f"h{horizon}:completed"], 2)
                self.assertIn(measured[f"h{horizon}:benchmark_difference:positive"], (0, 2))

    def test_report_rejects_eleven_completed_filings_replaced_with_zero(self):
        *inputs, config, assumptions = self.shared_filings(11)
        _, source = self.filing_bundle((*inputs, config, assumptions))
        anchor = source["required_context"]["availability"][0]["availability_used_at"]
        _, censored = self.filing_bundle(
            (*inputs, replace(config, as_of=datetime.fromisoformat(anchor)), assumptions)
        )
        sibling = deepcopy(source)
        refs = source["evidence"][0]["source_refs"]
        sibling["evidence"] = [row | {"source_refs": refs} for row in censored["evidence"]]
        sibling = pairs.seal(sibling)
        for horizon in (1, 5, 20):
            self.assertEqual(visible_measurements(source)[f"h{horizon}:completed"], 11)
            self.assertEqual(visible_measurements(sibling)[f"h{horizon}:completed"], 0)
        symbols = dict(
            zip(refs["snapshot_ids"], ["TUPRS.IS", "XU100.IS", "PETKM.IS", "SASA.IS"], strict=True)
        )
        self.assertEqual(
            self.pair_problems(
                source, sibling, symbols, "disclosure-reaction-benchmark-majority/2"
            ),
            ["train line 2: completion or exclusion counts differ from source"],
        )

    def test_report_rejects_technical_exclusion_reason_change_with_same_total(self):
        api, scope, _ = _technical_run(self.root, self.mp, self.fail)
        source = api.commit_study_evidence(scope)["data"]["bundle"]
        (sibling,) = pairs.variants(source, api)
        symbols = {source["measurement_assumptions"]["snapshot_id"]: "AKSEN"}
        version = "technical-study-endpoint-vs-window/2"
        self.assertEqual(self.pair_problems(source, sibling, symbols, version), [])
        summary = next(r["value"] for r in sibling["evidence"] if r["claim_id"] == "all:10:summary")
        self.assertGreater(summary["incomplete"], 0)
        summary["unavailable_outcomes"] = {"missing_price": summary["incomplete"]}
        self.assertEqual(
            self.pair_problems(source, pairs.seal(sibling), symbols, version),
            ["train line 2: completion or exclusion counts differ from source"],
        )

    def pair_problems(self, source, sibling, symbols, version):
        (self.root / "verification").mkdir(exist_ok=True)
        files = {}
        for split, question, bundles, bindings, prompt_version in (
            ("train", "Interpret the study.", [source, sibling], symbols, version),
            (
                "valid",
                "Interpret ENKAI.",
                [weekday_fixture("valid")],
                {"valid": "ENKAI"},
                "weekday-study-holdout/2",
            ),
        ):
            request = {"model": {}, "prompt_version": prompt_version}
            rows, proofs = [], []
            for i, bundle in enumerate(bundles):
                rows.append(
                    dict(
                        kind="interpretation",
                        question=question,
                        split=split,
                        case=1,
                        receipt=split,
                        source_case=bundle["run_id"],
                        counterfactual=bool(i),
                        messages=pairs.messages(bundle, request, question),
                    )
                )
                proofs.append(dict(bundle=bundle, request=request, symbols=bindings))
            for name, items in (
                (f"interpretation-{split}.jsonl", rows),
                (f"verification/{split}.jsonl", proofs),
            ):
                data = "".join(json.dumps(item) + "\n" for item in items).encode()
                (self.root / name).write_bytes(data)
                files[name] = sha256(data).hexdigest()
        (self.root / "manifest.json").write_text(json.dumps({"files": files}))
        return report(self.root)[1]

    def test_disclosure_recomputes_complements_exclusions_and_statistics(self):
        api, scope = _disclosure_run(self.root, self.mp, self.fail)
        source = api.commit_study_evidence(scope)["data"]["bundle"]
        variants = self.checked(
            source,
            pairs.variants(source, api),
            {"all_horizons", "some_horizons", "no_horizon"},
        )
        for bundle in variants.values():
            visible = visible_measurements(bundle)
            self.assertEqual(
                {k: v for k, v in visible.items() if ":excluded:" in k},
                {"h20:excluded:incomplete_horizon": 1},
            )
            self.assertEqual([visible[f"h{h}:completed"] for h in (1, 5, 20)], [1, 1, 0])
            rows = {r["claim_id"]: r["value"] for r in bundle["evidence"]}
            for h in (1, 5, 20):
                prefix = f"h{h}:"
                n = rows[prefix + "completed"]
                self.assertEqual(n + rows[prefix + "incomplete"], rows[prefix + "event_count"])
                self.assertEqual(
                    sum(v for k, v in rows.items() if k.startswith(prefix + "excluded:")),
                    rows[prefix + "incomplete"],
                )
                for measure in ("benchmark_difference", "sector_difference", "stock_return"):
                    self.assertEqual(
                        rows[prefix + measure + ":positive"]
                        + rows[prefix + measure + ":nonpositive"],
                        n,
                    )
                    self.assertEqual(rows[prefix + measure + ":mean"] is None, n == 0)
                    if n == 1:
                        self.assertEqual(
                            Decimal(rows[prefix + measure + ":median"]) > 0,
                            bool(rows[prefix + measure + ":positive"]),
                        )

    def test_real_disclosure_at_cutoff_keeps_unavailable_and_all_exclusions(self):
        *inputs, config, assumptions = disclosure_inputs(self.root / "artifacts")
        with patch(
            "tests.test_disclosure_interpretation.disclosure_inputs",
            return_value=(*inputs, replace(config, as_of=config.as_of.replace(day=7)), assumptions),
        ):
            api, scope = _disclosure_run(self.root, self.mp, self.fail)
        source = api.commit_study_evidence(scope)["data"]["bundle"]
        request = {"model": {}, "prompt_version": "disclosure-reaction-benchmark-majority/2"}
        question = "Measure filing reactions."
        row = dict(
            split="train", question=question, messages=pairs.messages(source, request, question)
        )
        admitted = list(pairs.paired_rows(row, source, request, api, set(), Counter()))
        self.assertEqual(admitted, [(row, source)])
        self.assertEqual(
            json.loads(row["messages"][-1]["content"])["majority_above_benchmark"], "unavailable"
        )
        visible = visible_measurements(source)
        for horizon in (1, 5, 20):
            self.assertEqual(visible[f"h{horizon}:excluded:incomplete_horizon"], 1)
            self.assertEqual(visible[f"h{horizon}:completed"], 0)

    def test_fx_reflects_quadrants_and_rebuilds_missing_claim_and_caveat(self):
        view, *_ = retained_fx(self.root)
        source = fx.build_fx_evidence(view)
        variants = self.checked(
            source, pairs.currency(source), {"positive", "negative", "zero", "unavailable"}
        )
        for label, bundle in variants.items():
            m = visible_measurements(bundle)
            self.assertEqual(sum(m[k] for k, _, _ in fx._QUADRANTS), m["pair_count"])
            self.assertEqual(bundle["measurement_assumptions"], source["measurement_assumptions"])
            if label == "unavailable":
                self.assertNotIn("pearson_correlation", m)
                self.assertIn("zero_variance", bundle["proposal"]["caveat_ids"])
                self.assertEqual(m["zero_pairs"], m["pair_count"])
        a = pairs.verified_answer(variants["positive"])["measurements"]
        b = pairs.verified_answer(variants["negative"])["measurements"]
        self.assertEqual(a["fx_down_stock_down"], b["fx_down_stock_up"])
        self.assertEqual(Decimal(a["pearson_correlation"]), -Decimal(b["pearson_correlation"]))
        for source_label in ("zero", "unavailable"):
            with self.subTest(source_label=source_label):
                self.checked(
                    variants[source_label],
                    pairs.currency(variants[source_label]),
                    {"positive", "negative", "zero", "unavailable"},
                )

    def test_fx_below_pinned_minimum_has_only_the_real_unavailable_label(self):
        *inputs, config = fx_inputs(self.root)
        with patch(
            "tests.test_evidence_verification.inputs",
            return_value=(*inputs, replace(config, minimum_pairs=4)),
        ):
            view, *_ = retained_fx(self.root)
        source = fx.build_fx_evidence(view)
        visible = pairs.verified_answer(source)
        self.assertEqual(
            (visible["direction"], visible["measurements"]["pair_count"]), ("unavailable", 3)
        )
        self.assertIn("insufficient_sample", source["proposal"]["caveat_ids"])
        self.assertEqual(list(pairs.currency(source)), [])

    def test_real_held_out_disclosure_uses_the_same_reference_instruments(self):
        api, scope = _disclosure_run(self.root, self.mp, self.fail)
        source = api.commit_study_evidence(scope)["data"]["bundle"]
        ids = source["evidence"][0]["source_refs"]["snapshot_ids"]
        symbols = dict(zip(ids, ["TUPRS.IS", "XU100.IS", "PETKM.IS", "SASA.IS"], strict=True))
        request = {"model": {}, "prompt_version": "disclosure-reaction-benchmark-majority/2"}
        audit = self.root / "verification"
        audit.mkdir()
        files = {}

        def save(split, row, bundle):
            proof = dict(bundle=bundle, symbols=symbols, request=request)
            for name, item in (
                (f"interpretation-{split}.jsonl", row),
                (f"verification/{split}.jsonl", proof),
            ):
                data = (json.dumps(item) + "\n").encode()
                (self.root / name).write_bytes(data)
                files[name] = sha256(data).hexdigest()
            (self.root / "manifest.json").write_text(
                json.dumps({"files": files, "shared_disclosure_validation": True})
            )

        for split, question in (
            ("train", "Measure TUPRS filing reactions."),
            ("valid", min(HELD_OUT_DISCLOSURE)),
        ):
            bundle = pairs.seal(deepcopy(source) | {"run_id": str(uuid4())})
            row = dict(
                split=split,
                kind="interpretation",
                case=1,
                receipt=split,
                question=question,
                messages=pairs.messages(bundle, request, question),
                source_case=bundle["run_id"],
                counterfactual=False,
            )
            save(split, row, bundle)
        self.assertEqual(report(self.root)[1], [])
        self.assertEqual(
            list(pairs.paired_rows(row, bundle, request, None, set(), Counter())), [(row, bundle)]
        )
        save("valid", row | {"counterfactual": True}, bundle)
        self.assertIn("real held-out wording", " ".join(report(self.root)[1]))

    def test_catchup_reranks_symbols_and_locators(self):
        api, scope, _ = _catchup_run(self.root, self.mp, self.fail)
        source = api.commit_study_evidence(scope)["data"]["bundle"]
        gaps = [r for r in source["evidence"] if "lookback" in r]
        variants = self.checked(source, pairs.catchup(source), {None, *(r["symbol"] for r in gaps)})
        self.checked(
            variants[None], pairs.catchup(variants[None]), {None, *(r["symbol"] for r in gaps)}
        )
        for label, bundle in variants.items():
            ranked = [r for r in bundle["evidence"] if "lookback" in r]
            self.assertEqual(
                [r["artifact_locator"] for r in ranked], [r["artifact_locator"] for r in gaps]
            )
            keys = [(Decimal(r["value"]), r["symbol"]) for r in ranked]
            self.assertEqual(keys, sorted(keys))
            if label is None:
                self.assertTrue(all(v == 0 for v, _ in keys))
                visible = visible_measurements(bundle)
                self.assertTrue(
                    all(count == 0 for k, count in visible.items() if not k.endswith(":gap"))
                )
            else:
                self.assertEqual(keys[0][1], label)
                self.assertEqual(
                    sorted(v for v, _ in keys), sorted(Decimal(r["value"]) for r in gaps)
                )

    def test_catchup_caps_only_synthetic_nulls_in_training(self):
        api, scope, _ = _catchup_run(self.root, self.mp, self.fail)
        source = api.commit_study_evidence(scope)["data"]["bundle"]
        no_lag = next(pairs.catchup(source))
        request = {"model": {}, "prompt_version": "catchup-study-largest-lag/2"}
        for split, original, expect_null in (
            ("train", source, False),
            ("train", no_lag, True),
            ("valid", source, True),
        ):
            q = "Rank the measured peers."
            row = dict(
                split=split,
                question=q,
                messages=pairs.messages(original, request, q),
                counterfactual=False,
            )
            emitted = list(
                pairs.paired_rows(row, original, request, None, set(), Counter({None: 3}))
            )
            self.assertEqual(emitted[0], (row, original))
            labels = [
                json.loads(r["messages"][-1]["content"])["largest_lag_symbol"] for r, _ in emitted
            ]
            self.assertEqual(None in labels, expect_null)
            self.assertEqual(len(labels), len(set(labels)))


class ReportTests(unittest.TestCase):
    def test_offline_replay_rejects_tampering_leaks_overlap_and_duplicates(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)
            (path / "verification").mkdir()

            def split_rows(split, symbol, snapshot):
                src = weekday_fixture(snapshot)
                request = {
                    "model": {"model": "fixture"},
                    "prompt_version": "weekday-study-holdout/2",
                }
                q = f"Study {symbol}."
                rows, proofs = [], []
                for i, bundle in enumerate([src, next(pairs.weekday(src))]):
                    rows.append(
                        dict(
                            split=split,
                            kind="interpretation",
                            question=q,
                            case=0,
                            receipt="receipt",
                            source_case=src["run_id"],
                            counterfactual=bool(i),
                            messages=pairs.messages(bundle, request, q),
                        )
                    )
                    proofs.append(dict(bundle=bundle, symbols={snapshot: symbol}, request=request))
                return rows, proofs

            def save(split, rows, proofs):
                for dest, items in [
                    (path / f"interpretation-{split}.jsonl", rows),
                    (path / f"verification/{split}.jsonl", proofs),
                ]:
                    dest.write_text("".join(json.dumps(i) + "\n" for i in items))
                hashes = {
                    str(p.relative_to(path)): sha256(p.read_bytes()).hexdigest()
                    for p in path.rglob("*.jsonl")
                }
                (path / "manifest.json").write_text(json.dumps({"files": hashes}))

            train, proofs = split_rows("train", "AKSEN", "train-snapshot")
            valid, valid_proofs = split_rows("valid", "ENKAI", "valid-snapshot")
            save("train", train, proofs)
            save("valid", valid, valid_proofs)
            summary, problems = report(path)
            self.assertEqual(problems, [])
            self.assertEqual(
                summary["train"]["holdout_pattern"], {"observed": 1, "not_observed": 1}
            )
            # A supported retained version can reproduce its own messages and still be stale.
            rows, audit = deepcopy((train, proofs))
            for row, proof in zip(rows, audit, strict=True):
                request = proof["request"]
                request["prompt_version"] = "weekday-study-holdout/1"
                stale = _request(
                    proof["bundle"],
                    request["model"],
                    {},
                    prompt_version=request["prompt_version"],
                    question=row["question"],
                )
                row["messages"][:-1] = json.loads(stale)["messages"]
            save("train", rows, audit)
            self.assertIn(
                "recorded prompt version differs from the production default",
                " ".join(report(path)[1]),
            )
            for test in ("target", "bundle", "prompt", "leak", "duplicate", "overlap", "snapshot"):
                rows, audit = deepcopy((train, proofs))
                if test == "target":
                    rows[1]["messages"][-1]["content"] = rows[0]["messages"][-1]["content"]
                elif test == "bundle":
                    audit[1]["bundle"]["evidence"][0]["value"] = 999
                elif test == "prompt":
                    rows[1]["messages"][0]["content"] += "?"
                elif test == "leak":
                    audit[0]["symbols"]["train-snapshot"] = "TUPRS.IS"
                elif test == "duplicate":
                    rows.append(rows[-1])
                    audit.append(audit[-1])
                elif test == "snapshot":
                    rows, audit = split_rows("train", "AKSEN", "valid-snapshot")
                else:
                    rows[0]["question"] = valid[0]["question"]
                save("train", rows, audit)
                with self.subTest(test=test):
                    self.assertTrue(report(path)[1])
