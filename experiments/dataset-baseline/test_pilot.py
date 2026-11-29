"""Regression checks for split isolation, retained bytes and model scoring."""

import json
import sys
import unittest
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

with patch.object(sys, "path", [str(Path(__file__).parent), *sys.path]):
    from audit import check_splits
    from corpus import cases, freeze
    from evaluate import parsed, trial
    from supervision import examples


class PilotTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = list(cases())
        cls.partitions = {
            split: [r for r in cls.rows if r["split"] == split]
            for split in ("train", "validation", "test")
        }

    def test_partition_boundaries_and_evidence(self):
        check_splits(self.partitions)
        for field in ("symbol", "document", "start", "evidence"):
            with self.subTest(field=field):
                changed = deepcopy(self.partitions)
                changed["test"][0][field] = changed["train"][0][field]
                with self.assertRaises(ValueError):
                    check_splits(changed)

    def test_gold_replay_and_mutations(self):
        targets = {r["document"]: r["target"] for r in self.rows if r["mode"] == "study"}
        for row in self.rows:
            with self.subTest(row=row["id"]):
                turns = list(examples(row))
                self.assertEqual(len(turns), 2 if row["call"] else 1)
                if row["mode"] != "audit":
                    continue
                gold = targets[row["document"]]
                candidate = row["candidate"]
                if set(gold["measurements"]) - set(candidate["measurements"]):
                    reason = "missing"
                elif gold["measurements"] != candidate["measurements"]:
                    reason = "number"
                elif gold["label"] != candidate["label"]:
                    reason = "label"
                else:
                    reason = "valid"
                self.assertEqual(reason, row["target"]["decision"])

    def test_answer_requires_evidence_call(self):
        row = self.rows[0]
        self.assertFalse(trial(row, lambda _: json.dumps(row["target"]))["correct"])
        wrong = deepcopy(row["call"])
        wrong["arguments"]["cutoff"] = "2099-01-01"
        result = trial(row, lambda _: json.dumps(wrong))
        self.assertFalse(result["correct"])
        self.assertEqual(len(result["turns"]), 1)
        self.assertIsNone(parsed('{"label":"observed","label":"unavailable"}'))

    def test_frozen_output_rejects_mutation(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            manifest = freeze(root)
            self.assertEqual(freeze(root), manifest)
            path = root / "train.jsonl"
            path.write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "Frozen file differs"):
                freeze(root)
            self.assertEqual(path.read_bytes(), b"changed")
