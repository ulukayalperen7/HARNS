"""Stage the frozen public-source course study and replay the five strategy ledgers."""

import argparse
import re
import subprocess
from decimal import Decimal
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
from urllib.request import urlopen

from harns.application.course_strategy_comparison import compare_course_strategies, source_index
from harns.application.snapshots import canonical_json
from harns.application.verification import artifact_ref
from harns.storage.artifacts import LocalArtifacts


def extract_document(name: str, payload: bytes) -> dict:
    result = subprocess.run(
        ["pdftotext", "-layout", "-", "-"], input=payload, capture_output=True, check=True
    )
    text = " ".join(result.stdout.decode().split())

    def match(pattern):
        found = re.search(pattern, text)
        if not found:
            raise ValueError(f"Unexpected document content in {name}")
        return found

    if name.startswith("repo-"):
        match("19 Eylül 2024" if name == "repo-sep-pdf" else "17 Ekim 2024")
        return {"repo_percent": match(r"faiz oranının yüzde (\d+)’de sabit").group(1)}
    if name == "issuer-q2":
        match("2Ç 2024 Telekonferans Sunumu")
        match(r"Net nakit pozisyonu, güçlü operasyonel nakit akışı ile.*?devam etti")
        return {"net_cash": True}
    if name == "cpi-pdf":
        match("October 4, 2024")
        row = match(
            r"Consumer prices rose by ([\d.]+)% in September, and annual inflation .*? to ([\d.]+)%"
        )
        return {"monthly_percent": row.group(1), "annual_percent": row.group(2)}
    if name == "decision-pdf":
        match("For release at 2:00 p.m. EDT September 18, 2024")
        row = match(
            r"lower the target range for the federal funds rate by (\d/\d) percentage point "
            r"to (\d)-(\d/\d) to (\d+) percent"
        )
        return {
            "change_bp": str(-100 * Fraction(row.group(1))),
            "lower_percent": str(
                Decimal(row.group(2)) + Decimal(row.group(3)[0]) / Decimal(row.group(3)[2])
            ),
            "upper_percent": row.group(4),
        }
    if name == "speech":
        match(r"1:55 p.m. EDT .*?September 30, 2024")
        row = match(r"our decision to reduce our policy rate by (\d+) basis points")
        match("not on any preset course")
        return {"reported_change_bp": str(-int(row.group(1))), "forward_path_conditional": True}
    raise ValueError(f"Unknown document {name}")


def stage(workspace: Path, archive: Path | None) -> None:
    store = LocalArtifacts(workspace / "artifacts")
    for name, entry in source_index().items():
        ref = artifact_ref(entry["raw"])
        try:
            payload = store.read(ref)
        except ValueError:
            if archive is not None:
                payload = (archive / name).read_bytes()
            else:
                with urlopen(entry["url"], timeout=30) as response:
                    payload = response.read(ref.size + 1)
            if len(payload) != ref.size or sha256(payload).hexdigest() != ref.digest:
                raise ValueError(f"Source differs from frozen archive: {name}") from None
            store.put(payload)
        if "extracted" in entry:
            derived = canonical_json(extract_document(name, payload))
            if store.put(derived) != artifact_ref(entry["extracted"]):
                raise ValueError(f"Extracted values differ for {name}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workspace", type=Path)
    parser.add_argument(
        "--stage", action="store_true", help="verify and install pinned source bytes"
    )
    parser.add_argument("--archive", type=Path, help="use named files in a private source archive")
    args = parser.parse_args()
    if args.stage:
        stage(args.workspace, args.archive)
    print(canonical_json(compare_course_strategies(args.workspace)).decode())
