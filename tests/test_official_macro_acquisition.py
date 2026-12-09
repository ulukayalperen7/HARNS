import json
import sqlite3
from contextlib import closing
from datetime import UTC, date, datetime
from decimal import Decimal
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

import pytest

from experiments.acceptance import acquire_official_macro as acquisition
from harns.storage.artifacts import LocalArtifacts


def test_fx_batch_checkpoints_valid_missing_and_quarantined(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    day = date(2026, 9, 7)
    end = date(2026, 9, 9)
    valid = b"""<Tarih_Date Tarih="07.09.2026" Date="09/07/2026" Bulten_No="2026/1">
    <Currency CurrencyCode="USD" Kod="USD"><Unit>1</Unit>
    <ForexBuying>40.1</ForexBuying><ForexSelling>40.2</ForexSelling></Currency>
    <Currency CurrencyCode="EUR" Kod="EUR"><Unit>1</Unit>
    <ForexBuying>46.1</ForexBuying><ForexSelling>46.2</ForexSelling></Currency></Tarih_Date>"""
    answers = iter(((200, valid, {"ETag": "test"}), (404, b"unavailable", {}), (200, b"bad", {})))

    def fetch(*_: object) -> tuple[int, bytes, dict[str, str]]:
        return next(answers)

    monkeypatch.setattr(acquisition, "_fetch", fetch)
    monkeypatch.setattr(acquisition, "REQUEST_DELAY", 0)
    acquisition.acquire(tmp_path, "cbrt-fx", day, end, 2)
    acquisition.acquire(tmp_path, "cbrt-fx", day, end, 2)
    acquisition.acquire(tmp_path, "cbrt-fx", day, end, 2)
    with closing(sqlite3.connect(tmp_path / "acquisition.sqlite")) as db:
        rows = db.execute(
            "SELECT state,validated_records,body_bytes,sha256,manifest FROM captures "
            "ORDER BY observation_date"
        ).fetchall()
        assert db.execute("SELECT COUNT(*) FROM attempts").fetchone() == (3,)
    assert [row[:3] for row in rows] == [
        ("validated", 2, len(valid)),
        ("missing", 0, 11),
        ("quarantined", 0, 3),
    ]
    assert (tmp_path / "artifacts" / rows[0][3]).read_bytes() == valid
    assert json.loads(rows[0][4])["point_in_time_eligible"] is False
    assert rows[1][3] is None
    assert (tmp_path / "artifacts" / rows[2][3]).read_bytes() == b"bad"


def test_rate_limit_stops_batch_and_immediate_resume(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[str] = []

    def fetch(_: object, url: str, __: int) -> tuple[int, bytes, dict[str, str]]:
        calls.append(url)
        return 429, b"limited", {"Retry-After": "3600"}

    monkeypatch.setattr(acquisition, "_fetch", fetch)
    for _ in range(2):
        acquisition.acquire(tmp_path, "cbrt-fx", date(2026, 9, 7), date(2026, 9, 10), 10)
    assert len(calls) == 1
    assert not acquisition._retry_ready(
        "2026-09-10T00:00:00+00:00",
        '{"Retry-After":"Thu, 10 Sep 2026 01:00:00 GMT"}',
        1,
        datetime(2026, 9, 10, 0, 30, tzinfo=UTC),
    )


def test_effr_validates_exact_series_and_date_without_certifying_vintage() -> None:
    day = date(2026, 9, 7)
    row = {"type": "EFFR", "effectiveDate": str(day), "percentRate": 3.63, "revisionIndicator": ""}
    summary = acquisition._effr_summary(json.dumps({"refRates": [row]}).encode(), day, day)
    assert summary["row_count"] == 1
    assert summary["point_in_time_eligible"] is False
    for invalid in ([row, row], [row | {"type": "OBFR"}], [row | {"percentRate": "3.63"}]):
        with pytest.raises(ValueError):
            acquisition._effr_summary(json.dumps({"refRates": invalid}).encode(), day, day)


def test_fed_date_and_article_heading_distinguish_context_from_rate_decision(
    tmp_path: Path,
) -> None:
    store = LocalArtifacts(tmp_path)
    day = date(2026, 7, 9)
    now = datetime(2026, 12, 7, tzinfo=UTC)
    body = (
        b'<p class="article__time">July 09, 2026</p>'
        b'<h3 class="title">Federal Reserve issues FOMC statement</h3>'
    )
    result, total = acquisition._archive("fed-statement", body, day, now, store, day, day)
    assert total == 1
    assert result == {"publisher_document_date": str(day), "point_in_time_eligible": False}
    wrong = body.replace(b"Federal Reserve issues", b"Framework update references")
    with pytest.raises(ValueError, match="identity check"):
        acquisition._archive("fed-statement", wrong, day, now, store, day, day)


def test_access_denial_does_not_advance_to_next_url_on_resume(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[str] = []

    def fetch(_: object, url: str, __: int) -> tuple[int, bytes, dict[str, str]]:
        calls.append(url)
        return 403, b"access denied", {}

    monkeypatch.setattr(acquisition, "_fetch", fetch)
    day, end = date(2026, 9, 7), date(2026, 9, 10)
    acquisition.acquire(tmp_path, "cbrt-fx", day, end, 10)
    with pytest.raises(ValueError, match="source access denied"):
        acquisition.acquire(tmp_path, "cbrt-fx", day, end, 10)
    assert len(calls) == 1


def test_cbrt_calendar_only_indexes_the_decision_column() -> None:
    path = "/wps/wcm/connect/tr/tcmb+tr/main+menu/duyurular/basin/2026/duy2026-"
    html = f"""<table><tr><th><h2>Para Politikası Kurulu Toplantı Kararı</h2></th>
    <th><h2>Para Politikası Kurulu Toplantı Özeti</h2></th></tr>
    <tr><td><a href="{path}38">10&nbsp;Eylül 2026*</a></td>
    <td><a href="{path}42">17 Eylül 2026</a></td></tr></table>"""
    assert acquisition._cbrt_decision_links(html, 2026) == {
        f"https://www.tcmb.gov.tr{path}38": "2026-09-10"
    }
    with pytest.raises(ValueError, match="calendar year disagree"):
        acquisition._cbrt_decision_links(html, 2025)


def test_cbrt_extraordinary_policy_decision_is_recognized(tmp_path: Path) -> None:
    store = LocalArtifacts(tmp_path)
    day = date(2025, 3, 20)
    now = datetime(2026, 12, 7, tzinfo=UTC)
    body = "<h1>Para Politikası Kurulu Ara Toplantı Kararı (2025-20)</h1>".encode()
    result, total = acquisition._archive("cbrt-statement", body, day, now, store, day, day)
    assert total == 1
    assert result == {"publisher_index_decision_date": str(day), "point_in_time_eligible": False}


def test_ecb_archive_preserves_source_quote_basis_and_rejects_duplicates() -> None:
    def archive(csv: str) -> bytes:
        file = BytesIO()
        with ZipFile(file, "w") as pack:
            pack.writestr("eurofxref-hist.csv", "Date, USD, TRY,\n" + csv)
        return file.getvalue()

    rates = acquisition._ecb_rates(archive("2026-09-10, 1.1, 50.7,\n2026-09-09, 1.1, N/A,\n"))
    assert rates == {date(2026, 9, 10): (Decimal("1.1"), Decimal("50.7"))}
    with pytest.raises(ValueError, match="duplicate"):
        acquisition._ecb_rates(archive("2026-09-10, 1.1, 50.7,\n2026-09-10, 1.2, 50.8,\n"))
