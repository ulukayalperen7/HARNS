"""Replay dated financial releases, analyst expectations and post-release market reactions."""

import argparse
import json
import re
import subprocess
from dataclasses import asdict
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from hashlib import sha256
from pathlib import Path
from uuid import UUID
from zoneinfo import ZoneInfo

from harns.analytics.arithmetic import financial_arithmetic
from harns.analytics.disclosure import SessionClose, _outcome
from harns.application.price_research import read_snapshot_bars
from harns.application.scenario_sources import reproduce_scenario_source
from harns.application.snapshots import canonical_json
from harns.data.bist_calendar import bist_calendar
from harns.storage.artifacts import LocalArtifacts
from harns.storage.sqlite_research import SQLiteResearchStore

from .sector_filings import prior_trend

EVIDENCE = Path(__file__).with_name("quarterly_sources.json")
FORECASTS = {
    1321133: ("forecast.pdf", "2Ç24"),
    1431089: ("forecast-april.pdf", "1Ç25"),
    1602029: ("forecast-may.pdf", "1Ç26"),
}
D = Decimal


def source_texts(directory, manifest):
    result = {}
    for name, source in manifest.items():
        path = directory / name
        if sha256(path.read_bytes()).hexdigest() != source["sha256"]:
            raise ValueError(f"Source digest differs for {name}")
        result[name] = subprocess.check_output(["pdftotext", "-q", "-layout", path, "-"], text=True)
    return result


def table_row(text, label, columns, *, skip_note=False):
    """Read a fully numeric KAP line with its declared number of value columns."""
    matches = re.findall(
        rf"^[ \t\f]*{re.escape(label)}[ \t]+([-\d., \t]+?)[ \t]*$", text, re.MULTILINE
    )
    for row in matches:
        words = row.split()
        if skip_note and len(words) == columns + 1 and words[0].isdigit():
            words = words[1:]
        if len(words) == columns:
            return [D(v.replace(".", "")) for v in words]
    raise ValueError(f"Missing {label} with {columns} columns")


def growth(now, prior):
    return (now / prior - 1) if prior > 0 else None


def income_change(quarter, values):
    # Only H1 minus Q2 identifies the preceding quarter on the SAME price basis.
    current, previous = values[-2:]
    return {
        "current": current,
        "prior_year": previous,
        "yoy_growth": growth(current, previous),
        "qoq_growth": growth(current, values[0] - current) if quarter == 2 else None,
    }


def kap_release(text, identity):
    if f"/en/Bildirim/{identity}" not in text or "1.000 TL" not in text:
        raise ValueError("Unexpected notification identity or currency scale")
    period = re.search(r"(\d{4}) - ([1-4])\. 3 Monthly Notification", text)
    clock = re.search(r"publication on KAP: (\d{2}\.\d{2}\.\d{4} \d{2}:\d{2}:\d{2})", text)
    if not period or not clock:
        raise ValueError("Missing reporting period or publisher time")
    quarter = int(period[2])
    columns = 4 if quarter in (2, 3) else 2
    revenue = table_row(text, "Revenue", columns, skip_note=True)
    # The first Owners of Parent after the income statement refers to net profit.
    income = text[text.index("Profit (loss), attributable to [abstract]") :]
    profit = table_row(income, "Owners of Parent", columns)
    capital = table_row(text, "Issued capital", 2, skip_note=True)[0]
    equity = table_row(text, "Equity attributable to owners of parent", 2)[0]
    assets = table_row(text, "Total current assets", 2)
    liabilities = table_row(text, "Total current liabilities", 2)
    inventories = table_row(text, "Inventories", 2, skip_note=True)
    ocf = table_row(text, "CASH FLOWS FROM (USED IN) OPERATING ACTIVITIES", 2)
    return {
        "period": f"{period[1]}Q{quarter}",
        "published_local": datetime.strptime(clock[1], "%d.%m.%Y %H:%M:%S"),
        "capital_thousand_try": capital,
        "parent_equity_thousand_try": equity,
        "period_basis": "annual" if quarter == 4 else "quarter",
        "revenue_thousand_try": income_change(quarter, revenue),
        "parent_profit_thousand_try": income_change(quarter, profit),
        "current_ratio": [a / liability for a, liability in zip(assets, liabilities, strict=True)],
        "quick_ratio": [
            (a - inventory) / liability
            for a, inventory, liability in zip(assets, inventories, liabilities, strict=True)
        ],
        "ytd_operating_cashflow_thousand_try": ocf,
    }


def consensus_profit(text, period):
    section = re.search(
        rf"TUPRS[^\n]{{0,40}}: Tüpraş bugün piyasa kapanışının ardından {period} "
        r"finansal sonuçlarını açıklayacak\.(.*?)Piyasa beklentisi ise(.*?)açıklaması yönünde\.",
        " ".join(text.split()),
    )
    if not section:
        raise ValueError("No pre-release company-specific consensus")
    amount = re.search(r"([\d.]+) milyon TL net kar", section[2])
    if not amount:
        raise ValueError("Net-profit consensus is missing")
    return D(amount[1].replace(".", ""))


def issuer_growth(text):
    result = {}
    for label in ("Net Sales", "EBITDA*", "Net Profit (excluding minority interest)"):
        row = re.search(r"^[ \t]*" + re.escape(label) + r"[ \t]+([^\n]+)", text, re.MULTILINE)
        if not row:
            raise ValueError(f"Missing issuer row: {label}")
        current, previous, _, half, _, _ = row[1].split()
        q2, prior, h1 = (D(v.replace(",", "")) for v in (current, previous, half))
        result[label] = {"q2_million_try": q2, "qoq": growth(q2, h1 - q2), "yoy": growth(q2, prior)}
    return result


def fintables(texts):
    first = texts["quarter.pdf"]
    second = texts["annual.pdf"]
    if "30.07.2025" not in first or "09.02.2026" not in second:
        raise ValueError("Missing publication date")
    rows = {}
    for label in ("Cari Oran", "Kaldıraç Oranı", "Özkaynak Karlılığı", "FAVÖK Marjı (Çeyreklik)"):
        match = re.search(re.escape(label) + r"\s+([\d,]+)\s+([\d,]+)", second)
        if not match:
            raise ValueError(f"Missing Fintables comparative: {label}")
        current, previous = (D(v.replace(",", ".")) for v in match.groups())
        rows[label] = {"current": current, "prior_year": previous, "difference": current - previous}
    half = re.search(r"Net borç/FAVÖK oranı (-[\d,]+)x", " ".join(first.split()))
    year = re.search(r"Net Borç/FAVÖK\s+(-[\d,]+)", second)
    if not half or not year:
        raise ValueError("Missing dated leverage readings")
    return {
        "2025Q4_comparatives": rows,
        "reported_net_debt_ebitda": {
            "2025Q2": D(half[1].replace(",", ".")),
            "2025Q4": D(year[1].replace(",", ".")),
        },
    }


def archived_quarter(text, capture):
    if "05/11/2024" not in text or "Gelir Tablosu (Milyon TL)" not in text:
        raise ValueError("Unexpected issuer presentation date or statement")
    rows = {}
    for key, label in (("sales", "Net Satışlar"), ("ebitda", "FAVÖK*")):
        match = re.search(rf"^\s*{re.escape(label)}\s+([\d.]+)\s+([\d.]+)\s+%", text, re.M)
        if not match:
            raise ValueError(f"Missing archived quarter row {label}")
        rows[key] = [D(value.replace(".", "")) for value in match.groups()]
    return {
        "available_by_utc": capture,
        "q3_2024_and_q3_2023_million_try": rows,
        "ebitda_margin": [e / s for e, s in zip(rows["ebitda"], rows["sales"], strict=True)],
    }


def evaluate(workspace, selection, directory):
    manifest = json.loads(EVIDENCE.read_bytes())
    texts = source_texts(directory, manifest)
    repo = SQLiteResearchStore(workspace / "harns.sqlite")
    store = LocalArtifacts(workspace / "artifacts", create=False)
    pin = json.loads(selection.read_bytes())["Q4-descriptive"]
    calendar = bist_calendar()
    _, report = reproduce_scenario_source(
        "disclosure-reaction",
        UUID(pin["run_id"]),
        datetime.fromisoformat(pin["cutoff"]),
        True,
        store,
        repo,
        calendar=calendar,
    )
    price_series = {}
    for identity in report["snapshot_ids"]:
        snapshot = repo.get_snapshot(UUID(identity))
        price_series[snapshot.symbol] = {
            bar.session_date: bar.close for bar in read_snapshot_bars(snapshot, store)
        }
    config = report["parameters"]
    symbols = (config["symbol"], config["benchmark"], *config["peers"])
    prices = price_series[symbols[0]]
    sessions = calendar.sessions(min(prices), max(prices) + timedelta(days=1))
    zone = ZoneInfo(calendar.timezone)
    assumptions = report["assumptions"]
    closes = tuple(
        SessionClose(
            day,
            datetime.combine(
                day,
                time.fromisoformat(
                    assumptions["half_close" if calendar.is_half_day(day) else "full_close"]
                ),
                zone,
            ),
        )
        for day in sessions
    )
    note_results = {}
    for period, note_date in (("2025Q2", date(2025, 7, 30)), ("2025Q4", date(2026, 2, 9))):
        # A date-only note may have appeared after the close.
        pos = next(i for i, day in enumerate(sessions) if day > note_date)
        note_results[period] = {
            "note_date": note_date,
            "return_start_close": sessions[pos],
            "outcomes": [
                asdict(_outcome(price_series, closes, symbols, pos, h)) for h in (1, 5, 20)
            ],
        }
    archived = manifest["archive-q3.pdf"]
    if archived["sha256"] != manifest["original-q3.pdf"]["sha256"]:
        raise ValueError("Publisher and archive disagree")
    capture = datetime.fromisoformat(archived["memento_datetime"])
    quarter = archived_quarter(texts["archive-q3.pdf"], capture)
    start_index = next(i for i, close in enumerate(closes) if close.closed_at > capture)
    quarter["return_start_close"] = sessions[start_index]
    quarter["outcomes"] = [
        asdict(_outcome(price_series, closes, symbols, start_index, h)) for h in (1, 5, 20)
    ]
    events = sorted(report["measurements"]["events"], key=lambda e: e["anchor_session"])
    rows = []
    for event in events:
        identity = event["disclosure_id"]
        row = kap_release(texts[f"{identity}.pdf"], identity)
        clock = row["published_local"]
        anchor = date.fromisoformat(event["anchor_session"])
        close = closes[sessions.index(anchor)].closed_at.astimezone(zone).time()
        if clock.date() != anchor or clock.time() <= close:
            raise ValueError("This retained cohort requires an after-close announcement")
        row["kap_id"] = identity
        row["prior_price_direction"] = prior_trend(prices, sessions, anchor)
        row["outcomes"] = event["outcomes"]
        row["price_to_book"] = None
        if rows:
            before = rows[-1]
            next_close = date.fromisoformat(event["outcomes"][0]["end_session"])
            if event["outcomes"][0]["horizon"] != 1:
                raise ValueError("Expected one-session first outcome")
            row["price_to_book"] = {
                "before": prices[anchor]
                * before["capital_thousand_try"]
                / before["parent_equity_thousand_try"],
                "after": prices[next_close]
                * row["capital_thousand_try"]
                / row["parent_equity_thousand_try"],
            }
        if identity in FORECASTS:
            file, period = FORECASTS[identity]
            forecast = consensus_profit(texts[file], period)
            actual = row["parent_profit_thousand_try"]["current"] / 1000
            row["consensus_profit_million_try"] = forecast
            row["surprise_fraction"] = growth(actual, forecast)
        rows.append(row)
    return {
        "source_manifest_sha256": sha256(EVIDENCE.read_bytes()).hexdigest(),
        "reaction_run": pin["run_id"],
        "financial_source": "dated_KAP_publisher_prints",
        "valuation_basis": "published_parent_equity_and_nominal_TRY_1_quote_units",
        "historical_price_vintage_verified": False,
        "filings": rows,
        "archived_issuer_2024Q3": quarter,
        "issuer_2024Q2": issuer_growth(texts["issuer-q2.pdf"]),
        "fintables": fintables(texts),
        "post_fintables_note": note_results,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workspace", type=Path)
    parser.add_argument("selection", type=Path)
    parser.add_argument("sources", type=Path)
    args = parser.parse_args()
    with financial_arithmetic():
        print(canonical_json(evaluate(args.workspace, args.selection, args.sources)).decode())
