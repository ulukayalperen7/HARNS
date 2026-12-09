"""Exercise scoped protection independently of the question's declared family."""

import json
import sys
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

import pytest

with patch.object(sys, "path", [str(Path(__file__).parent), *sys.path]):
    from corpus_exclusions import CorpusExclusions


def reviewed():
    return {"family": "filing:123", "question_sha256": sha256(b"question").hexdigest()}


def rules():
    return {
        "schema": "harns.corpus-exclusions/2",
        "questions": [reviewed()],
        "unseen_issuers": ["held.IS"],
        "windows": [{"symbol": "SAMP.IS", "start": "2025-03-02", "end": "2025-04-04"}],
        "evidence_sha256": ["a" * 64],
    }


def test_protects_original_and_reviewed_equivalent_family():
    checks = CorpusExclusions(rules())
    with pytest.raises(ValueError, match="protected evaluation"):
        checks.verify_question("  QUESTION  ", "new-family")
    with pytest.raises(ValueError, match="source family"):
        checks.verify_question("Another language", "filing:123")
    checks.verify_question("Distinct evidence", "filing:124")


def test_allows_issuer_outside_protected_window_but_checks_warmup_and_cutoff():
    checks = CorpusExclusions(rules())
    identity = uuid4()
    request = {"snapshot_id": str(identity), "parameters": {"as_of": "2025-03-01"}}
    manifest = SimpleNamespace(
        symbol="SAMP.IS",
        capture=None,
        prices=None,
        details_json=json.dumps({"start": "2025-01-01", "end_exclusive": "2025-06-01"}),
    )
    lookup = {identity: manifest}.__getitem__
    checks.verify_scope({"SAMP"}, [{"request": request}], lookup)
    request["parameters"] = {"start": "2025-05-01", "as_of": "2025-05-30"}
    with pytest.raises(ValueError, match="protected market window"):
        checks.verify_scope({"SAMP"}, [{"request": request}], lookup)
    manifest.details_json = json.dumps({"start": "2025-04-05", "end_exclusive": "2025-06-01"})
    checks.verify_scope({"SAMP"}, [{"request": request}], lookup)


def test_protects_unseen_issuers_and_artifacts_across_dates():
    checks = CorpusExclusions(rules())
    with pytest.raises(ValueError, match="protected issuer"):
        checks.verify_scope({"held"}, [], None)
    evidence = {"digest": "a" * 64, "key": "a" * 64, "size": 123}
    with pytest.raises(ValueError, match="protected evidence"):
        checks.verify_scope({"Other"}, [{"request": {"sources": [evidence]}}], None)


def test_legacy_issuer_list_remains_backward_compatible():
    checks = CorpusExclusions([reviewed() | {"family": "issuer:HELD"}])
    with pytest.raises(ValueError, match="protected issuer"):
        checks.verify_scope({"HELD.IS"}, [], None)
