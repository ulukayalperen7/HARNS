"""Archive bounded official macro captures with resumable SQLite receipts."""

import argparse
import csv
import io
import json
import re
import sqlite3
import time
from collections.abc import Iterator
from contextlib import closing
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from email.utils import parsedate_to_datetime
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin
from urllib.request import HTTPRedirectHandler, Request, build_opener
from zipfile import BadZipFile, ZipFile
from zlib import error as ZlibError
from zoneinfo import ZoneInfo

from harns.application.inflation import SOURCE_URL, import_cbrt_cpi
from harns.application.macro import import_cbrt_fx
from harns.application.policy import _URLS, PolicySource, import_policy
from harns.storage.artifacts import LocalArtifacts

FED_CALENDAR = "https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm"
EFFR_API = "https://markets.newyorkfed.org/api/rates/unsecured/effr/search.json"
ECB_REFERENCE_RATES = "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist.zip"
CBRT_DECISION_INDEX = (
    "https://www.tcmb.gov.tr/wps/wcm/connect/TR/TCMB%2BTR/Main%2BMenu/"
    "Temel%2BFaaliyetler/Para%2BPolitikasi/PPK/"
)
CBRT_DECISION = re.compile(
    r"https://www\.tcmb\.gov\.tr/wps/wcm/connect/tr/tcmb\+tr/main\+menu/duyurular/"
    r"basin/(\d{4})/duy\1-\d{2}",
    re.I,
)
TR_MONTHS = (
    "Ocak",
    "Şubat",
    "Mart",
    "Nisan",
    "Mayıs",
    "Haziran",
    "Temmuz",
    "Ağustos",
    "Eylül",
    "Ekim",
    "Kasım",
    "Aralık",
)
FED_RELEASE = re.compile(
    r"https://www\.federalreserve\.gov/newsevents/pressreleases/monetary(\d{8})a\.htm"
)
FED_STATEMENT_HEADING = re.compile(
    r'<h3 class="title">\s*Federal Reserve issues FOMC statement\s*</h3>'
)
FED_ARTICLE_DATE = re.compile(r'<p class="article__time">\s*([^<]+?)\s*</p>')
CBRT_STATEMENT_HEADING = re.compile(
    r"<h[12][^>]*>\s*(?:Faiz Oranlarına İlişkin Basın Duyurusu|"
    r"Para Politikası Kurulu Ara Toplantı Kararı)\s*(?:\(|<)"
)
PAYLOAD_LIMIT = 2 * 1024 * 1024
FX_LIMIT = 16 * 1024
ECB_CSV_LIMIT = 4 * 1024 * 1024
REQUEST_DELAY = 1.0
MAX_ATTEMPTS = 3


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):  # type: ignore[no-untyped-def]
        return None


class _Links(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.statements: dict[str, date] = {}

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        href = dict(attrs).get("href")
        if tag != "a" or not href:
            return
        url = urljoin(FED_CALENDAR, href)
        match = FED_RELEASE.fullmatch(url)
        if match:
            self.statements[url] = datetime.strptime(match[1], "%Y%m%d").date()


def _dates(start: date, end: date) -> Iterator[date]:
    day = start
    while day <= end:
        if day.weekday() < 5:
            yield day
        day += timedelta(days=1)


def _cbrt_decision_links(document: str, year: int) -> dict[str, str]:
    decisions: dict[str, str] = {}
    for table in re.findall(r"<table\b[^>]*>(.*?)</table>", document, re.S | re.I):
        headings = re.findall(r"<h2>\s*([^<]+)\s*</h2>", table, re.I)
        if headings != [
            "Para Politikası Kurulu Toplantı Kararı",
            "Para Politikası Kurulu Toplantı Özeti",
        ]:
            continue
        for row in re.findall(r"<tr\b[^>]*>(.*?)</tr>", table, re.S | re.I):
            first = re.search(r"<td\b[^>]*>(.*?)</td>", row, re.S | re.I)
            if first is None:
                continue
            anchor = re.search(r'<a\b[^>]*href="([^"]+)"[^>]*>([^<]+)</a>', first[1], re.I)
            if anchor is None:
                continue
            url = urljoin(CBRT_DECISION_INDEX, unescape(anchor[1]))
            path = CBRT_DECISION.fullmatch(url)
            label = unescape(anchor[2]).strip().rstrip("*").split()
            if not path or len(label) != 3 or label[2] != str(year) or path[1] != str(year):
                raise ValueError("TCMB decision index link and calendar year disagree")
            day = date(year, TR_MONTHS.index(label[1]) + 1, int(label[0])).isoformat()
            if url in decisions or day in decisions.values():
                raise ValueError("duplicate TCMB decision index entry")
            decisions[url] = day
    if not decisions:
        raise ValueError("official TCMB decision table not found")
    return decisions


def _effr_summary(payload: bytes, start: date, end: date) -> dict[str, object]:
    document = json.loads(payload, parse_float=Decimal)
    rows = document.get("refRates") if isinstance(document, dict) else None
    if not isinstance(rows, list) or not rows:
        raise ValueError("EFFR response requires reference rates")
    dates = set()
    revisions = 0
    for row in rows:
        if not isinstance(row, dict) or row.get("type") != "EFFR":
            raise ValueError("unexpected New York Fed reference series")
        key = row.get("effectiveDate")
        rate = row.get("percentRate")
        revision = row.get("revisionIndicator")
        if (
            not isinstance(key, str)
            or isinstance(rate, bool)
            or not isinstance(rate, (int, Decimal))
            or not Decimal(rate).is_finite()
            or not isinstance(revision, str)
        ):
            raise ValueError("invalid EFFR observation fields")
        day = date.fromisoformat(key)
        if key != day.isoformat() or day in dates or not start <= day <= end:
            raise ValueError("duplicate, noncanonical or out-of-window EFFR date")
        dates.add(day)
        revisions += bool(revision.strip())
    return {
        "series": "EFFR",
        "unit": "annual_percent",
        "first": str(min(dates)),
        "last": str(max(dates)),
        "row_count": len(dates),
        "revision_indicator_rows": revisions,
        "point_in_time_eligible": False,
    }


def _ecb_rates(payload: bytes) -> dict[date, tuple[Decimal, Decimal]]:
    try:
        with ZipFile(io.BytesIO(payload)) as archive:
            members = archive.infolist()
            if (
                len(members) != 1
                or members[0].filename != "eurofxref-hist.csv"
                or members[0].flag_bits & 1
                or not 0 < members[0].file_size <= ECB_CSV_LIMIT
            ):
                raise ValueError("unexpected ECB historical archive members")
            with archive.open(members[0]) as stream:
                contents = stream.read(ECB_CSV_LIMIT + 1)
    except (BadZipFile, RuntimeError, NotImplementedError, EOFError, ZlibError) as error:
        raise ValueError("invalid ECB historical archive") from error
    if len(contents) > ECB_CSV_LIMIT:
        raise ValueError("ECB CSV size limit exceeded")
    reader = csv.reader(io.StringIO(contents.decode("utf-8-sig")), strict=True)
    header = [field.strip() for field in next(reader, [])]
    if any(header.count(key) != 1 for key in ("Date", "USD", "TRY")):
        raise ValueError("ECB CSV requires distinct Date, USD and TRY columns")
    day_index, usd_index, try_index = [header.index(key) for key in ("Date", "USD", "TRY")]
    rates: dict[date, tuple[Decimal, Decimal]] = {}
    dates = set()
    for row in reader:
        if not row:
            continue
        if len(row) != len(header):
            raise ValueError("ECB row width differs from header")
        label = row[day_index].strip()
        day = date.fromisoformat(label)
        if label != day.isoformat() or day in dates:
            raise ValueError("duplicate or noncanonical ECB observation date")
        dates.add(day)
        usd, lira = row[usd_index].strip(), row[try_index].strip()
        if "N/A" in {usd, lira}:
            continue
        if any(re.fullmatch(r"\d+(?:\.\d+)?", quote, re.ASCII) is None for quote in (usd, lira)):
            raise ValueError("invalid ECB quote field")
        quote_pair = Decimal(usd), Decimal(lira)
        if min(quote_pair) <= 0:
            raise ValueError("ECB reference rate must be positive")
        rates[day] = quote_pair
    return rates


def _archive(
    source: str,
    payload: bytes,
    day: date | None,
    now: datetime,
    store: LocalArtifacts,
    start: date,
    end: date,
) -> tuple[dict[str, object], int]:
    if source == "cbrt-fx":
        assert day is not None
        return import_cbrt_fx(payload, day, now, store).to_dict(), 2
    if source == "cbrt-cpi":
        inflation = import_cbrt_cpi(payload, now, store)
        return inflation.to_dict(), inflation.row_count
    if source in {"cbrt-policy", "fed-policy"}:
        policy = import_policy(payload, PolicySource(source.removesuffix("-policy")), now, store)
        return policy.to_dict(), policy.row_count
    if source == "nyfed-effr":
        result = _effr_summary(payload, start, end)
        count = result["row_count"]
        assert isinstance(count, int)
        return result, count
    if source == "ecb-fx":
        dates = _ecb_rates(payload)
        if not dates:
            raise ValueError("ECB archive has no paired observations")
        return {
            "first": str(min(dates)),
            "last": str(max(dates)),
            "daily_pairs": len(dates),
            "series": ["USD_per_EUR", "TRY_per_EUR"],
            "point_in_time_eligible": False,
        }, 2 * len(dates)
    if source == "cbrt-calendar":
        assert day is not None
        return {"statement_dates": _cbrt_decision_links(payload.decode("utf-8"), day.year)}, 0
    if source == "cbrt-statement":
        assert day is not None
        doc = payload.decode("utf-8")
        if not CBRT_STATEMENT_HEADING.search(doc):
            raise ValueError("TCMB announcement is not a rate decision")
        return {"publisher_index_decision_date": str(day), "point_in_time_eligible": False}, 1
    links = _Links()
    document = payload.decode("utf-8")
    links.feed(document)
    links.close()
    if source == "fed-calendar" and links.statements:
        return {"statement_dates": {url: str(day) for url, day in links.statements.items()}}, 0
    if source == "fed-statement" and day is not None and FED_STATEMENT_HEADING.search(document):
        label = FED_ARTICLE_DATE.search(document)
        if label and datetime.strptime(label[1], "%B %d, %Y").date() == day:
            return {"publisher_document_date": str(day), "point_in_time_eligible": False}, 1
    raise ValueError("official document failed its structural identity check")


def _fetch(opener: Any, url: str, limit: int) -> tuple[int, bytes, dict[str, str]]:
    request = Request(url, headers={"User-Agent": "HARNS academic evidence acquisition/1.0"})
    try:
        response = opener.open(request, timeout=12)
    except HTTPError as error:
        response = error
    with response:
        headers = {
            key: response.headers[key]
            for key in ("Content-Type", "Last-Modified", "ETag", "Date", "Retry-After")
            if key in response.headers
        }
        return response.status, response.read(limit + 1), headers


def _jobs(
    db: sqlite3.Connection, source: str, start: date, end: date
) -> Iterator[tuple[str, date | None]]:
    if source == "cbrt-fx":
        for day in _dates(start, end):
            yield f"https://www.tcmb.gov.tr/kurlar/{day:%Y%m}/{day:%d%m%Y}.xml", day
    elif source == "fed-statement":
        row = db.execute(
            "SELECT manifest FROM captures WHERE url=? AND state='validated'", (FED_CALENDAR,)
        ).fetchone()
        if row is None:
            raise ValueError("acquire the official Fed calendar first")
        for url, value in sorted(json.loads(row[0])["statement_dates"].items()):
            day = date.fromisoformat(value)
            if FED_RELEASE.fullmatch(url) and start <= day <= end:
                yield url, day
    elif source == "nyfed-effr":
        yield f"{EFFR_API}?startDate={start}&endDate={end}", None
    elif source == "cbrt-calendar":
        for year in range(start.year, end.year + 1):
            yield f"{CBRT_DECISION_INDEX}{year}", date(year, 1, 1)
    elif source == "cbrt-statement":
        for year in range(start.year, end.year + 1):
            archive = db.execute(
                "SELECT manifest FROM captures WHERE url=? AND state='validated'",
                (f"{CBRT_DECISION_INDEX}{year}",),
            ).fetchone()
            if archive is None:
                raise ValueError(f"acquire the official TCMB decision index for {year} first")
            for url, value in sorted(json.loads(archive[0])["statement_dates"].items()):
                day = date.fromisoformat(value)
                if CBRT_DECISION.fullmatch(url) and day.year == year and start <= day <= end:
                    yield url, day
    else:
        urls = {
            "cbrt-cpi": SOURCE_URL,
            "cbrt-policy": _URLS[PolicySource.CBRT],
            "fed-policy": _URLS[PolicySource.FED],
            "fed-calendar": FED_CALENDAR,
            "ecb-fx": ECB_REFERENCE_RATES,
        }
        yield urls[source], None


def _retry_ready(received: str, headers: str, attempts: int, now: datetime) -> bool:
    previous = datetime.fromisoformat(received)
    retry_after = json.loads(headers).get("Retry-After", "")
    wait_until = previous + timedelta(seconds=60 * 2 ** (attempts - 1))
    if retry_after.isascii() and retry_after.isdigit() and len(retry_after) < 10:
        wait_until = max(wait_until, previous + timedelta(seconds=int(retry_after)))
    elif retry_after:
        try:
            server_time = parsedate_to_datetime(retry_after)
            if server_time.tzinfo is not None:
                wait_until = max(wait_until, server_time)
        except (ValueError, OverflowError):
            pass
    return now >= wait_until


def acquire(root: Path, source: str, start: date, end: date, limit: int) -> None:
    store = LocalArtifacts(root / "artifacts")
    opener = build_opener(_NoRedirect())
    cap = FX_LIMIT if source == "cbrt-fx" else PAYLOAD_LIMIT
    with closing(sqlite3.connect(root / "acquisition.sqlite")) as db:
        db.execute("""CREATE TABLE IF NOT EXISTS captures (
            url TEXT PRIMARY KEY, source TEXT NOT NULL, observation_date TEXT,
            retrieved_at TEXT NOT NULL, state TEXT NOT NULL, status INTEGER,
            body_bytes INTEGER NOT NULL, sha256 TEXT, headers TEXT NOT NULL,
            manifest TEXT NOT NULL, validated_records INTEGER NOT NULL, error TEXT
        )""")
        db.execute("""CREATE TABLE IF NOT EXISTS attempts (
            id INTEGER PRIMARY KEY, source TEXT NOT NULL, url TEXT NOT NULL,
            retrieved_at TEXT NOT NULL, status INTEGER, body_bytes INTEGER NOT NULL, error TEXT
        )""")
        if db.execute(
            "SELECT 1 FROM captures WHERE source=? AND status IN (401,403) LIMIT 1", (source,)
        ).fetchone():
            raise ValueError("source access denied in this workspace; review before any new fetch")
        performed = 0
        for url, day in _jobs(db, source, start, end):
            receipt = db.execute(
                "SELECT state,retrieved_at,headers FROM captures WHERE url=?", (url,)
            ).fetchone()
            if receipt:
                if receipt[0] != "retryable":
                    continue
                attempts = db.execute(
                    "SELECT COUNT(*) FROM attempts WHERE url=?", (url,)
                ).fetchone()[0]
                if attempts >= MAX_ATTEMPTS:
                    continue
                if not _retry_ready(receipt[1], receipt[2], attempts, datetime.now(UTC)):
                    break
            if performed >= limit:
                break
            if performed:
                time.sleep(REQUEST_DELAY)
            performed += 1
            status = None
            payload = b""
            headers: dict[str, str] = {}
            manifest: dict[str, object] = {}
            count = 0
            digest = None
            error = None
            state = "retryable"
            try:
                status, payload, headers = _fetch(opener, url, cap)
                if status == 200 and len(payload) <= cap:
                    digest = store.put(payload).digest
                    state = "quarantined"
                    manifest, count = _archive(
                        source, payload, day, datetime.now(UTC), store, start, end
                    )
                    state = "validated"
                elif status in {404, 410}:
                    state = "missing"
                    error = f"HTTP {status}"
                elif status not in {429, 500, 502, 503, 504}:
                    state = "quarantined"
                    error = f"HTTP {status}" if status != 200 else "response exceeds byte cap"
                else:
                    error = f"HTTP {status}"
            except (URLError, TimeoutError, ValueError, csv.Error) as exc:
                error = str(exc)
            now = datetime.now(UTC).isoformat()
            db.execute(
                "INSERT INTO attempts(source,url,retrieved_at,status,body_bytes,error) "
                "VALUES (?,?,?,?,?,?)",
                (source, url, now, status, len(payload), error),
            )
            db.execute(
                "INSERT OR REPLACE INTO captures VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    url,
                    source,
                    str(day) if day else None,
                    now,
                    state,
                    status,
                    len(payload),
                    digest,
                    json.dumps(headers),
                    json.dumps(manifest),
                    count,
                    error,
                ),
            )
            db.commit()
            if state == "retryable" or status in {401, 403}:
                break
        for row in db.execute(
            """SELECT state, COUNT(*), SUM(validated_records) FROM captures
                               WHERE source=? GROUP BY state ORDER BY state""",
            (source,),
        ):
            print(source, *row)
        print("requests_this_batch", performed)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument(
        "source",
        choices=(
            "cbrt-fx",
            "cbrt-cpi",
            "cbrt-policy",
            "cbrt-calendar",
            "cbrt-statement",
            "fed-policy",
            "fed-calendar",
            "fed-statement",
            "nyfed-effr",
            "ecb-fx",
        ),
    )
    parser.add_argument("--start", required=True, type=date.fromisoformat)
    parser.add_argument("--end", required=True, type=date.fromisoformat)
    parser.add_argument("--limit", type=int, default=25)
    args = parser.parse_args()
    today = datetime.now(ZoneInfo("Europe/Istanbul")).date()
    if not date(2016, 1, 1) <= args.start <= args.end < today or not 1 <= args.limit <= 100:
        parser.error("provide a completed date range from 2016 and a request limit of 1–100")
    repository = Path(__file__).resolve().parents[2]
    root = args.root.resolve()
    if (
        not root.is_dir()
        or repository.is_relative_to(root)
        or root.is_relative_to(repository)
        or any((parent / ".git").exists() for parent in (root, *root.parents))
    ):
        parser.error("provide an existing private workspace outside the repository")
    acquire(root, args.source, args.start, args.end, args.limit)


if __name__ == "__main__":
    main()
