"""Complete-record claim verification rejects omission and invented narration."""

from copy import deepcopy
from hashlib import sha256
from typing import Any

import pytest

from harns.application.scenario_evidence import verify_scenario_claims
from harns.application.snapshots import canonical_json


def bundle() -> dict[str, Any]:
    result: dict[str, Any] = {
        "policy_id": "technical_events_complete_descriptive_record",
        "policy_version": "1",
        "report": {"measurements": {"positive": 2, "nonpositive": 3, "excluded": 1}},
        "limitations": ["descriptive only"],
    }
    result["bundle_id"] = sha256(canonical_json(result)).hexdigest()
    return result


def test_complete_record_verifies() -> None:
    saved = bundle()
    assert verify_scenario_claims(saved, deepcopy(saved))["verified"] is True


@pytest.mark.parametrize("change", ["opposing", "limitation", "narration", "type"])
def test_complete_record_rejects_changes(change: str) -> None:
    saved = bundle()
    proposed = deepcopy(saved)
    if change == "opposing":
        del proposed["report"]["measurements"]["nonpositive"]
    elif change == "limitation":
        proposed["limitations"] = []
    elif change == "type":
        proposed["report"]["measurements"]["positive"] = "2"
    else:
        proposed["explanation"] = "Buy now"
    with pytest.raises(ValueError):
        verify_scenario_claims(saved, proposed)


def test_corrupt_bundle_digest_rejected() -> None:
    saved = bundle()
    saved["report"]["measurements"]["positive"] = 9
    with pytest.raises(ValueError):
        verify_scenario_claims(saved, deepcopy(saved))
