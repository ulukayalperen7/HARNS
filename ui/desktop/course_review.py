"""Interactive local human review of the displayed, digest-bound course explanation."""

import json
import sys
from pathlib import Path
from uuid import UUID

from harns.application.course_workflow import CourseWorkflow


def review_course(workspace: Path, study_id: str) -> int:
    if sys.platform != "darwin" or not sys.stdin.isatty():
        print("Course review requires an interactive macOS device-owner session.", file=sys.stderr)
        return 1
    from review_auth import authenticate_review

    service = CourseWorkflow(workspace)
    study = UUID(study_id)
    review = service.inspect(study)
    print(json.dumps(review, indent=2))
    if not review["requires_local_human"]:
        print("This study is not awaiting a human review.", file=sys.stderr)
        return 1
    disposition = input("Disposition [ACCEPT / REJECT / REQUEST_MORE_ANALYSIS]: ").strip()
    note = input("Review reason: ").strip()
    result = service.close(
        study, review["receipts"][-1]["reference"]["digest"], disposition, note, authenticate_review
    )
    print(json.dumps(result, indent=2))
    return 0
