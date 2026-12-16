"""Query OSV for public PyPI names and versions locked by HARNS."""

import json
import re
import tomllib
from collections import defaultdict
from pathlib import Path
from urllib.parse import unquote, urlsplit
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[2]


def packages() -> dict[tuple[str, str], set[str]]:
    results: dict[tuple[str, str], set[str]] = defaultdict(set)

    def record(name: str, version: str, source: Path) -> None:
        normalized = re.sub(r"[-_.]+", "-", name).lower()
        # Platform-local builds still need to be checked against the public release.
        results[normalized, version.split("+", 1)[0]].add(source.relative_to(ROOT).as_posix())

    lock = ROOT / "uv.lock"
    for item in tomllib.loads(lock.read_text(encoding="utf-8"))["package"]:
        if "registry" in item["source"]:
            record(item["name"], item["version"], lock)
    for lock in sorted((ROOT / "ui/desktop").glob("requirements-*.lock")):
        for row in lock.read_text(encoding="utf-8").splitlines():
            row = row.strip()
            if not row or row.startswith("#"):
                continue
            if match := re.fullmatch(r"([\w.-]+)==([\w.+-]+)(?:\s*;.*)?", row):
                record(*match.groups(), lock)
            else:
                name, url = row.split(" @ ", 1)
                wheel = unquote(urlsplit(url).path).rsplit("/", 1)[-1]
                distribution, version, _ = wheel.split("-", 2)
                if name.replace("-", "_") != distribution or not wheel.endswith(".whl"):
                    raise ValueError(f"Unexpected locked dependency in {lock.name}")
                record(name, version, lock)
    lock = ROOT / "src/harns/application/local_model_wheels.json"
    for wheel in json.loads(lock.read_text(encoding="utf-8")):
        name, version, _ = wheel["filename"].split("-", 2)
        record(name, version, lock)
    return results


def main() -> int:
    coordinates = packages()
    keys = sorted(coordinates)
    found = 0
    for start in range(0, len(keys), 50):
        batch = keys[start : start + 50]
        queries = [
            {"package": {"name": name, "ecosystem": "PyPI"}, "version": version}
            for name, version in batch
        ]
        request = Request(
            "https://api.osv.dev/v1/querybatch",
            data=json.dumps({"queries": queries}).encode(),
            headers={"Content-Type": "application/json"},
        )
        with urlopen(request, timeout=30) as response:
            findings = json.load(response)["results"]
        for key, result in zip(batch, findings, strict=True):
            if advisories := result.get("vulns"):
                found += 1
                ids = ", ".join(sorted(item["id"] for item in advisories))
                print(f"{key[0]}=={key[1]} ({', '.join(sorted(coordinates[key]))}): {ids}")
    print(f"OSV checked {len(keys)} package versions and flagged {found}.")
    return int(found > 0)


if __name__ == "__main__":
    raise SystemExit(main())
