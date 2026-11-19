"""Local import composition; authored HTML and explicit source/fact lineage."""

import json
from dataclasses import asdict
from datetime import UTC, datetime
from decimal import Decimal, localcontext
from pathlib import Path

import pytest

from harns.application.disclosures import import_disclosure
from harns.application.snapshots import canonical_json
from harns.data.financial_facts import NORMALIZATION_VERSION, normalize_reported_facts
from harns.data.kap import parse_kap_financial
from harns.interfaces.disclosure_research import read_manifest
from harns.storage.artifacts import ArtifactError, LocalArtifacts
from tests.test_financial_facts import financial_document


def metrics_document() -> bytes:
    source = financial_document()
    start = source.index(b'<table class="financial-table')
    end = source.index(b"</tbody></table>") + len(b"</tbody></table>")
    contexts = (
        "Cari Dönem 01.01.2026 - 30.06.2026",
        "Önceki Dönem 01.01.2025 - 30.06.2025",
        "Cari Dönem 3 Aylık 01.04.2026 - 30.06.2026",
        "Önceki Dönem 3 Aylık 01.04.2025 - 30.06.2025",
    )
    rows = (
        '<tr><td colspan="3"></td><td>Dipnot Referansı</td>'
        + "".join(f'<td class="context-header">{c}</td>' for c in contexts)
        + "</tr>"
    )
    for concept, values in (
        ("ifrs-full_Revenue", (100, 200, 50, 80)),
        ("ifrs-full_ProfitLossFromOperatingActivities", (20, 30, 5, 4)),
        ("ifrs-full_ProfitLoss", (10, 10, 2, 0)),
    ):
        rows += (
            f'<tr><td class="taxonomy-field-name-cell">{concept}|</td>'
            '<td class="taxonomy-nondimensional-context-cell"></td><td>Authored</td><td></td>'
        )
        rows += (
            "".join(
                f'<td class="taxonomy-context-value col-order-class-{i}">{v}</td>'
                for i, v in enumerate(values, 4)
            )
            + "</tr>"
        )
    table = (
        f'<table class="financial-table tbl_general_role_310000"><tbody>{rows}</tbody></table>'
    ).encode()
    return source[:start] + table + source[end:]


def test_import_adds_metrics_without_changing_source_or_fact_artifacts(tmp_path: Path) -> None:
    store = LocalArtifacts(tmp_path)
    payload = metrics_document()
    at = datetime(2026, 11, 19, tzinfo=UTC)
    default = import_disclosure(payload, 123, at, store)
    descriptive = import_disclosure(payload, 123, at, store, descriptive=True)
    assert default.to_dict()["schema_version"] == "3"
    assert default.to_dict()["status"] == "evidence_only"
    assert (default.capture, default.evidence, default.reported_facts) == (
        descriptive.capture,
        descriptive.evidence,
        descriptive.reported_facts,
    )
    assert default.reported_metrics != descriptive.reported_metrics
    expected_facts = canonical_json(
        {
            "schema_version": "1",
            "normalization_version": NORMALIZATION_VERSION,
            "source_evidence": asdict(default.evidence),
            "capture": asdict(default.capture),
            "source_disclosure_id": 123,
            "result": asdict(normalize_reported_facts(parse_kap_financial(payload, 123))),
        }
    )
    assert store.read(default.reported_facts) == expected_facts
    assert default.fact_count == 12 and default.metric_count == 8 and default.comparison_count == 4
    assert default.metric_exclusion_count == 0
    strict_result = json.loads(store.read(default.reported_metrics))
    result = json.loads(store.read(descriptive.reported_metrics))
    assert result["reported_facts"] == asdict(default.reported_facts)
    assert result["source_evidence"] == asdict(default.evidence)
    assert result["capture"] == asdict(default.capture)
    assert result["mode"] == "descriptive_same_filing"
    assert all(c["difference"] is None for c in strict_result["result"]["comparisons"])
    assert sorted(Decimal(c["difference"]) for c in result["result"]["comparisons"]) == [
        Decimal(".04"),
        Decimal(".05"),
        Decimal(".05"),
        Decimal(".05"),
    ]
    assert all(not m["point_in_time_eligible"] for m in result["result"]["metrics"])
    assert all(not c["accounting_comparable"] for c in result["result"]["comparisons"])
    assert import_disclosure(payload, 123, at, store, descriptive=True) == descriptive


@pytest.mark.parametrize("schema", ["2", "3"])
def test_reaction_manifest_versions_resolve_the_same_source_evidence(
    tmp_path: Path, schema: str
) -> None:
    store = LocalArtifacts(tmp_path)
    manifest = import_disclosure(metrics_document(), 123, datetime(2026, 11, 19, tzinfo=UTC), store)
    document = manifest.to_dict() | {"schema_version": schema}
    path = tmp_path / "manifest.json"
    path.write_bytes(canonical_json(document))
    assert read_manifest(path) == manifest.evidence


def test_cli_descriptive_import_emits_metrics_manifest(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    from harns.interfaces.cli import main

    source = tmp_path / "authored.html"
    source.write_bytes(metrics_document())
    assert (
        main(
            [
                "import-kap",
                "--input",
                str(source),
                "--disclosure-id",
                "123",
                "--artifacts",
                str(tmp_path / "artifacts"),
                "--descriptive",
            ]
        )
        == 0
    )
    manifest = json.loads(capsys.readouterr().out)
    assert manifest["schema_version"] == "3" and manifest["metric_count"] == 8
    assert manifest["comparison_count"] == 4


def test_corrupted_metrics_are_detected_by_the_artifact_store(tmp_path: Path) -> None:
    store = LocalArtifacts(tmp_path)
    manifest = import_disclosure(metrics_document(), 123, datetime(2026, 11, 19, tzinfo=UTC), store)
    (tmp_path / manifest.reported_metrics.key).write_bytes(b"{}")
    with pytest.raises(ArtifactError):
        store.read(manifest.reported_metrics)


@pytest.mark.parametrize("unit", ["TL", "1.000 TL"])
def test_financial_artifact_hashes_ignore_decimal_capitalization(tmp_path: Path, unit: str) -> None:
    store = LocalArtifacts(tmp_path)
    payload = (
        metrics_document().replace(b"1.000 TL", unit.encode()).replace(b">100<", b">10000000000<")
    )
    at = datetime(2026, 11, 19, tzinfo=UTC)
    with localcontext() as context:
        context.capitals = 0
        lower = import_disclosure(payload, 123, at, store, descriptive=True)
    with localcontext() as context:
        context.capitals = 1
        upper = import_disclosure(payload, 123, at, store, descriptive=True)
    assert lower == upper
